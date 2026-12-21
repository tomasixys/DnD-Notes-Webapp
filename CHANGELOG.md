# Changelog

All notable changes to DnD Notes are documented in this file.

The project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html),
and this changelog follows the structure described by
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [1.1.0] - 2026-12-21

### Added

- Open Gallery → Maps to upload, categorize and tag maps. Link one map to
  multiple sessions, people, characters, locations or factions. Maps appear
  on linked entries and in campaign search.
- Pan, zoom and view maps fullscreen. Use Promote to map on an attachment to
  move it into Maps and keep its link to the original entry.
- Campaign backups now preserve maps, their original images, links and gallery
  attachments. Version 1.1.0 can still import earlier campaign backups.
- Attach captioned images to sessions, people, locations and factions. Everyone
  in the campaign can see them. Character images also appear under People.
- Browse campaign images in Gallery, filter by source, and open an image to
  see it at actual size or jump to its entry. Character → Images shows larger
  pictures and the existing portrait.
- Open a campaign cover or character portrait directly in the image viewer.
- Search the party inventory by item name, description, category or rarity.
  Use the Inventory filter to narrow results and open an item directly.
- Delete your last roll in a session without clearing earlier rolls. The button
  shows the roll value and both session and campaign statistics update immediately.
- Open “Referenced by” on an entry to find sessions, people, places, factions
  and readable character entries that link to it. Linked notes open on their
  character, and tags show when a name is missing or has multiple matches.
- Tag fields suggest existing campaign tags and linked entries as you type.
  Faction, location and parent location fields also suggest matching names.
  Use the arrow keys and Enter, or tap a suggestion on a phone.
- Added Changelog and Known Issues pages to the account menu.
- Users can report issues from inside the application and track their status.
  Reports remain private until an administrator acknowledges and publishes
  them as known issues.
- Added an account-menu notification badge for pending campaign invitations,
  changelog updates, server-role changes, and issue reports awaiting
  administrator review.

### Changed

- Saves and transfers show activity and completion messages. Failed searches
  offer a retry, and the browser console no longer logs queries or results.
- Character profiles explain campaign sharing before you write. Notes and
  backstory show the audience first and label private, restricted and campaign entries.
- The dashboard has buttons to resume the latest session by play date and
  open your character. It also shows up to five recently viewed shared entries
  for this campaign in this tab.
  Signing out or losing campaign access clears the corresponding history.
- Campaign links include the campaign ID. Older links use the selected
  campaign, and unavailable campaign links show an access message.
- Destructive actions now use a shared confirmation dialog. Dialogs support
  Escape, keep focus inside and return it to the previous control on dismissal.
- The header keeps the account button in reach on smaller screens. A compact
  menu replaces the scrolling links, and phone users can expand search on demand.
  Section tabs stay visible while browsing.
- On narrow screens, a session picker replaces the full list so you can
  reach notes and rolls without scrolling through earlier sessions.
- Resolved and rejected issue reports now move out of the active administrator
  queue into a separate closed-report history, where they can still be reopened.
- Sessions are now sorted and numbered by their played date. New sessions
  default to today's date, and adding an older session places it correctly in
  the timeline without renumbering stored records.
- Rolls are now kept separate for each player account instead of being mixed
  together. Players see their own roll history and can compare it with
  read-only summary statistics from other players.
- Reload open tabs after upgrading. Adding or deleting rolls now requires
  `expected_roll_revision` from the player's session roll statistics.

### Security

- Updated Vite, semver and source-map-js to address security issues in
  the frontend development and build tools.
- Updated AnyIO to 4.14.2 and Pillow to 13.0.0 to address known
  vulnerabilities in both libraries.

### Fixed

- Inventory warns before leaving unsaved item or purse changes and rejects
  invalid coin amounts before updating balances.
- Reduced database queries when loading people, places, factions, sessions
  and campaign search results.
- File uploads and backup downloads now have a longer timeout. Interrupted
  downloads report an error without saving an incomplete file.
- People, locations and factions now report failed requests and support retrying loads.
- Unsaved campaign, character and world edits prompt before navigation.
- Added confirmation before deleting people, locations, factions, character
  notes and portraits, or removing members and transferring ownership.
- Deleted accounts no longer appear in the administration user list.
  When someone reuses a deleted username, only the new account appears.
- SQLite upgrades preserve existing rolls when removing session numbers.
  Startup also repairs the missing issue reports table on affected upgrades.
- Session drafts stay with their original session across Notes and Rolls.
  Leaving an edited session or reloading the page prompts before discarding
  changes. Failed session loads no longer appear as empty campaigns.
- Recording rolls no longer conflicts with another player's rolls or with
  edits to shared session notes.
- Only campaign owners can select an existing People entry when creating
  a character.
- Corrected a garbled separator in character note and backstory search results.
- Scrolling past the end of a long resource list now continues scrolling the
  main page naturally.

## [1.0.0] - 2026-09-11

### Added

- Added the hosted, multi-user version of DnD Notes with invite-only accounts,
  secure sign-in, password recovery, and persistent browser sessions.
- Added campaign owners, members, and viewers, along with campaign invitations,
  member management, character assignments, and ownership transfer.
- Added private character profiles with portraits, active-character selection,
  personal notes, and backstory entries. Notes and backstories can be private,
  restricted to selected users, or shared with the campaign.
- Added a party inventory with item quantities, categories, rarities, values,
  character ownership, campaign wealth totals, and a multi-currency purse.
- Added richer relationships between people, factions, and locations. Related
  people and faction members are shown automatically and link back to their
  entries.
- Added search support for character notes and backstories, including entries
  belonging to former characters.
- Added protection against conflicting edits from multiple tabs or devices.
  Remote-change notices preserve open forms and let users refresh when ready.
- Added an administration console for account status, password resets, session
  revocation, account deletion, administrator roles, and orphaned campaigns.
- Added a private-server Docker deployment with HTTPS, health checks,
  coordinated backups, restore checks, and a backup-first update command.

### Changed

- Moved account actions into the account menu and campaign member management
  into the Campaign Dashboard.
- Campaign backups downloaded by users now respect private and restricted note
  visibility. Members can export the campaign data they are allowed to see.
- Reference tags now represent relationships between entries and power derived
  lists such as a location's people and a faction's members.

### Fixed

- Remote-change notifications no longer interrupt unrelated browsing or report
  a tab's own successful edits as external changes.
- Deleting an active character no longer prevents that player from creating a
  replacement character.
- Character notes and backstories no longer load twice or briefly redirect
  away while opening an entry.
- Deleted usernames can be reused for new accounts without losing historical
  ownership and audit information.
- Renamed resources now update their reference tags without losing existing
  tag assignments.
- Direct resource links remain open after a refresh, and edited person details
  update immediately.
- Invalid backup imports no longer leave behind a partially created campaign.

## [0.2.0] - 2026-07-18

### Added

- Added campaign-wide search across sessions, people, locations, and factions.
- Added direct links to individual entries.
- Added shared campaign tags and clickable reference tags for sessions, people,
  locations, and factions.

### Changed

- Reworked the header, dashboard, and resource pages into a more compact layout
  that leaves more room for campaign content.
- Campaign search and backups now include shared tags.

### Fixed

- Opening the application without a selected campaign now leads to the Campaign
  Dashboard.
- Session links now consistently open the correct session.
- Deleting a referenced resource now leaves a clearly unresolved tag instead
  of a broken link.

## [0.1.0] - 2026-07-10

### Added

- Added the initial DnD Notes application with campaign creation and dashboards.
- Added campaign-scoped session notes, people, locations, and factions.
- Added session roll tracking and campaign roll statistics.
- Added image uploads and campaign backup and restore through ZIP archives.
- Added a standalone application build for local use.

[Unreleased]: https://github.com/tomasixys/DnD-Notes-Webapp/compare/dndnotes/v1.1.0...HEAD
[1.1.0]: https://github.com/tomasixys/DnD-Notes-Webapp/compare/dndnotes/v1.0.0...dndnotes/v1.1.0
[1.0.0]: https://github.com/tomasixys/DnD-Notes-Webapp/compare/dndnotes/v0.2.0...dndnotes/v1.0.0
[0.2.0]: https://github.com/tomasixys/DnD-Notes-Webapp/compare/dndnotes/v0.1.0...dndnotes/v0.2.0
[0.1.0]: https://github.com/tomasixys/DnD-Notes-Webapp/releases/tag/dndnotes/v0.1.0
