import io
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy import event, text
from sqlmodel import Session, SQLModel, create_engine

from app.authorization.enums import CampaignRole
from app.migrations import run_database_migrations
from app.models.api import SearchQueryDto
from app.services.campaign_backups import CampaignBackupService
from app.services.search import SearchService
from app.services.tags import TagService
from app.models.api.maps import MapData, MapReference
from app.models.database import Campaign, CharacterProfile, Faction, Location, Person
from app.services.gallery import GalleryService
from app.services.maps import MapService
from tests.authorization_helpers import campaign_context, create_user
from tests.test_protected_files import ProtectedFileTestCase, png_bytes


def upload():
    return SimpleNamespace(filename="keep.png", file=io.BytesIO(png_bytes()), content_type="image/png")


class MapTests(ProtectedFileTestCase):
    def setUp(self):
        super().setUp()
        self.engine = create_engine("sqlite://")
        self.addCleanup(self.engine.dispose)
        event.listen(self.engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
        SQLModel.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.addCleanup(self.db.close)
        self.owner = campaign_context(self.db, Campaign(name="Coast"))
        self.maps = MapService(self.owner)
        self.gallery = GalleryService(self.owner)
        self.keep = Location(campaign_id=self.owner.campaign_id, name="Keep")
        self.guild = Faction(campaign_id=self.owner.campaign_id, name="Guild")
        self.db.add_all([self.keep, self.guild])
        self.db.commit()

    def test_upgrade_create_and_remove_links(self):
        with self.engine.begin() as connection:
            for table in ("map_image", "map_link", "campaign_map"):
                connection.execute(text(f"DROP TABLE {table}"))
            connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
            connection.execute(text("INSERT INTO alembic_version VALUES ('0007_gallery')"))
        run_database_migrations(self.engine)
        self.assertEqual(2, len(self.maps.targets()))
        data = MapData(name="Keep", category="Building", tags=["Tower", "tower"], links=[
            MapReference(kind="faction", id=self.guild.id),
            MapReference(kind="location", id=self.keep.id),
        ])
        item = self.maps.save(data, upload())
        self.assertEqual(["Tower"], item.tags)
        self.assertEqual(2, len(item.links))
        self.assertEqual(item.id, self.gallery.list_images("location", self.keep.id).maps[0].id)
        self.guild.name = "Scouts"
        self.db.delete(self.keep)
        self.db.commit()
        self.assertEqual(["Scouts"], [link.label for link in self.maps.list_maps()[0].links])
        updated = self.maps.save(MapData(name="Tower"), map_id=item.id, revision=item.revision)
        self.assertEqual([], self.gallery.list_images("faction", self.guild.id).maps)
        self.assertEqual((png_bytes(), "image/png"), self.maps.content(item.id, False))
        self.assertEqual("image/webp", self.maps.content(item.id, True)[1])
        with self.assertRaises(HTTPException) as stale:
            self.maps.delete(item.id, item.revision)
        self.assertEqual(409, stale.exception.status_code)
        self.maps.delete(item.id, updated.revision)
        self.assertEqual([], self.maps.list_maps())

    def test_promotion_is_atomic_and_campaign_scoped(self):
        self.gallery.upload("location", self.keep.id, upload(), "Keep")
        image_id = self.gallery.list_images().images[0].url.split("/")[-1]
        other = campaign_context(self.db, Campaign(name="Other"))
        elsewhere = Location(campaign_id=other.campaign_id, name="Far away")
        self.db.add(elsewhere)
        self.db.commit()
        with self.assertRaises(HTTPException):
            self.maps.save(MapData(name="Keep", links=[
                MapReference(kind="location", id=elsewhere.id),
            ]), gallery_id=image_id)
        self.assertEqual([], self.maps.list_maps())
        self.assertEqual(1, len(self.gallery.list_images().images))
        with self.assertRaises(HTTPException):
            MapService(other).save(MapData(name="Theft"), gallery_id=image_id)
        item = self.maps.save(MapData(name="Keep"), gallery_id=image_id)
        self.assertEqual(self.keep.id, item.links[0].id)
        self.assertEqual([], self.gallery.list_images().images)
        self.assertEqual(png_bytes(), self.maps.content(item.id, False)[0])
        with self.assertRaises(HTTPException):
            MapService(other).content(item.id, True)
        with self.assertRaises(HTTPException):
            self.maps.save(MapData(name="Duplicate"), gallery_id=image_id)

    def test_promotion_checks_character_rights_and_viewers_cannot_write(self):
        person = Person(name="Ada", campaign_id=self.owner.campaign_id)
        self.db.add(person)
        self.db.flush()
        self.db.add(CharacterProfile(person_id=person.id))
        self.gallery.upload("person", person.id, upload(), "Ada")
        image_id = self.gallery.list_images().images[0].url.split("/")[-1]
        member = MapService(campaign_context(
            self.db, self.owner.campaign, role=CampaignRole.MEMBER, user=create_user(self.db),
        ))
        viewer = MapService(campaign_context(
            self.db, self.owner.campaign, role=CampaignRole.VIEWER, user=create_user(self.db),
        ))
        self.db.commit()
        with self.assertRaises(HTTPException) as denied:
            member.save(MapData(name="Ada"), gallery_id=image_id)
        self.assertEqual(403, denied.exception.status_code)
        with self.assertRaises(HTTPException):
            viewer.save(MapData(name="Keep"), upload())
        item = self.maps.save(MapData(name="Ada"), gallery_id=image_id)
        self.assertTrue(viewer.list_maps()[0].links[0].character)
        with self.assertRaises(HTTPException):
            viewer.delete(item.id, item.revision)

    def test_search_tags_and_backup_round_trip(self):
        item = self.maps.save(MapData(
            name="Coastline", description="Old chart", category="Region", tags=["Shipwrecks"],
            links=[MapReference(kind="location", id=self.keep.id)],
        ), upload())
        self.assertIn("Shipwrecks", [tag.label for tag in TagService(self.owner).suggestions()])
        search = SearchService(self.owner)
        for query in ("coast", "chart", "region", "wreck"):
            result, = search.search(SearchQueryDto(query=query, resource_types=["map"])).results
            self.assertEqual(item.id, result.resource_id)
        backup = CampaignBackupService(self.db, self.owner.user)
        archive = backup.export(self.owner)
        restored = backup.import_archive(archive.path.read_bytes())
        service = MapService(backup.campaigns.get_context(restored.id))
        copy, = service.list_maps()
        self.assertNotEqual(item.id, copy.id)
        self.assertNotEqual(self.keep.id, copy.links[0].id)
        self.assertEqual("Keep", copy.links[0].label)
        self.assertEqual(item.tags, copy.tags)
        self.assertEqual(png_bytes(), service.content(copy.id, False)[0])
