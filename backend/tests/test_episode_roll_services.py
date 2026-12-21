import unittest

from fastapi import HTTPException
from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.models.api import EpisodeData, RollCreate
from app.models.database import (
    Campaign,
    Episode,
    RollEntry,
    RollHistory,
    TagAssignment,
)
from app.models.enums import ResourceType
from app.authorization.context import CampaignContext
from app.authorization.enums import CampaignRole
from tests.authorization_helpers import campaign_context, create_user
from app.services.episodes import EpisodeService
from app.services.rolls import RollService


class EpisodeAndRollServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        SQLModel.metadata.create_all(self.engine)

    def tearDown(self):
        self.engine.dispose()

    def test_episode_names_preserve_storage_and_wire_compatibility(self):
        self.assertEqual("sessionnote", Episode.__tablename__)
        self.assertEqual("session", ResourceType.EPISODE.value)

    @staticmethod
    def _create_campaign(db: Session, name: str = "Test") -> Campaign:
        campaign = Campaign(name=name)
        db.add(campaign)
        db.commit()
        db.refresh(campaign)
        return campaign

    def test_staged_episode_and_rolls_share_the_outer_transaction(self):
        with Session(self.engine) as db:
            campaign = self._create_campaign(db)
            context = campaign_context(db, campaign)
            episodes = EpisodeService(context)

            episode = episodes.stage_create(
                EpisodeData(
                    date="2026-07-23",
                    title="Arrival",
                    tags=["city"],
                ),
            )
            roll = episodes.rolls.stage_create(
                RollCreate(session_id=episode.id, roll=18),
            )
            episode_id = episode.id
            roll_id = roll.id

            self.assertIsNotNone(db.get(Episode, episode_id))
            self.assertIsNotNone(db.get(RollEntry, roll_id))
            self.assertEqual(1, len(db.exec(select(TagAssignment)).all()))

            db.rollback()

            self.assertIsNone(db.get(Episode, episode_id))
            self.assertEqual([], db.exec(select(RollHistory)).all())
            self.assertIsNone(db.get(RollEntry, roll_id))
            self.assertEqual([], db.exec(select(TagAssignment)).all())

    def test_standalone_services_commit_mutations_and_statistics(self):
        with Session(self.engine) as db:
            campaign = self._create_campaign(db)
            context = campaign_context(db, campaign)
            episodes = EpisodeService(context)
            created = episodes.create(
                EpisodeData(
                    date="2026-07-23",
                    title="Arrival",
                ),
            )
            episode_id = created.id
            rolls = RollService(context)

            rolls.create(
                RollCreate(session_id=episode_id, roll=20),
            )
            response = rolls.create(
                RollCreate(session_id=episode_id, roll=1),
            )

            self.assertEqual(2, response.campaign_stats.num_rolls)
            self.assertEqual(10.5, response.session_stats.average)

            updated = episodes.update(
                episode_id,
                EpisodeData(
                    date="2026-07-24",
                    title="The City",
                ),
            )
            self.assertEqual("2026-07-24", updated.date)

            deleted_rolls = rolls.delete_for_episode(episode_id)
            self.assertEqual(
                0,
                deleted_rolls.campaign_stats.num_rolls,
            )
            self.assertEqual(
                [],
                deleted_rolls.session_stats.rolls,
            )
            self.assertEqual([], db.exec(select(RollEntry)).all())
            self.assertIsNotNone(db.get(Episode, episode_id))

            deleted_episode = episodes.delete(episode_id)
            self.assertEqual(
                episode_id,
                deleted_episode.deleted_id,
            )
            self.assertIsNone(db.get(Episode, episode_id))
            self.assertEqual([], db.exec(select(RollHistory)).all())

    def test_episode_reads_use_id_order_without_stored_session_numbers(self):
        with Session(self.engine) as db:
            campaign = self._create_campaign(db)
            episodes = EpisodeService(campaign_context(db, campaign))
            first = episodes.create(
                EpisodeData(
                    date="2026-07-24",
                    title="Played second",
                )
            )
            second = episodes.create(
                EpisodeData(
                    date="2026-07-23",
                    title="Added later",
                )
            )

            listed = episodes.list_for_campaign()

            self.assertEqual(
                [first.id, second.id],
                [item.id for item in listed],
            )
            self.assertTrue(
                all(
                    "session_number" not in item.model_dump()
                    for item in listed
                )
            )

    def test_rolls_and_statistics_are_isolated_per_user(self):
        with Session(self.engine) as db:
            campaign = self._create_campaign(db)
            owner_context = campaign_context(db, campaign)
            owner_context.user.display_name = "Owner"
            member = create_user(db)
            member.display_name = "Player"
            member_context = campaign_context(
                db,
                campaign,
                role=CampaignRole.MEMBER,
                user=member,
            )
            episode = EpisodeService(owner_context).create(
                EpisodeData(
                    date="2026-07-23",
                    title="Arrival",
                )
            )
            owner_rolls = RollService(owner_context)
            member_rolls = RollService(member_context)

            owner_rolls.create(
                RollCreate(session_id=episode.id, roll=20)
            )
            member_rolls.create(
                RollCreate(session_id=episode.id, roll=5)
            )

            owner_stats = owner_rolls.get_episode_stats(episode.id)
            member_stats = member_rolls.get_episode_stats(episode.id)
            self.assertEqual([20], owner_stats.rolls)
            self.assertEqual([5], member_stats.rolls)
            self.assertEqual(1, owner_rolls.get_campaign_stats().num_rolls)
            self.assertEqual(1, member_rolls.get_campaign_stats().num_rolls)
            self.assertEqual(
                ["Player"],
                [
                    contributor.display_name
                    for contributor in owner_stats.other_contributors
                ],
            )
            self.assertEqual(
                ["Owner"],
                [
                    contributor.display_name
                    for contributor in member_stats.other_contributors
                ],
            )
            self.assertEqual(
                [20],
                EpisodeService(owner_context).list_backup_entries()[0].rolls,
            )
            self.assertEqual(
                [5],
                EpisodeService(member_context).list_backup_entries()[0].rolls,
            )
            maintenance_context = CampaignContext(
                db,
                campaign,
                owner_context.user,
                owner_context.membership,
                elevated=True,
            )
            self.assertEqual(
                [20, 5],
                EpisodeService(
                    maintenance_context
                ).list_backup_entries()[0].rolls,
            )

            member_rolls.delete_for_episode(episode.id)

            self.assertEqual(
                [],
                member_rolls.get_episode_stats(episode.id).rolls,
            )
            self.assertEqual(
                [20],
                owner_rolls.get_episode_stats(episode.id).rolls,
            )
            remaining = db.exec(select(RollEntry)).all()
            self.assertEqual(
                [owner_context.user.id],
                [roll.user_id for roll in remaining],
            )

    def test_roll_mutations_reject_an_episode_from_another_campaign(self):
        with Session(self.engine) as db:
            first_campaign = self._create_campaign(db, "First")
            second_campaign = self._create_campaign(db, "Second")
            first_context = campaign_context(db, first_campaign)
            episode = EpisodeService(first_context).create(
                EpisodeData(
                    date="2026-07-23",
                    title="Arrival",
                ),
            )

            with self.assertRaises(HTTPException) as context:
                RollService(
                    campaign_context(db, second_campaign)
                ).create(
                    RollCreate(session_id=episode.id, roll=10),
                )

            self.assertEqual(404, context.exception.status_code)
            self.assertEqual([], db.exec(select(RollEntry)).all())

    def test_delete_last_roll_is_revision_checked_and_player_scoped(self):
        with Session(self.engine) as db:
            campaign = self._create_campaign(db)
            owner = campaign_context(db, campaign)
            member = campaign_context(
                db, campaign, role=CampaignRole.MEMBER, user=create_user(db)
            )
            episodes = EpisodeService(owner)
            note = episodes.create(EpisodeData(date="2026-07-23", title="Arrival"))
            other = episodes.create(EpisodeData(date="2026-07-24", title="Departure"))
            rolls = RollService(owner)
            rolls.create(RollCreate(session_id=note.id, roll=19))
            rolls.create(RollCreate(session_id=note.id, roll=2))
            rolls.create(RollCreate(session_id=other.id, roll=6))
            RollService(member).create(RollCreate(session_id=note.id, roll=7))

            with self.assertRaises(HTTPException) as stale:
                rolls.delete_for_episode(note.id, 2, last_only=True)
            self.assertEqual(409, stale.exception.status_code)
            result = rolls.delete_for_episode(note.id, 3, last_only=True)
            self.assertEqual([19], result.session_stats.rolls)
            self.assertEqual(4, result.session_stats.revision)
            self.assertEqual(12.5, result.campaign_stats.roll_avg)
            self.assertEqual([7], RollService(member).get_episode_stats(note.id).rolls)
            rolls.delete_for_episode(note.id, 4, last_only=True)
            with self.assertRaises(HTTPException) as empty:
                rolls.delete_for_episode(note.id, 5, last_only=True)
            self.assertEqual(404, empty.exception.status_code)
            self.assertEqual(5, rolls.get_episode_stats(note.id).revision)

    def test_note_and_each_players_rolls_have_independent_revisions(self):
        with Session(self.engine) as db:
            campaign = self._create_campaign(db)
            owner = campaign_context(db, campaign)
            member = campaign_context(
                db, campaign, role=CampaignRole.MEMBER, user=create_user(db)
            )
            episodes = EpisodeService(owner)
            note = episodes.create(EpisodeData(date="2026-07-23", title="Arrival"))
            owner_rolls = RollService(owner)
            member_rolls = RollService(member)
            first = owner_rolls.get_episode_stats(note.id)
            second = member_rolls.get_episode_stats(note.id)

            owner_rolls.create(RollCreate(session_id=note.id, roll=9), first.revision)
            result = member_rolls.create(
                RollCreate(session_id=note.id, roll=16), second.revision
            )
            self.assertEqual(second.revision + 1, result.session_stats.revision)
            changes = owner_rolls.changes.list_changes(after=0).changes
            self.assertEqual(
                ["session", "rolls", "rolls"],
                [change.resource_type for change in changes],
            )
            self.assertEqual(note.revision, episodes.get(note.id).revision)
            edit = EpisodeData(date=note.date, title="The City")
            saved = episodes.update(note.id, edit, note.revision)
            self.assertEqual(note.revision + 1, saved.revision)
            with self.assertRaises(HTTPException) as stale_note:
                episodes.update(note.id, edit, note.revision)
            self.assertEqual(409, stale_note.exception.status_code)

            with self.assertRaises(HTTPException) as stale_clear:
                member_rolls.delete_for_episode(note.id, second.revision)
            self.assertEqual(409, stale_clear.exception.status_code)
            self.assertEqual("rolls", stale_clear.exception.detail["resource_type"])
            self.assertEqual([16], member_rolls.get_episode_stats(note.id).rolls)
            cleared = member_rolls.delete_for_episode(
                note.id, result.session_stats.revision
            )
            self.assertEqual([], cleared.session_stats.rolls)
            self.assertEqual(second.revision + 2, cleared.session_stats.revision)
            with self.assertRaises(HTTPException) as stale_add:
                member_rolls.create(
                    RollCreate(session_id=note.id, roll=3), second.revision
                )
            self.assertEqual(409, stale_add.exception.status_code)
            self.assertEqual([9], owner_rolls.get_episode_stats(note.id).rolls)


if __name__ == "__main__":
    unittest.main()
