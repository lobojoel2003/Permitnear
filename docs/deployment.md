# Deployment

Permitnear needs PostgreSQL 16+ with PostGIS 3, the web container and the
pipeline worker. Any host that runs containers works.

## Images

```
ghcr.io/lobojoel2003/permitnear-web:<version>        # listens on :3000
ghcr.io/lobojoel2003/permitnear-pipeline:<version>   # entrypoint: permitnear
```

Tags: `X.Y.Z`, `X.Y`, `latest`, `X.Y.Z-build.N` for releases; `edge` and
`sha-<commit>` for the latest `main`.

## Steps

1. Create a database with PostGIS available (`CREATE EXTENSION postgis` is run
   by the first migration; the role needs permission for it).
2. Run `permitnear migrate` once per release (the worker also does this at start).
3. Start the web container with `DATABASE_URL`, `PUBLIC_SITE_URL` and `ORIGIN`
   (your public URL). Put it behind HTTPS.
4. Start one worker with `permitnear worker` (or run `permitnear run` from cron
   and `permitnear send` every minute).
5. Load reference data for your states: `permitnear load-schools --state XX`
   and `permitnear load-population --state XX`.
6. Configure email (`EMAIL_BACKEND=smtp`, `SMTP_*`, `EMAIL_FROM` on a domain
   with SPF/DKIM) and, for texts, Twilio (`SMS_BACKEND=twilio`, `TWILIO_*`).
   Register the sending number for A2P 10DLC in the U.S. and set the inbound
   webhook to `https://<site>/api/sms`.

## Base map

The default raster tiles come from openstreetmap.org, which is fine for light
use under the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/).
For heavier traffic, set `PUBLIC_MAP_TILES` to your own or a commercial tile
service, or `PUBLIC_MAP_STYLE_URL` to a MapLibre style.

## Health

`GET /api/health` returns the version, build number, database status and the
last successful run of each scraper; it answers 503 when the database is down.
The web image has a Docker `HEALTHCHECK` that uses it.
