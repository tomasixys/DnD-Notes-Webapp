# DnD Notes

DnD Notes is a local campaign-management application for keeping campaign
information, session notes, characters, relationships, rolls, and party
inventory in one place.

The Vue frontend and FastAPI backend are packaged as a single application.
FastAPI serves both the JSON API and compiled frontend. Local mode uses SQLite
and the operating system's application-data directory; hosted mode uses
PostgreSQL and an explicitly configured protected filesystem directory.

## Features

- Create, select, edit, back up, restore, and delete campaigns.
- Record session notes and session-specific dice rolls and statistics.
- Track people, locations, factions, and typed relationships between them.
- Create campaign-visible character profiles with portraits and control who
  can read individual notes and backstory entries.
- Manage a party inventory with item quantities, categories, rarity, values,
  and a multi-denomination purse.
- Add free-form and typed reference tags that link related entries.
- Search campaign resources, including character notes and backstory.
- Link directly to individual resources through their URLs.
- Invite existing server accounts into campaigns and manage member roles.

DnD Notes supports the established local single-user mode and an authenticated
server mode for private hosting. Server mode
keeps application-managed user accounts, PostgreSQL data, and protected files
under the operator's control. Campaign membership and resource authorization
are enforced across the API and reflected in the authenticated frontend.
Campaign images, portraits, and backup downloads are protected by those same
membership boundaries. Controlled campaign invitations, one-time account
activation, role changes, removal, leaving, and ownership transfer are
available without requiring an email provider. Character notes and backstory
support campaign-wide, restricted, and private visibility.

## Campaign gallery

Use **Add image** on a saved session, person, location or faction. Character →
Images shares a collection with the corresponding person. All campaign members
can view these images. Only the owner or assigned player can manage images for
a character. Removing a character profile leaves the person's attachments in
place. Deleting the person or another parent entry removes its attachments.

Gallery includes campaign covers, banners and portraits. Select a thumbnail to
see the original or open the source entry. JPEG, PNG, GIF and WebP uploads have
a 10 MB per-file limit. New attachments and their previews are stored in the
database. Campaign exports include originals and regenerate previews on import.
The existing 100 MB campaign archive limit still applies to image-heavy exports.

### Maps

Open **Gallery → Maps** to create a map, or open a resource attachment and
choose **Promote to map**. Promotion moves the image to Maps and keeps a link
to its original entry. Campaign covers, banners and character portraits stay
in Images. Everyone in the campaign can see maps. Members with shared editing
access can change or delete them.

Tags are searchable labels. Use **Linked entries** to select any number of
sessions, people, characters, locations and factions. Links follow renamed
entries. Deleting a linked entry leaves the map intact, and deleting a map
leaves its linked entries intact. Maps use the same image and backup size
limits as other attachments.

Drag to pan and use the mouse wheel or a two-finger pinch to zoom. When the
map has keyboard focus, use the arrow keys to pan, + and − to zoom, and 0 to
fit the whole map. **Actual size** displays the original at 100% scale.

## Technology

- FastAPI, SQLModel, SQLite, and PostgreSQL
- Vue, Vue Router, TypeScript, and Vite
- PyInstaller for host-native Windows and Linux application builds

The backend API is available under `/api`. Campaign assets are available only
through authorized, campaign-scoped API routes; the storage directory is never
mounted as public static content.

## Development setup

Requirements:

- Python 3.10 or newer with `venv` support
- Node.js matching the `engines` field in `frontend/package.json`
- npm

From the repository root on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend
npm ci
cd ..
```

Start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend
```

Or use the typed configuration launcher:

```powershell
cd backend
..\.venv\Scripts\python.exe run.py --config ..\config\local.example.toml
cd ..
```

In a second terminal, start the frontend:

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173`. During development, the frontend sends API
requests to the backend at `http://localhost:8000`.

The shared [VS Code task template](vscode-tasks-template.md) provides equivalent
setup, development, verification, and packaging tasks.

## Verification

From the repository root, run the frontend checks. The browser suite starts
Vite on the loopback interface and intercepts API requests with test data.

```powershell
cd frontend
npm test
npm run type-check
npx playwright install --only-shell chromium
npm run test:browser
npm run build
cd ..
```

Run the backend tests with Python's built-in test runner.

```powershell
cd backend
..\.venv\Scripts\python.exe -m unittest discover -s tests
cd ..
```

## Building

See [BUILDING.md](BUILDING.md) for distributable builds, single-file builds,
source launches with a compiled frontend, and data-location details.

For an authenticated LAN server with PostgreSQL, protected local file storage,
and HTTPS, use the [hosted deployment stack](deploy/hosted/README.md). You do
not need to build a desktop executable for that deployment.

## Documentation

- [Roadmap](ROADMAP.md)
- [Hosted multi-user development plan](docs/hosted-multi-user-plan.md)
- [Application configuration](docs/configuration.md)
- [Offline maintenance and recovery](docs/maintenance.md)
- [Hosted operations and incident response](docs/hosted-operations.md)
- [Changelog](CHANGELOG.md)
- [Backend architecture](docs/backend-architecture.md)
- [Completed backend refactoring record](docs/archive/backend-refactoring-2026-07.md)
