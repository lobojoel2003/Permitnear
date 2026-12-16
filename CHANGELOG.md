# Changelog

All notable changes to Permitnear are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). Every release is a
`vMAJOR.MINOR.PATCH` tag; the CI build number is attached to each artifact as
`+build.N` (Docker: `-build.N`).

## [Unreleased]

## [0.1.0] - 2026-12-16

The first public release.

### Added

- **State scrapers** (Apache-2.0), one plugin per agency, registered through the
  `permitnear.scrapers` entry point:
  - Louisiana DEQ: the paginated public-notice table, air permits only, with
    attachments, comment links and issue dates.
  - Indiana IDEM: the statewide notice tables plus each notice PDF (facility
    address, what was applied for, where to send comments, library copies,
    public hearings).
  - Colorado CDPHE: current public-notice periods with addresses, legal land
    descriptions and the agency's disproportionately-impacted-community flag.
- **Redesign alarms**: `permitnear check` verifies each live agency page against
  its parser; a scheduled workflow opens a GitHub issue when one breaks and
  closes it when it recovers.
- **Plain language in English and Spanish**: permit types, requested actions and
  20 pollutants (NOX, SO2, VOC, PM2.5, HAPs, ethylene oxide…) explained from
  reviewed templates, with a test that keeps the English text near an
  8th-grade reading level.
- **Geocoding** through EPA's Facility Registry Service (by agency facility id),
  the U.S. Census geocoder and OpenStreetMap Nominatim, with a county-centroid
  fallback that is clearly labelled, a cache and a circuit breaker.
- **PostGIS storage** with notice history (published, hearing, deadline changes,
  final decision) and NCES school and Census population loaders.
- **Alerts** by email (SMTP) and text message (Twilio): new notices near a
  watched area, public hearings, deadline reminders and final decisions;
  idempotent, delivered from an outbox with retries, one-click unsubscribe and
  STOP/HELP handling.
- **Website** (AGPL-3.0, SvelteKit): address search or draw-your-neighborhood
  sign-up with double opt-in, a plain page for every notice with a map of
  schools and residents within a mile, a comment and hearing-request letter
  helper, alert management and data deletion, and a public GeoJSON API.
- Docker images for the pipeline and the website, a Docker Compose stack, and
  CI/CD with unit, integration and browser tests, CodeQL, Dependabot and
  versioned releases.

### Known limitations

- Colorado's site answered automated requests with HTTP 403 when this release
  was tested; the plugin is tested against a saved copy of the page and the
  canary reports the block.
- Louisiana notices list no address. Facilities missing from EPA's registry
  (often brand-new ones) are not placed on the map until a volunteer runs
  `permitnear locate`.

[Unreleased]: https://github.com/lobojoel2003/Permitnear/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/lobojoel2003/Permitnear/releases/tag/v0.1.0
