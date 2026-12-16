<p align="center">
  <img src="docs/images/banner.png" alt="Permitnear: alerts for air permits proposed near you. Alertas de permisos de aire propuestos cerca de usted." width="100%">
</p>

<p align="center">
  <a href="https://github.com/lobojoel2003/Permitnear/actions/workflows/ci.yml"><img src="https://github.com/lobojoel2003/Permitnear/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/lobojoel2003/Permitnear/actions/workflows/canary.yml"><img src="https://github.com/lobojoel2003/Permitnear/actions/workflows/canary.yml/badge.svg" alt="Scraper canary"></a>
  <a href="https://github.com/lobojoel2003/Permitnear/actions/workflows/codeql.yml"><img src="https://github.com/lobojoel2003/Permitnear/actions/workflows/codeql.yml/badge.svg" alt="CodeQL"></a>
  <a href="https://github.com/lobojoel2003/Permitnear/releases/latest"><img src="https://img.shields.io/github/v/release/lobojoel2003/Permitnear?sort=semver" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/site-AGPL--3.0-0f4c45" alt="Website license: AGPL-3.0"></a>
  <a href="pipeline/LICENSE"><img src="https://img.shields.io/badge/scrapers-Apache--2.0-0f4c45" alt="Scraper license: Apache-2.0"></a>
</p>

**Permitnear** watches state environmental agencies for draft air permits and
tells the people who live nearby, in plain English and Spanish, before the
public comment period closes. Enter an address or draw your neighborhood, and
get an email or a text when a factory, refinery or plant near you asks for a
permit to pollute the air. Each notice becomes one readable page: what the
facility wants, which pollutants in words people know, the comment deadline as
a real date, and the schools and homes within a mile on a map. A letter helper
drafts a comment or a request for a public hearing.

<p align="center">
  <img src="docs/images/home.jpg" alt="Permitnear home page: an address in East Chicago, Indiana with a 2-mile circle on the map, two open air permits nearby, and a form to get alerts by email or text." width="900">
</p>

## Contents

- [Why](#why)
- [What it does](#what-it-does)
- [Coverage](#coverage)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Development](#development)
- [Configuration](#configuration)
- [Command line](#command-line)
- [Adding a state](#adding-a-state)
- [Versioning, builds and releases](#versioning-builds-and-releases)
- [Data sources](#data-sources)
- [Privacy](#privacy)
- [Contributing](#contributing)
- [License](#license)

## Why

Factories, plants and other large polluters need air permits, and state
agencies post each draft permit for public comment, usually for 30 days. The
notices sit on scattered agency pages, use abbreviations like NOX and VOC, and
rarely reach the people who live next door before the deadline passes.
Neighbors and environmental justice groups often find out after the permit is
final.

- An October 2026 [Union of Concerned Scientists review](https://www.ucs.org/about/news/air-permitting-agencies-falling-short-public-participation)
  scored 87 Title V permit notices from 35 states: 11 scored D or E for
  readability and only one scored A. Only six agencies readily translated
  notices, and only 41 of the 87 notices listed a contact email and phone number
  ([full report](https://www.ucs.org/sites/default/files/2026-10/Community-Access-to-Clean-Air-Decisionmaking.pdf)).
- In Houston, a permit-alert site turned "a week of research into 15 minutes"
  and let one group notify 10,000 residents about two permits
  ([Inside Climate News](https://insideclimatenews.org/news/15092022/houston-air-pollution/)).
  That site, AirMail from Air Alliance Houston, covers four Texas counties.
  Nothing open covers other states. Permitnear is built so any group can run it
  and any contributor can add a state.

## What it does

| | |
| --- | --- |
| **Watch an address or a drawn area.** Pick 0.5 to 5 miles around a home, school or workplace, or click out the corners of your neighborhood. Open permits inside the area appear right away. | <img src="docs/images/draw-neighborhood.jpg" alt="A neighborhood drawn as a polygon around Sulphur and Westlake, Louisiana, with three facilities inside it and a Firestone Polymers permit listed as open for comments." width="440"> |
| **One plain page per notice.** The deadline as a real date with a countdown, what the company asked for, the permit type explained, each pollutant in everyday words, how to comment, where to read the files, and a timeline that later shows the final decision. | <img src="docs/images/permit-page.jpg" alt="Permit page for United States Gypsum Company in East Chicago: comments due Thursday, January 14, 2027, 29 days left, buttons to write a comment or ask for a public hearing, the Title V permit explained, and nitrogen oxides explained." width="440"> |
| **Who is nearby.** A map with a one-mile ring, public schools inside it (NCES) and an estimate of how many people live there (2020 Census). When an agency gives only a county, the page says so instead of guessing. | <img src="docs/images/nearby.jpg" alt="Who is nearby: a map with the facility, a dashed one-mile circle, and the note that about 450 people live within a mile according to the 2020 Census." width="440"> |
| **English and Spanish, everywhere.** Pages, alerts and letters are written from reviewed templates in both languages, not machine translation. A test keeps the English text near an 8th-grade reading level. | <img src="docs/images/mobile-spanish.jpg" alt="The same permit page in Spanish on a phone: comentarios hasta el jueves 14 de enero de 2027, quedan 29 días, and óxidos de nitrógeno explained." width="440"> |
| **Write to the agency.** A letter helper drafts a comment or a public-hearing request from the concerns you pick (health, nearby schools, cumulative pollution, missing amounts, monitoring, language access, more time). It runs in your browser; nothing you type is stored. | <img src="docs/images/letter.jpg" alt="Letter helper: checkboxes for concerns and a live preview of a comment letter to the Indiana Department of Environmental Management signed by Maria Lopez." width="440"> |
| **Alerts that respect people.** Double opt-in by email link or SMS code. New notices, public hearings, a reminder five days before the deadline, and the final decision. One-click unsubscribe, STOP/HELP for texts, and a button that deletes your data. | <img src="docs/images/alert-email.png" alt="Alert email: two air permits proposed near Home, with distances, pollutants named in the notice, comment deadlines, and buttons to read the plain-language summary." width="320"> |

There is also a public, read-only API: `GET /api/notices` returns open notices
as GeoJSON (`?state=IN`, `?all=1` for closed ones too).

## Coverage

| State | Agency | Status | What the plugin reads |
| --- | --- | --- | --- |
| Louisiana | Department of Environmental Quality (LDEQ) | ✅ Live | The paginated public-notice table: permit number, subject, publication date, comment deadline, hearing and issue dates, attachments, the agency's comment form. Facilities are located through EPA's Facility Registry by their LDEQ "AI" number. |
| Indiana | Department of Environmental Management (IDEM) | ✅ Live | The statewide notice tables and each notice PDF: facility address, what was applied for, where to send comments, the library holding paper copies, public hearings. |
| Colorado | Department of Public Health and Environment (CDPHE) | ⚠️ Parser ready | Current public-notice periods with addresses, legal land descriptions and the agency's "disproportionately impacted community" flag. When this release was tested, the agency site answered automated requests with HTTP 403; the parser is tested against a saved copy and the [canary](.github/workflows/canary.yml) reports the block. |
| Your state | | [Help wanted](https://github.com/lobojoel2003/Permitnear/issues/new?template=new-state.yml) | See [Adding a state](#adding-a-state). |

When an agency redesigns its site, the parser fails loudly instead of quietly
returning nothing. A scheduled workflow runs `permitnear check` against every
live site each day, opens a `scraper-broken` issue for the state that broke,
and closes it once the scraper works again.

## Quick start

You need Docker with Compose.

```bash
git clone https://github.com/lobojoel2003/Permitnear.git
```

```bash
cd Permitnear && cp .env.example .env
```

```bash
docker compose up --build
```

Open <http://localhost:3000>. The worker migrates the database, scrapes every
state right away and then every six hours, and prints alerts to its log until
you configure SMTP and Twilio in `.env`.

To run a released version instead of building, use the published images:

```bash
PERMITNEAR_TAG=0.1.0 docker compose up
```

To show schools and population near facilities, load the public datasets
once (about 30 MB from NCES and a few MB per state from the Census Bureau):

```bash
docker compose run --rm worker load-schools --state LA --state IN --state CO
```

```bash
docker compose run --rm worker load-population --state LA --state IN --state CO
```

## How it works

```mermaid
flowchart LR
  subgraph Agencies[State agency websites]
    LA[LDEQ notice table]
    IN[IDEM tables + PDFs]
    CO[CDPHE notice list]
  end
  subgraph Pipeline[pipeline/ · Python · Apache-2.0]
    S[State plugins] --> P[Classify + plain-language EN/ES]
    P --> G[Geocode: EPA FRS, Census, Nominatim, county]
    G --> DB[(PostgreSQL + PostGIS)]
    DB --> M[Match watch areas]
    M --> O[(Outbox)]
    O --> W[Worker: SMTP / Twilio]
  end
  subgraph Web[web/ · SvelteKit · AGPL-3.0]
    UI[Map, notice pages, letter helper] --> API[Sign-up, confirm, manage, GeoJSON API]
  end
  Agencies --> S
  DB <--> API
  API --> O
  W --> People((Neighbors))
  People --> UI
```

1. **Scrape.** Each state is a plugin (`pipeline/src/permitnear/scrapers/`)
   that turns the agency's pages into `RawNotice` records. Parsing lives in pure
   functions tested against saved copies of the real pages.
2. **Explain.** The subject line and the notice text are classified (Title V,
   PSD, construction, minor source; new, renewal, modification), and pollutants
   are found in the text with amounts when stated. Templates write a short
   explainer in English and Spanish.
3. **Locate.** Facilities are placed with the agency's own coordinates, EPA's
   Facility Registry (by agency facility id), the Census geocoder for street
   addresses, OpenStreetMap Nominatim as a fallback, and finally the county
   center, which is labelled as approximate everywhere.
4. **Store.** Notices, facilities and a timeline of changes (published, hearing
   set, deadline moved, final decision) live in PostGIS.
5. **Alert.** Each run matches open notices against confirmed watch areas
   (radius, drawn polygon or, for county-only locations, the county). Every
   alert is recorded once per subscriber, notice and kind, and messages go
   through an outbox with retries.

More detail in [docs/architecture.md](docs/architecture.md).

## Development

Requirements: Python 3.12+, Node.js 22+, PostgreSQL 16 with PostGIS 3 (or the
`db` service from `docker compose up db`).

**Pipeline**

```bash
cd pipeline && python -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

```bash
.venv/bin/pytest
```

The integration tests run against a real PostGIS database when
`PERMITNEAR_TEST_DATABASE_URL` points to one (its schema is reset):

```bash
PERMITNEAR_TEST_DATABASE_URL=postgresql://permitnear:permitnear@localhost:5432/permitnear_test .venv/bin/pytest
```

Lint and type-check: `ruff check src tests`, `ruff format --check src tests`, `mypy`.

**Website**

```bash
cd web && npm ci
```

```bash
DATABASE_URL=postgresql://permitnear:permitnear@localhost:5432/permitnear npm run dev
```

`npm test` runs the unit tests, `npm run lint` and `npm run check` lint and
type-check. The browser tests seed a database from a snapshot of real notices
(dates shifted so the comment periods are still open) and drive the site with
Playwright:

```bash
DATABASE_URL=postgresql://permitnear:permitnear@localhost:5432/permitnear_e2e python3 tests/e2e/seed.py
```

```bash
DATABASE_URL=postgresql://permitnear:permitnear@localhost:5432/permitnear_e2e npm run test:e2e
```

## Configuration

All settings are environment variables; [`.env.example`](.env.example) lists
them with defaults.

| Variable | Used by | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | both | PostgreSQL/PostGIS connection string |
| `PUBLIC_SITE_URL` | both | Public address of the site, used in email and SMS links |
| `INGEST_EVERY` | worker | How often to scrape (`6h` by default; empty disables) |
| `REMINDER_DAYS` | worker | Days before a deadline to send a reminder (default 5) |
| `EMAIL_BACKEND`, `EMAIL_FROM`, `SMTP_*` | worker | `console` (log only) or `smtp` |
| `SMS_BACKEND`, `TWILIO_*` | worker, site | `console` or `twilio`; the site verifies Twilio's signature on `/api/sms` |
| `PUBLIC_MAP_TILES`, `PUBLIC_MAP_ATTRIBUTION`, `PUBLIC_MAP_STYLE_URL` | site | Base map. The default OpenStreetMap tiles suit small deployments; follow the [OSM tile usage policy](https://operations.osmfoundation.org/policies/tiles/) or point this at your own tiles. |
| `PERMITNEAR_BUILD` | both | Build number shown in the footer, `/api/health` and `permitnear version` (set by CI) |

Point Twilio's inbound-message webhook at `https://your-site/api/sms` so STOP,
START and HELP replies are recorded.

## Command line

The `permitnear` command (installed with the pipeline package, and the
entrypoint of the pipeline image):

| Command | What it does |
| --- | --- |
| `permitnear scrapers` | List installed state plugins |
| `permitnear scrape [ids] [--json]` | Scrape and print notices without a database |
| `permitnear check [ids] [--report file]` | Check live agency pages still parse; exit 1 if any broke |
| `permitnear migrate` | Create or upgrade the database schema |
| `permitnear ingest [ids]` | Scrape, explain, geocode and store notices |
| `permitnear alerts` | Queue alerts for new notices, hearings, reminders and decisions |
| `permitnear send` | Deliver queued email and SMS |
| `permitnear run` | `ingest`, `alerts` and `send` in one go (for cron) |
| `permitnear worker` | Long-running: sends the outbox as messages arrive and ingests on a schedule |
| `permitnear load-schools`, `load-population` | Load NCES school locations and Census population centers |
| `permitnear export -o file`, `import file` | Move notices between databases as JSON |
| `permitnear locate SLUG LAT LON` | Place a facility by hand when no geocoder can |
| `permitnear version` | Print `0.1.0+build.N` |

## Adding a state

A plugin is one Python class with a `scrape()` method, plus saved copies of the
agency's pages as test fixtures. Third-party packages can register plugins
through the `permitnear.scrapers` entry point without changing this repository.
The step-by-step guide, with the parser contract and the redesign checks, is
in [docs/adding-a-state.md](docs/adding-a-state.md).

## Versioning, builds and releases

- The version lives in [`VERSION`](VERSION) and follows
  [Semantic Versioning](https://semver.org). `python3 scripts/version.py check`
  (run in CI) fails if the Python package, `web/package.json` or the changelog
  disagree; `python3 scripts/version.py bump 0.2.0` updates them all.
- Every CI run has a **build number** (`github.run_number`). It is baked into
  the Docker images and shown as `0.1.0+build.42` by `permitnear version`, in
  the site footer and at `/api/health`.
- Every push to `main` that passes CI publishes `edge` images to the GitHub
  Container Registry (`ghcr.io/lobojoel2003/permitnear-web`,
  `ghcr.io/lobojoel2003/permitnear-pipeline`).
- Pushing a `vX.Y.Z` tag runs the full test suite again, publishes images
  tagged `X.Y.Z`, `X.Y`, `latest` and `X.Y.Z-build.N` for amd64 and arm64 with
  SBOM and provenance, and creates a GitHub Release with the changelog notes,
  the Python wheel and sdist, the built website, the source archive and
  SHA-256 checksums.

See [CHANGELOG.md](CHANGELOG.md) and [docs/releasing.md](docs/releasing.md).

## Data sources

| Data | Source | Terms |
| --- | --- | --- |
| Air permit notices | Louisiana DEQ, Indiana IDEM, Colorado CDPHE public notice pages | Public records |
| Facility locations | [EPA Facility Registry Service](https://www.epa.gov/frs), [U.S. Census Geocoder](https://geocoding.geo.census.gov/), [OpenStreetMap Nominatim](https://nominatim.org/) | Public domain; Nominatim results © OpenStreetMap contributors (ODbL) |
| County centers | [Census Gazetteer](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html) (bundled) | Public domain |
| Schools | [NCES EDGE public school locations](https://nces.ed.gov/programs/edge/Geographic/SchoolLocations) | Public domain |
| Population | [2020 Census centers of population by block group](https://www.census.gov/geographies/reference-files/time-series/geo/centers-population.html) | Public domain |
| Base map | © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors | ODbL |

Permitnear is not a government website. The agency's notice is the official
record; every page links to it.

## Privacy

Permitnear stores only what alerts need: an email address or phone number, a
language and the areas you watch. Nothing is sold or used for ads. Each alert
links to a page where you can change languages, remove areas, stop alerts or
delete everything. The letter helper runs entirely in your browser.

## Contributing

Bug reports, new states, translations and plain-language improvements are all
welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md). Please report security
problems privately as described in [SECURITY.md](SECURITY.md).

## License

- The website (`web/`) and the repository as a whole: [GNU AGPL-3.0](LICENSE).
  If you run a modified version for others, share your changes; the footer's
  "Source code" link (`PUBLIC_REPO_URL`) is there for that.
- The scrapers and pipeline (`pipeline/`): [Apache-2.0](pipeline/LICENSE), so
  other projects can reuse the state plugins freely.
