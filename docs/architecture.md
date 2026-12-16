# Architecture

Permitnear has two programs that share one PostGIS database.

```
pipeline/   Python 3.12+, Apache-2.0   scrapers, plain language, geocoding, ingest, alerts
web/        SvelteKit (Node 22), AGPL   map, notice pages, letter helper, sign-up, public API
```

## Data flow

1. **Scrape** (`permitnear.scrapers`). Each plugin subclasses `Scraper` and
   yields `RawNotice` objects: what the agency page says, nothing more.
   Network access stays in `scrape()`; parsing is in pure functions such as
   `parse_listing(html)` and `parse_notice_text(text)` so it can be tested
   against saved pages.
2. **Classify and explain** (`permitnear.text`). `classify()` reads the agency
   subject (then the description) for the permit kind and the requested action.
   `find_pollutants()` finds pollutants and nearby amounts ("45 tpy of SO2").
   `explain()` fills fixed English and Spanish templates; the result is stored
   as `notices.plain` and used by both the website and the alerts.
3. **Locate** (`permitnear.geo`). The cascade, stopping at the first answer:
   agency coordinates → EPA FRS by agency facility id (e.g. `LA-TEMPO` + AI
   number) → Census geocoder for street addresses → Nominatim → EPA FRS by
   name when exactly one facility matches → county internal point. Each answer
   is cached in `geocode_cache`; failures are not cached, and a provider that
   fails three times in a row is skipped for the rest of the run.
4. **Store** (`permitnear.ingest`). Facilities are keyed by state and agency
   facility id (or a normalized name). Notices are keyed by
   `(source, source_id)` and carry a `content_hash`, so unchanged notices only
   bump `last_seen_at`. Changes to deadlines, hearings and stage are written to
   `notice_events`, the timeline on each page.
5. **Match and alert** (`permitnear.alerts`). Open notices are matched to
   confirmed watch areas: `ST_Intersects(area, facility)` for exact or address
   locations, or the county list for county-only locations. The `alerts` table
   has a unique `(subscriber, notice, kind)` key, so re-running never sends
   twice. Several new notices for one person become one digest message.
   Reminders go out `REMINDER_DAYS` before the deadline (not within 36 hours of
   the first alert); hearing and decision alerts follow when those happen.
6. **Deliver** (`permitnear.alerts.send`). The website and the pipeline only
   insert into `outbox`. The worker `LISTEN`s for new rows, locks pending rows
   with `FOR UPDATE SKIP LOCKED`, sends through SMTP or Twilio, and retries
   failures with exponential backoff (six attempts).

## Database

`pipeline/src/permitnear/db/migrations/` holds plain SQL migrations applied in
order by `permitnear migrate` (under an advisory lock, so several processes can
start at once). Geography columns use WGS 84 and meters.

| Table | Purpose |
| --- | --- |
| `counties` | Census gazetteer: FIPS, names, internal points (loaded on migrate) |
| `facilities` | One row per facility, with location, precision and source |
| `notices` | One row per agency notice, with the plain-language explainer |
| `notice_events` | Timeline: published, hearing, deadline changed, final |
| `sites` | Schools (NCES) and other sensitive places |
| `population_points` | Census block-group centers of population |
| `subscribers`, `watch_areas` | Contacts and the areas they watch (each confirmed separately) |
| `alerts` | What was sent to whom, once per kind |
| `outbox` | Messages waiting to be delivered |
| `scraper_runs` | Health of each source, shown on the About page and `/api/health` |
| `geocode_cache`, `rate_limits` | Caches and abuse limits |

## Website

SvelteKit with server-side rendering and the Node adapter. Spanish pages live
under `/es` (an optional `[[lang=lang]]` route parameter). Server modules in
`web/src/lib/server/` query PostGIS with `postgres.js`. The map is MapLibre GL
with raster tiles; the area picker draws circles client-side and validates
every area again on the server (U.S. bounds, allowed radii, valid polygons up
to 500 km²).

Sign-up is double opt-in: an email link or a six-digit SMS code (hashed,
30-minute expiry, five tries) confirms the subscriber and each new area. A
Content Security Policy, per-IP rate limits stored in Postgres, Twilio
signature checks on `/api/sms` and `noindex`/`no-store` on private pages are
on by default.
