import io
import os
import threading
import unittest
from types import SimpleNamespace
from uuid import uuid4

from argon2 import PasswordHasher
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema
from sqlmodel import Session, create_engine, select

from app.auth.accounts import (
    AccountLifecycleError,
    AccountLifecycleService,
)
from app.auth.enums import SystemRole, UserStatus
from app.auth.models import LoginThrottle, User
from app.auth.throttling import LoginThrottleService
from app.authorization.enums import CampaignRole
from app.authorization.invitations import (
    CampaignInvitationError,
    CampaignInvitationService,
)
from app.authorization.models import CampaignMembership
from app.migrations import (
    PORTABLE_HEAD_REVISION,
    run_database_migrations,
)
from app.models.api import EpisodeData, RollCreate
from app.models.database import Campaign, Installation
from app.services.episodes import EpisodeService
from app.services.gallery import GalleryService
from app.services.maps import MapService
from app.models.api.maps import MapData
from app.services.rolls import RollService
from app.services.tags import TagService
from app.models.enums import ResourceType
from tests.authorization_helpers import campaign_context, resolve_context


TEST_DATABASE_URL_ENV = "DND_NOTES_TEST_POSTGRES_URL"
ALLOW_MUTATION_ENV = "DND_NOTES_TEST_POSTGRES_ALLOW_MUTATION"


@unittest.skipUnless(
    os.environ.get(TEST_DATABASE_URL_ENV)
    and os.environ.get(ALLOW_MUTATION_ENV) == "1",
    "PostgreSQL integration database is not configured",
)
class PostgreSQLMigrationIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base_url = make_url(os.environ[TEST_DATABASE_URL_ENV])
        if base_url.get_backend_name() != "postgresql":
            raise RuntimeError(
                f"{TEST_DATABASE_URL_ENV} must use PostgreSQL"
            )

        cls.schema_name = f"dnd_notes_test_{uuid4().hex}"
        cls.admin_engine = create_engine(base_url, pool_pre_ping=True)
        with cls.admin_engine.begin() as connection:
            connection.execute(CreateSchema(cls.schema_name))

        schema_url = base_url.update_query_dict(
            {"options": f"-csearch_path={cls.schema_name}"}
        )
        cls.engine = create_engine(schema_url, pool_pre_ping=True)
        run_database_migrations(cls.engine)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()
        with cls.admin_engine.begin() as connection:
            connection.execute(
                DropSchema(cls.schema_name, cascade=True)
            )
        cls.admin_engine.dispose()

    def test_baseline_creates_and_reuses_current_schema(self):
        run_database_migrations(self.engine)
        run_database_migrations(self.engine)

        table_names = set(inspect(self.engine).get_table_names())
        self.assertIn("campaign", table_names)
        self.assertIn("installation", table_names)
        self.assertIn("app_user", table_names)
        self.assertIn("login_throttle", table_names)
        self.assertIn("security_event", table_names)
        self.assertIn("campaign_invitation", table_names)
        self.assertIn("issue_report", table_names)
        self.assertIn("roll_history", table_names)
        self.assertIn("gallery_image", table_names)
        self.assertIn("alembic_version", table_names)

        with self.engine.begin() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
        self.assertEqual(PORTABLE_HEAD_REVISION, revision)

        with Session(self.engine) as db:
            db.add(
                Installation(
                    installation_id=f"postgres-{uuid4()}",
                    mode="hosted",
                )
            )
            db.commit()
            self.assertIsNotNone(db.get(Installation, 1))

    def test_gallery_thumbnail_and_original_are_separate(self):
        with Session(self.engine) as db:
            context = campaign_context(db, Campaign(name="Pictures"))
            note = EpisodeService(context).create(EpisodeData(date="2026-01-01", title="Map"))
            data = io.BytesIO()
            Image.new("RGB", (1200, 600), "blue").save(data, format="PNG")
            data.seek(0)
            images = GalleryService(context)
            images.upload("session", note.id, SimpleNamespace(
                file=data, filename="map.png", content_type="image/png",
            ), "")
            entry, = images.list_images().images
            self.assertEqual("map", entry.caption)
            image_id = entry.url.split("/")[-1]
            preview, _ = images.content(image_id, True)
            self.assertEqual((384, 192), Image.open(io.BytesIO(preview)).size)
            self.assertEqual(data.getvalue(), images.content(image_id, False)[0])
            maps = MapService(context)
            item = maps.save(MapData(name="Chart"), gallery_id=image_id)
            self.assertEqual(note.id, item.links[0].id)
            self.assertEqual([], images.list_images().images)
            self.assertEqual(preview, maps.content(item.id, True)[0])

    def test_tag_discovery_and_session_backlinks(self):
        with Session(self.engine) as db:
            context = campaign_context(db, Campaign(name="Harbour"))
            sessions = EpisodeService(context)
            first = sessions.create(EpisodeData(date="2026-01-01", title="Arrival"))
            sessions.create(EpisodeData(
                date="2026-01-02", title="Departure", tags=["session:Arrival", "voyage"],
            ))
            service = TagService(context)
            self.assertEqual(
                ["Arrival", "Departure", "voyage"],
                [entry.label for entry in service.suggestions()],
            )
            links = service.links(ResourceType.EPISODE, first.id)
            self.assertEqual(["Departure"], [link.label for link in links.incoming])

    def test_concurrent_first_roll_with_same_revision_has_one_winner(self):
        with Session(self.engine) as db:
            context = campaign_context(db, Campaign(name="Racing rolls"))
            episode = EpisodeService(context).create(
                EpisodeData(date="2026-07-23", title="Arrival")
            )
            campaign_id = context.campaign_id

        barrier = threading.Barrier(2)
        outcomes = []

        def record_roll():
            with Session(self.engine) as db:
                rolls = RollService(resolve_context(db, campaign_id))
                revision = rolls.get_episode_stats(episode.id).revision
                barrier.wait(timeout=10)
                try:
                    rolls.create(RollCreate(session_id=episode.id, roll=9), revision)
                    outcomes.append("created")
                except HTTPException as error:
                    outcomes.append(error.status_code)

        threads = [threading.Thread(target=record_roll) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertCountEqual(["created", 409], outcomes)
        with Session(self.engine) as db:
            rolls = RollService(resolve_context(db, campaign_id))
            stats = rolls.get_episode_stats(episode.id)
            self.assertEqual([9], stats.rolls)
            self.assertEqual(2, stats.revision)

    def test_activation_token_has_one_winner_under_concurrency(self):
        username_suffix = uuid4().hex
        with Session(self.engine) as db:
            admin = User(
                username=f"admin-{username_suffix}",
                normalized_username=f"admin-{username_suffix}",
                status=UserStatus.ACTIVE,
                system_role=SystemRole.ADMIN,
                can_login=True,
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
            invitation = AccountLifecycleService(
                db,
                password_hasher=PasswordHasher(
                    time_cost=1,
                    memory_cost=8192,
                    parallelism=1,
                ),
                token_factory=lambda size: f"token-{username_suffix}",
            ).invite_user(
                admin,
                f"player-{username_suffix}",
                lifetime_minutes=60,
            )

        barrier = threading.Barrier(2)
        outcomes: list[str] = []
        outcomes_lock = threading.Lock()

        def activate() -> None:
            with Session(self.engine) as db:
                service = AccountLifecycleService(
                    db,
                    password_hasher=PasswordHasher(
                        time_cost=1,
                        memory_cost=8192,
                        parallelism=1,
                    ),
                )
                barrier.wait()
                try:
                    service.activate(
                        invitation.token,
                        "correct horse battery staple",
                    )
                    outcome = "activated"
                except AccountLifecycleError:
                    db.rollback()
                    outcome = "rejected"
                with outcomes_lock:
                    outcomes.append(outcome)

        threads = [
            threading.Thread(target=activate),
            threading.Thread(target=activate),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(["activated", "rejected"], sorted(outcomes))

    def test_campaign_invitation_has_one_acceptance_winner(self):
        suffix = uuid4().hex
        with Session(self.engine) as db:
            campaign = Campaign(name=f"campaign-{suffix}")
            owner = User(
                username=f"owner-{suffix}",
                normalized_username=f"owner-{suffix}",
                status=UserStatus.ACTIVE,
                can_login=True,
            )
            invited = User(
                username=f"invited-{suffix}",
                normalized_username=f"invited-{suffix}",
                status=UserStatus.ACTIVE,
                can_login=True,
            )
            db.add(campaign)
            db.add(owner)
            db.add(invited)
            db.flush()
            owner_context = campaign_context(
                db,
                campaign,
                user=owner,
            )
            issued = CampaignInvitationService(
                db,
                owner,
                token_factory=lambda size: f"invitation-{suffix}",
            ).issue(
                owner_context,
                invited.username,
                CampaignRole.MEMBER,
                lifetime_minutes=60,
            )
            campaign_id = campaign.id
            invited_id = invited.id

        barrier = threading.Barrier(2)
        outcomes: list[str] = []
        outcomes_lock = threading.Lock()

        def accept() -> None:
            with Session(self.engine) as db:
                invited_user = db.get(User, invited_id)
                service = CampaignInvitationService(db, invited_user)
                barrier.wait()
                try:
                    service.accept(issued.token)
                    outcome = "accepted"
                except CampaignInvitationError:
                    db.rollback()
                    outcome = "rejected"
                with outcomes_lock:
                    outcomes.append(outcome)

        threads = [
            threading.Thread(target=accept),
            threading.Thread(target=accept),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(["accepted", "rejected"], sorted(outcomes))
        with Session(self.engine) as db:
            memberships = db.exec(
                select(CampaignMembership).where(
                    CampaignMembership.campaign_id == campaign_id,
                    CampaignMembership.user_id == invited_id,
                )
            ).all()
            self.assertEqual(1, len(memberships))

    def test_concurrent_source_failures_are_not_lost(self):
        digest = uuid4().hex
        barrier = threading.Barrier(2)
        outcomes: list[str] = []
        outcomes_lock = threading.Lock()

        def record_failure() -> None:
            with Session(self.engine) as db:
                service = LoginThrottleService(
                    db,
                    failure_limit=20,
                    window_seconds=300,
                    lock_seconds=300,
                )
                barrier.wait()
                service.record_failure(digest)
                db.commit()
                with outcomes_lock:
                    outcomes.append("recorded")

        threads = [
            threading.Thread(target=record_failure),
            threading.Thread(target=record_failure),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(["recorded", "recorded"], outcomes)
        with Session(self.engine) as db:
            throttle = db.get(LoginThrottle, digest)
            self.assertEqual(2, throttle.failed_attempts)
