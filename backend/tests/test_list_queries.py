import unittest

from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from app.models.api import FactionData, LocationData, PersonData, SearchQueryDto
from app.models.database import Campaign, Episode, Faction, Location, Person
from app.routers.factions import get_factions_for_campaign
from app.routers.locations import get_locations_for_campaign
from app.routers.people import get_people_for_campaign
from app.services.episodes import EpisodeService
from app.services.factions import FactionService
from app.services.locations import LocationService
from app.services.people import PersonService
from app.services.search import SearchService
from app.services.tags import TagService
from app.models.enums import ResourceType, RelationshipType
from tests.authorization_helpers import campaign_context


class ListQueryTests(unittest.TestCase):
    def test_batch_reads_match_individual_relationships_and_reverse_links(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        SQLModel.metadata.create_all(engine)
        with Session(engine) as db:
            context = campaign_context(db, Campaign(name="Coast"))
            places = LocationService(context)
            factions = FactionService(context)
            people = PersonService(context)
            for name in ("North", "South"):
                places.create(LocationData(name=name))
                factions.create(FactionData(name=f"{name} Guild", location=name))
                people.create(PersonData(
                    name=f"{name} Guard", location=name,
                    faction=f"{name} Guild", tags=["watch", name],
                ))

            for service in (places, factions, people):
                self.assertEqual(
                    [service.to_read(row) for row in service.list()],
                    service.list_reads(),
                )
            for place in places.list_reads():
                self.assertEqual([f"{place.name} Guard"], [p.label for p in place.people])
            for faction in factions.list_reads():
                self.assertEqual(
                    [f"{faction.location.label} Guard"],
                    [p.label for p in faction.members],
                )

    def test_discovery_groups_duplicate_titles_and_includes_named_relationships(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        SQLModel.metadata.create_all(engine)
        with Session(engine) as db:
            context = campaign_context(db, Campaign(name="Coast"))
            town = LocationService(context).create(LocationData(name="Port"))
            PersonService(context).create(PersonData(name="Guard", location="Port"))
            FactionService(context).create(FactionData(name="Guild", location="Port"))
            for title in ("Night Watch", "night   WATCH"):
                db.add(Episode(campaign_id=context.campaign_id, title=title, date="2026-01-01"))
            db.flush()
            service = TagService(context)
            matches = [s for s in service.suggestions() if s.reference_type == ResourceType.EPISODE]
            self.assertEqual(1, len(matches))
            self.assertTrue(matches[0].ambiguous)
            self.assertIsNone(matches[0].reference_id)
            self.assertEqual(
                {("Guard", RelationshipType.LOCATED_IN), ("Guild", RelationshipType.BASED_IN)},
                {(link.label, link.relationship)
                 for link in service.links(ResourceType.LOCATION, town.id).incoming},
            )

    def test_query_counts_stay_bounded_as_lists_grow(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        SQLModel.metadata.create_all(engine)
        queries = []

        @event.listens_for(engine, "before_cursor_execute")
        def count_selects(conn, cursor, statement, parameters, context, many):
            if statement.lstrip().upper().startswith("SELECT"):
                queries.append(statement)

        with Session(engine) as db:
            context = campaign_context(db, Campaign(name="Coast"))
            operations = {
                "people": lambda: get_people_for_campaign(context),
                "sessions": EpisodeService(context).list_for_campaign,
                "locations": lambda: get_locations_for_campaign(context),
                "factions": lambda: get_factions_for_campaign(context),
                "search": lambda: SearchService(context).search(
                    SearchQueryDto(query="Match")
                ).results,
            }
            baseline = {}
            for start, size in [(0, 1), (1, 100)]:
                for index in range(start, size):
                    name = f"Match {index}"
                    db.add_all([
                        Person(campaign_id=context.campaign_id, name=name),
                        Episode(campaign_id=context.campaign_id, title=name, date="2026-01-01"),
                        Location(campaign_id=context.campaign_id, name=f"Place {index}"),
                        Faction(campaign_id=context.campaign_id, name=f"Guild {index}"),
                    ])
                db.flush()
                for label, operation in operations.items():
                    with self.subTest(operation=label, size=size):
                        queries.clear()
                        rows = operation()
                        self.assertEqual(size * (2 if label == "search" else 1), len(rows))
                        baseline.setdefault(label, len(queries))
                        self.assertEqual(baseline[label], len(queries))
