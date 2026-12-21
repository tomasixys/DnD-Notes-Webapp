import re

from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlmodel import select

from app.models.api import (
    SearchField,
    SearchQueryDto,
    SearchResponseDto,
    SearchResultDto,
)
from app.models.api.search import SearchResourceType
from app.models.database import (
    BackstoryNote,
    CampaignMap,
    CharacterNote,
    Episode,
    Faction,
    Inventory,
    InventoryItem,
    Location,
    Person,
)
from app.models.enums import RelationshipType, ResourceType
from app.authorization.context import CampaignContext
from app.authorization.models import (
    BackstoryNoteGrant,
    CharacterNoteGrant,
)
from app.authorization.resource_policy import ResourceAccessPolicy
from app.services.tags import ResourceTags, TagService


SEARCHABLE_RESOURCE_TYPES: dict[str, SearchResourceType] = {
    **{kind.value: kind for kind in ResourceType},
    "inventory_item": "inventory_item",
    "map": "map",
}


def _create_like_pattern(query: str) -> str:
    escaped_query = (
        query.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    return f"%{escaped_query}%"


def _calculate_match_quality(value: str, query: str) -> float:
    text = value.casefold()
    phrase = query.casefold()

    if not text or phrase not in text:
        return 0.0
    if text == phrase:
        return 1.0
    if text.startswith(phrase):
        return 0.9
    if re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text):
        return 0.8
    return 0.65


def _evaluate_search_fields(
    query: str,
    fields: list[SearchField],
) -> tuple[list[str], float]:
    matches: list[tuple[str, float]] = []
    for field in fields:
        quality = _calculate_match_quality(field.value, query)
        if quality:
            matches.append((field.name, field.weight * quality))

    if not matches:
        return [], 0.0

    matched_fields = list(
        dict.fromkeys(field_name for field_name, _ in matches)
    )
    additional_field_bonus = min(
        0.15,
        0.03 * (len(matched_fields) - 1),
    )
    relevance = min(
        1.0,
        max(score for _, score in matches) + additional_field_bonus,
    )
    return matched_fields, round(relevance, 3)


class SearchService:
    def __init__(self, context: CampaignContext):
        self.context = context
        self.db = context.db
        self.tags = TagService(context)
        self.policy = ResourceAccessPolicy(context)

    def search(self, request: SearchQueryDto) -> SearchResponseDto:
        query = request.query.strip()
        if not query:
            raise HTTPException(
                status_code=422,
                detail="Search query cannot be blank",
            )

        requested_types = self._parse_requested_types(
            request.resource_types
        )
        pattern = _create_like_pattern(query)
        results: list[SearchResultDto] = []

        if ResourceType.PERSON in requested_types:
            people = self._find_people(pattern)
            links = self.tags.read_many(ResourceType.PERSON, [row.id for row in people])
            results.extend(
                self._person_result(row, query, links[row.id]) for row in people
            )
        if ResourceType.FACTION in requested_types:
            factions = self._find_factions(pattern)
            links = self.tags.read_many(ResourceType.FACTION, [row.id for row in factions])
            results.extend(
                self._faction_result(row, query, links[row.id]) for row in factions
            )
        if ResourceType.LOCATION in requested_types:
            locations = self._find_locations(pattern)
            links = self.tags.read_many(ResourceType.LOCATION, [row.id for row in locations])
            results.extend(
                self._location_result(row, query, links[row.id]) for row in locations
            )
        if ResourceType.EPISODE in requested_types:
            episodes = self._find_episodes(pattern)
            links = self.tags.read_many(ResourceType.EPISODE, [row.id for row in episodes])
            results.extend(
                self._episode_result(row, query, links[row.id]) for row in episodes
            )
        if ResourceType.CHARACTER_NOTE in requested_types:
            notes = self._find_character_notes(pattern)
            links = self.tags.read_many(
                ResourceType.CHARACTER_NOTE, [note.id for note, _ in notes]
            )
            results.extend(
                self._note_result(
                    note, query, ResourceType.CHARACTER_NOTE, name, links[note.id]
                )
                for note, name in notes
            )
        if ResourceType.BACKSTORY_NOTE in requested_types:
            notes = self._find_backstory_notes(pattern)
            links = self.tags.read_many(
                ResourceType.BACKSTORY_NOTE, [note.id for note, _ in notes]
            )
            results.extend(
                self._note_result(
                    note, query, ResourceType.BACKSTORY_NOTE, name, links[note.id]
                )
                for note, name in notes
            )

        if "inventory_item" in requested_types:
            results.extend(
                self._item_result(item, query) for item in self._find_items(pattern)
            )

        if "map" in requested_types:
            results.extend(self._map_results(query, pattern))

        results.sort(
            key=lambda result: (
                -result.relevance,
                result.title.casefold(),
            )
        )
        return SearchResponseDto(
            query=query,
            searched_resource_types=requested_types,
            total_count=len(results),
            results=results,
        )

    @staticmethod
    def _parse_requested_types(
        requested_types: list[str] | None,
    ) -> list[SearchResourceType]:
        if not requested_types or not any(requested_types):
            return list(SEARCHABLE_RESOURCE_TYPES.values())

        try:
            return list(
                dict.fromkeys(
                    SEARCHABLE_RESOURCE_TYPES[value.strip()]
                    for value in requested_types
                )
            )
        except KeyError:
            raise HTTPException(
                status_code=400,
                detail="Unknown search resource type",
            )

    def _tag_owner_ids(
        self,
        resource_type: ResourceType,
        pattern: str,
    ) -> list[int]:
        return self.tags.find_matching_owner_ids(
            resource_type,
            pattern,
        )

    def _map_results(self, query: str, pattern: str) -> list[SearchResultDto]:
        fields = {"name": 1.0, "tags": 0.85, "category": 0.7, "description": 0.55}
        items = self.db.exec(select(CampaignMap).where(
            CampaignMap.campaign_id == self.context.campaign_id,
            or_(*(getattr(CampaignMap, key).ilike(pattern, escape="\\") for key in fields)),
        ))
        results = []
        for item in items:
            matches, relevance = _evaluate_search_fields(query, [
                SearchField(key, getattr(item, key), weight) for key, weight in fields.items()
            ])
            results.append(SearchResultDto(
                campaign_id=self.context.campaign_id, resource_type="map", resource_id=item.id,
                title=item.name, context=f"{item.category} · Map", snippet=item.description,
                matched_fields=matches, relevance=relevance,
            ))
        return results

    def _find_items(self, pattern: str) -> list[InventoryItem]:
        # Only the first inventory is exposed by InventoryService.get_default.
        inventory_id = (
            select(Inventory.id)
            .where(Inventory.campaign_id == self.context.campaign_id)
            .order_by(Inventory.id)
            .limit(1)
            .scalar_subquery()
        )
        return self.db.exec(
            select(InventoryItem).where(
                InventoryItem.inventory_id == inventory_id,
                or_(
                    InventoryItem.name.ilike(pattern, escape="\\"),
                    InventoryItem.description.ilike(pattern, escape="\\"),
                    InventoryItem.category.ilike(pattern, escape="\\"),
                    func.replace(InventoryItem.rarity, "_", " ").ilike(pattern, escape="\\"),
                ),
            )
        ).all()

    def _item_result(self, item: InventoryItem, query: str) -> SearchResultDto:
        rarity = item.rarity.value.replace("_", " ") if item.rarity else ""
        category = item.category.value
        matched_fields, relevance = _evaluate_search_fields(
            query,
            [
                SearchField("name", item.name, 1.0),
                SearchField("category", category, 0.7),
                SearchField("rarity", rarity, 0.7),
                SearchField("description", item.description, 0.55),
            ],
        )
        labels = [category.capitalize(), rarity.capitalize(), f"×{item.quantity}"]
        return SearchResultDto(
            campaign_id=self.context.campaign_id,
            resource_type="inventory_item",
            resource_id=item.id,
            title=item.name,
            context=" · ".join(label for label in labels if label),
            snippet=item.description,
            matched_fields=matched_fields,
            relevance=relevance,
        )

    def _find_people(self, pattern: str) -> list[Person]:
        conditions = [
            Person.name.ilike(pattern, escape="\\"),
            Person.role.ilike(pattern, escape="\\"),
            Person.description.ilike(pattern, escape="\\"),
        ]
        tag_owner_ids = self._tag_owner_ids(
            ResourceType.PERSON,
            pattern,
        )
        if tag_owner_ids:
            conditions.append(Person.id.in_(tag_owner_ids))

        return self.db.exec(
            select(Person)
            .where(
                Person.campaign_id == self.context.campaign_id
            )
            .where(or_(*conditions))
        ).all()

    def _find_factions(self, pattern: str) -> list[Faction]:
        conditions = [
            Faction.name.ilike(pattern, escape="\\"),
            Faction.type.ilike(pattern, escape="\\"),
            Faction.description.ilike(pattern, escape="\\"),
        ]
        tag_owner_ids = self._tag_owner_ids(
            ResourceType.FACTION,
            pattern,
        )
        if tag_owner_ids:
            conditions.append(Faction.id.in_(tag_owner_ids))

        return self.db.exec(
            select(Faction)
            .where(
                Faction.campaign_id == self.context.campaign_id
            )
            .where(or_(*conditions))
        ).all()

    def _find_locations(self, pattern: str) -> list[Location]:
        conditions = [
            Location.name.ilike(pattern, escape="\\"),
            Location.type.ilike(pattern, escape="\\"),
            Location.description.ilike(pattern, escape="\\"),
        ]
        tag_owner_ids = self._tag_owner_ids(
            ResourceType.LOCATION,
            pattern,
        )
        if tag_owner_ids:
            conditions.append(Location.id.in_(tag_owner_ids))

        return self.db.exec(
            select(Location)
            .where(
                Location.campaign_id == self.context.campaign_id
            )
            .where(or_(*conditions))
        ).all()

    def _find_episodes(self, pattern: str) -> list[Episode]:
        conditions = [
            Episode.title.ilike(pattern, escape="\\"),
            Episode.date.ilike(pattern, escape="\\"),
            Episode.content.ilike(pattern, escape="\\"),
        ]
        tag_owner_ids = self._tag_owner_ids(
            ResourceType.EPISODE,
            pattern,
        )
        if tag_owner_ids:
            conditions.append(Episode.id.in_(tag_owner_ids))

        return self.db.exec(
            select(Episode)
            .where(
                Episode.campaign_id == self.context.campaign_id
            )
            .where(or_(*conditions))
        ).all()

    def _find_character_notes(
        self,
        pattern: str,
    ) -> list[tuple[CharacterNote, str]]:
        conditions = [
            CharacterNote.title.ilike(pattern, escape="\\"),
            CharacterNote.content.ilike(pattern, escape="\\"),
            Person.name.ilike(pattern, escape="\\"),
        ]
        tag_owner_ids = self._tag_owner_ids(
            ResourceType.CHARACTER_NOTE,
            pattern,
        )
        if tag_owner_ids:
            conditions.append(CharacterNote.id.in_(tag_owner_ids))

        return self.db.exec(
            select(CharacterNote, Person.name)
            .join(
                Person,
                Person.id == CharacterNote.character_person_id,
            )
            .where(
                CharacterNote.campaign_id == self.context.campaign_id,
                Person.campaign_id == self.context.campaign_id,
            )
            .where(
                self.policy.readable_clause(
                    CharacterNote,
                    CharacterNoteGrant,
                )
            )
            .where(or_(*conditions))
        ).all()

    def _find_backstory_notes(
        self,
        pattern: str,
    ) -> list[tuple[BackstoryNote, str]]:
        conditions = [
            BackstoryNote.title.ilike(pattern, escape="\\"),
            BackstoryNote.content.ilike(pattern, escape="\\"),
            Person.name.ilike(pattern, escape="\\"),
        ]
        tag_owner_ids = self._tag_owner_ids(
            ResourceType.BACKSTORY_NOTE,
            pattern,
        )
        if tag_owner_ids:
            conditions.append(BackstoryNote.id.in_(tag_owner_ids))

        return self.db.exec(
            select(BackstoryNote, Person.name)
            .join(
                Person,
                Person.id == BackstoryNote.character_person_id,
            )
            .where(
                BackstoryNote.campaign_id == self.context.campaign_id,
                Person.campaign_id == self.context.campaign_id,
            )
            .where(
                self.policy.readable_clause(
                    BackstoryNote,
                    BackstoryNoteGrant,
                )
            )
            .where(or_(*conditions))
        ).all()

    def _person_result(
        self,
        person: Person,
        query: str,
        links: ResourceTags,
    ) -> SearchResultDto:
        faction = links.relationships.get(RelationshipType.MEMBER_OF)
        location = links.relationships.get(RelationshipType.LOCATED_IN)
        matched_fields, relevance = _evaluate_search_fields(
            query,
            [
                SearchField("name", person.name, 1.0),
                SearchField("role", person.role, 0.7),
                SearchField(
                    "faction",
                    faction.label if faction else "",
                    0.7,
                ),
                SearchField(
                    "location",
                    location.label if location else "",
                    0.7,
                ),
                self._tag_field(links),
                SearchField(
                    "description",
                    person.description,
                    0.55,
                ),
            ],
        )
        return SearchResultDto(
            campaign_id=self.context.campaign_id,
            resource_type=ResourceType.PERSON,
            resource_id=person.id,
            title=person.name,
            context=person.role or "",
            snippet=person.description or "",
            matched_fields=matched_fields,
            relevance=relevance,
        )

    def _faction_result(
        self,
        faction: Faction,
        query: str,
        links: ResourceTags,
    ) -> SearchResultDto:
        location = links.relationships.get(RelationshipType.BASED_IN)
        matched_fields, relevance = _evaluate_search_fields(
            query,
            [
                SearchField("name", faction.name, 1.0),
                SearchField("type", faction.type, 0.7),
                SearchField(
                    "location",
                    location.label if location else "",
                    0.7,
                ),
                self._tag_field(links),
                SearchField(
                    "description",
                    faction.description,
                    0.55,
                ),
            ],
        )
        return SearchResultDto(
            campaign_id=self.context.campaign_id,
            resource_type=ResourceType.FACTION,
            resource_id=faction.id,
            title=faction.name,
            context=faction.type or "",
            snippet=faction.description or "",
            matched_fields=matched_fields,
            relevance=relevance,
        )

    def _location_result(
        self,
        location: Location,
        query: str,
        links: ResourceTags,
    ) -> SearchResultDto:
        parent_location = links.relationships.get(RelationshipType.PART_OF)
        matched_fields, relevance = _evaluate_search_fields(
            query,
            [
                SearchField("name", location.name, 1.0),
                SearchField("type", location.type, 0.7),
                self._tag_field(links),
                SearchField(
                    "description",
                    location.description,
                    0.55,
                ),
                SearchField(
                    "parent_location",
                    parent_location.label if parent_location else "",
                    0.7,
                ),
            ],
        )
        return SearchResultDto(
            campaign_id=self.context.campaign_id,
            resource_type=ResourceType.LOCATION,
            resource_id=location.id,
            title=location.name,
            context=location.type or "",
            snippet=location.description or "",
            matched_fields=matched_fields,
            relevance=relevance,
        )

    def _episode_result(
        self,
        episode: Episode,
        query: str,
        links: ResourceTags,
    ) -> SearchResultDto:
        matched_fields, relevance = _evaluate_search_fields(
            query,
            [
                SearchField("title", episode.title, 1.0),
                SearchField("date", episode.date, 0.65),
                self._tag_field(links),
                SearchField(
                    "description",
                    episode.content,
                    0.55,
                ),
            ],
        )
        return SearchResultDto(
            campaign_id=self.context.campaign_id,
            resource_type=ResourceType.EPISODE,
            resource_id=episode.id,
            title=episode.title,
            context=episode.date,
            snippet=episode.content or "",
            matched_fields=matched_fields,
            relevance=relevance,
        )

    def _note_result(
        self,
        note: CharacterNote | BackstoryNote,
        query: str,
        resource_type: ResourceType,
        character_name: str,
        links: ResourceTags,
    ) -> SearchResultDto:
        matched_fields, relevance = _evaluate_search_fields(
            query,
            [
                SearchField("title", note.title, 1.0),
                self._tag_field(links),
                SearchField("character", character_name, 0.7),
                SearchField("content", note.content, 0.55),
            ],
        )
        context_label = (
            "Character note"
            if resource_type == ResourceType.CHARACTER_NOTE
            else "Backstory"
        )
        return SearchResultDto(
            campaign_id=self.context.campaign_id,
            resource_type=resource_type,
            resource_id=note.id,
            parent_resource_id=note.character_person_id,
            title=note.title,
            context=f"{context_label} · {character_name}",
            snippet=note.content or "",
            matched_fields=matched_fields,
            relevance=relevance,
        )

    @staticmethod
    def _tag_field(links: ResourceTags) -> SearchField:
        return SearchField("tags", " ".join(tag.value for tag in links.tags), 0.85)
