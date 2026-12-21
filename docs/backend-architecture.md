# Backend architecture

This document describes the current backend structure and the conventions that
new backend work should preserve. The completed implementation plan is retained
in the [July 2026 backend refactoring record](archive/backend-refactoring-2026-07.md).

## Runtime

DnD Notes uses one FastAPI/Uvicorn process in production. It serves:

- the JSON API under `/api`;
- authorized campaign images and portraits under campaign-scoped API routes;
- one-request campaign backup downloads backed by transient files;
- the compiled Vue frontend at `/`; and
- Vue Router history routes through the frontend catch-all.

`app/application.py` constructs the application, registers every API router
before mounting the frontend catch-all, and owns startup initialization.
`app/main.py` is the ASGI compatibility entry point. The typed launcher in
`backend/run.py` validates configuration before constructing the application.

## Package boundaries

```text
backend/app/
  auth/               Local identity, credentials, login, and browser sessions
  authorization/      Campaign context, roles, memberships, and invitations
  dependencies/       Reusable FastAPI request dependencies
  migrations/         Ordered SQLite schema migrations
  models/
    api/               Explicit request, response, and backup models
    database/          SQLModel persistence models and relationships
    enums/             Shared domain enumerations
  routers/             HTTP paths, inputs, outputs, and status codes
  services/            Domain operations and transaction coordination
  tags/                Stateless parsing plus focused tag query helpers
  application.py       FastAPI construction and startup lifecycle
  app_paths.py         Platform-specific persistent paths
  backup_downloads.py  Private download responses and cleanup behavior
  config.py            Typed launch configuration and deployment validation
  file_storage.py      Shared validation and filesystem primitives
  frontend.py          Compiled-frontend mounting and history fallback
```

### Campaign admission

Server account admission and campaign admission are separate. A system
administrator first creates an activation-pending local account. A campaign
owner can then issue that active or pending account a campaign invitation.
The pending account must activate and sign in before redeeming the campaign
token.

Campaign invitation tokens are random and stored only as SHA-256 digests.
Issuing a replacement invalidates the previous token. Redemption verifies the
exact signed-in user, expiry, revocation state, campaign state, and current
membership before atomically consuming the token and creating membership.
Invalid attempts use a keyed source throttle. A token presented by a different
signed-in user receives the same invalid-invitation response and never reveals
the intended account. The frontend places issued tokens in URL fragments,
which are not sent in HTTP request targets, carries them across login in
session storage, removes them on entry, and submits them only in the protected
acceptance request body.

Direct membership creation by username is not an API operation. Owners manage
roles, character assignments, removals, invitations, and explicit ownership
transfer through the campaign authorization domain. Last-owner checks remain
transactional, and account deletion revokes unaccepted invitations involving
the deleted account.

### Protected files

Stored image paths are internal persistence details and are never exposed as
web paths. Campaign image records and character-profile relationships prove
which campaign owns each file. Asset requests first resolve an authorized
`CampaignContext`, then map the requested campaign or character ID to its
stored path.

Uploaded and restored images are decoded before storage, with byte, pixel,
animation, MIME, filename, and extension limits. Files are revalidated before
delivery and responses use private, no-store caching.

Campaign exports are generated outside the asset directory and returned
directly by the authorized export request. The response deletes its temporary
archive after transfer; startup, an hourly cleanup cycle, and subsequent
exports also remove expired archives left by interrupted processes.

### Routers

Routers should remain thin. They:

- declare paths, methods, status codes, and response models;
- resolve request dependencies;
- pass validated input to a service; and
- translate domain failures into HTTP responses where necessary.

Routers should not import operations from other routers or own reusable database
logic.

### Dependencies and campaign context

`app/authorization/dependencies.py` resolves the authenticated user's
campaign membership and checks the capability required by each route.

Campaign-scoped services receive one request-scoped `CampaignContext` containing
the database session and verified campaign. Service methods therefore do not
repeat `campaign` or `campaign_id` parameters, and one service instance cannot
accidentally operate across campaign boundaries.

Application-wide operations, such as campaign creation and backup import, use
the database session directly until a new campaign has been flushed and a
context can be established.

### Services

Services own application behavior, domain validation, persistence coordination,
response conversion, and transaction boundaries. A service should represent a
cohesive resource domain or orchestration feature, not mechanically mirror
every database table.

Services use composition instead of inheritance:

- `CharacterService` composes person operations because a character profile is
  backed by a person.
- `CharacterNoteService` and `BackstoryNoteService` share private note
  mechanics while preserving separate models and public APIs.
- `EpisodeService` owns played-game notes and composes `RollService` for rolls
  stored beneath an episode.
- `CampaignBackupService` composes domain services instead of reimplementing
  their rules.
- `LocationService` and `FactionService` coordinate relationship-backed tags
  through the shared campaign context.
- `SearchService` owns campaign-scoped matching, weighting, filtering, and
  result ordering.
- `TagService` owns database-backed tag synchronization, relationships, reverse
  references, search matching, refresh, and deletion cleanup.

Stateless tag parsing and formatting remain pure functions in `app/tags`.

### Episode terminology and compatibility

`Episode` is the backend domain term for one played game and its notes/rolls.
This avoids collisions with SQLModel database `Session` objects and
authentication `AuthSession` records.

Existing compatibility boundaries deliberately keep their released names:

- the database table remains `sessionnote`, with `session_id` roll foreign keys;
- HTTP routes remain under `/api/campaigns/{campaign_id}/sessions`;
- request/response fields retain `session_id`, `session_stats`, and
  `session_count`;
- tag resources continue to serialize as `"session"`; and
- campaign backups continue to serialize their episode collection as
  `sessions`.

Session numbers are presentation-only chronological positions inferred by the
frontend from the active session list. Episode storage and API responses use
stable IDs and remain ordered by ID; session views sort by date and use ID as a
deterministic tie-breaker for sessions on the same date.

Those names may change only through an explicit API, database, or backup-schema
migration. New internal backend code should otherwise use `Episode`.

## Transactions

A complete mutation has one visible transaction owner.

- A standalone service operation owns commit, rollback, refresh, and response
  construction.
- A composable `stage_*` operation flushes and synchronizes state without
  committing, allowing a coordinating service to retain the transaction.
- Read-after-write responses are constructed only after generated IDs,
  relationships, totals, and timestamps are current.
- A resource from another campaign normally produces the same not-found result
  as a missing resource.

### Uploaded files

`file_storage.py` provides shared validation, safe paths, and filesystem
operations. The resource service owns the surrounding database transaction and
file lifecycle:

- newly written files are removed when the database mutation fails;
- replaced files are removed only after the replacement state commits; and
- deletion cleanup targets only files owned by the affected resource.

## API models and mutation responses

Public transport models live in `app/models/api`; database models do not double
as ad hoc response dictionaries.

Mutations return the smallest authoritative state needed by active consumers:

- top-level creation and updates return the complete refreshed read model;
- top-level deletion returns a typed response containing `deleted_id`;
- a small nested aggregate may be returned when several displayed values change
  together, as inventory mutations do with `InventoryRead`;
- a typed envelope may contain multiple independently useful models, as roll
  mutations do with session and campaign statistics; and
- full collections are reserved for true bulk operations or server-owned
  ordering that cannot be updated safely on the client.

The frontend applies returned state locally and preserves the ordering used by
the corresponding collection endpoint. It should not immediately issue a
compensating GET for data already present in a mutation response.

Every API operation must declare an explicit success-response schema. Frontend
API failures consistently expose `error` and `message`, including validation
errors.

Roll entries belong to the authenticated user who recorded them, independently
of character assignment. Raw session rolls, deletion, and campaign/session
statistics are scoped to that user. Session responses may additionally expose
aggregate counts, averages, and luck for other contributors, but never their
editable raw roll list.

Each player has an independent revision per session. A missing `roll_history`
row means revision 1, including for imported rolls. The first write creates
the counter in the same transaction as the roll change. Clearing rolls keeps
the counter so older requests still conflict. Roll changes emit `rolls`
events and leave the shared session note's revision unchanged.

Roll clients read `revision` from `GET /api/campaigns/{campaign_id}/rolls/sessions/{episode_id}`
and send it as `expected_roll_revision` when adding or clearing rolls. Each
successful write returns the next value in `session_stats.revision`.
Session edits still use `expected_revision` from the note. The distinct query
parameter prevents older clients from writing a roll revision back to a note.

## Campaign backups

Campaign backup is an orchestration feature. `CampaignBackupService` owns
archive parsing, asset collection, serialization, ID remapping, operation
ordering, and the encompassing import transaction.

Resource rules remain in their domain services. Those services provide:

- deterministically ordered collection conversion for export; and
- composable import operations that participate in the backup transaction
  without committing independently.

Backup import must be atomic. Invalid archives return a client error without
leaving a partially created campaign or orphaned imported files.

Ordinary downloadable campaign backups contain only the exporter's raw rolls;
elevated offline-maintenance exports remain complete. On import, serialized
rolls belong to the importing user. Infrastructure backups preserve the
original roll ownership directly in the database.

Changing the backup schema or archive layout requires explicit compatibility
planning and migration tests.

## Persistence and migrations

SQLite data and uploads live in the platform-specific user-data directory
selected by `platformdirs`, outside the executable and source tree.

The engine is configured lazily during application startup from typed settings.
Local mode defaults to the platform data-directory SQLite file; hosted
configuration references a PostgreSQL URL through an environment variable.
Request dependencies resolve the initialized engine rather than importing a
hard-coded global connection.

Every initialized database has one `Installation` row. It records the
installation identity, deployment mode, and initialization time. Startup
rejects a requested mode that differs from the stored mode. User accounts and
administrator credentials are separate application-managed records.

Hosted local identity is an independent application domain under `app/auth`.
Its persistence state is split across `User`, `PasswordCredential`,
`AuthSession`, `AccountToken`, `LoginThrottle`, and `SecurityEvent`. Password
operations go through
`auth/passwords.py`, which delegates hashing and verification to
`argon2-cffi`, upgrades hashes after successful verification when parameters
change, and revokes server-side sessions during password reset. Offline
administrator creation and password reset use the same authentication-domain
services while holding the installation lock.

The authentication foundation issues independent random session and CSRF
tokens. Only SHA-256 token digests are persisted. Sessions have renewable idle
expiry, an absolute expiry ceiling, explicit revocation, and account-state
checks. Authentication request dependencies and routes remain inside the same
domain package; resource services do not import password or login mechanics.
The authentication router returns the session token only in a host-only,
secure, HTTP-only cookie and returns the session-bound CSRF token in the
response body. Hosted mode mounts these routes and protects every other API
path, including uploaded files, with session authentication and CSRF checks
for unsafe methods. Local mode seeds one non-login internal user instead of
exposing a hosted authentication bypass.

System administrators create pending accounts through one-time activation
tokens and may issue one-time password-reset tokens. Raw account tokens are
returned once for the administrator to share and only their SHA-256 digests
are stored. Password resets revoke existing sessions. Account deletion removes
the credential, revokes sessions and active account tokens, and retains a
tombstoned user row.

Login defenses combine username/account lockout with a keyed, source-aware
throttle. The source key is an HMAC derived from the runtime session secret, so
throttle and security-event rows do not retain a raw network address.
Pre-installation databases containing campaigns can be claimed only by local
mode; moving desktop data into hosted mode remains an explicit import process.

Alembic in `app/migrations/portable` owns the cross-database migration history.
Its first revision is a current-schema baseline used to create empty SQLite and
PostgreSQL databases.

SQLite databases without Alembic history use the numbered migrations through
legacy version 7 and the development hook. Startup stamps the baseline and
runs every subsequent Alembic upgrade. Databases with Alembic history start
at their recorded revision. Before upgrading an older SQLite user version,
startup preserves a `.pre-v7.bak` copy if one does not already exist.
SQLite must support native `DROP COLUMN` (3.35 or later) to remove stored
session numbers without rebuilding the parent table and cascading deletes
into `rollentry`. PostgreSQL requires an empty database or existing Alembic
history unless an operator follows an explicit adoption process.

PostgreSQL integration tests create a unique temporary schema and remove only
that generated schema. CI runs them against a disposable PostgreSQL service.

Normal startup holds an exclusive instance lock. The separate offline
maintenance command uses the same lock for non-secret inspection and
filesystem-backed campaign export.

## Verification expectations

Backend changes should include focused regression tests for their domain.
Cross-cutting API or architecture changes should additionally verify:

- campaign scoping and not-found behavior;
- commit, rollback, and uploaded-file cleanup;
- backup import/export round-tripping;
- tag and relationship synchronization;
- explicit OpenAPI response schemas;
- authoritative mutation responses;
- frontend type-checking; and
- the production frontend build.

Run the backend tests and frontend type-check using the commands in the root
[README](../README.md).
