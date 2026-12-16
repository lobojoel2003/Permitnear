"""``permitnear`` command-line interface."""

from __future__ import annotations

import argparse
import json
import logging
import os
import select
import sys
import time
from collections.abc import Sequence
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from permitnear import version_string
from permitnear.config import Settings
from permitnear.http import HttpClient
from permitnear.models import Document, PollutantAmount, RawNotice, Stage
from permitnear.scrapers import registry

log = logging.getLogger("permitnear")


def _connect(settings: Settings) -> Any:
    import psycopg

    return psycopg.connect(settings.require_database(), autocommit=False)


def _selected(names: Sequence[str]) -> list[Any]:
    found = registry()
    unknown = [n for n in names if n not in found]
    if unknown:
        raise SystemExit(f"unknown scraper(s): {', '.join(unknown)}. Try: permitnear scrapers")
    return [found[n] for n in names] if names else list(found.values())


# -- commands ------------------------------------------------------------------


def cmd_version(_: argparse.Namespace) -> int:
    print(version_string())
    return 0


def cmd_scrapers(_: argparse.Namespace) -> int:
    for sid, cls in registry().items():
        print(f"{sid:10} {cls.state}  {cls.agency}\n{'':13}{cls.list_url}")
    return 0


def cmd_scrape(args: argparse.Namespace) -> int:
    notices: list[dict[str, Any]] = []
    with HttpClient() as http:
        for cls in _selected(args.scrapers):
            for notice in cls(http).scrape():
                notices.append(notice.to_dict())
                if not args.json:
                    deadline = notice.comment_deadline or "no deadline"
                    print(f"[{notice.state}] {notice.facility_name} — {notice.title} ({deadline})")
    if args.json:
        json.dump(notices, sys.stdout, indent=2, default=str)
        print()
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    """Live canary: does every parser still understand its agency's site?"""
    reports = []
    with HttpClient() as http:
        for cls in _selected(args.scrapers):
            report = cls(http).check()
            reports.append(report)
            print(report.summary())
    if args.report:
        Path(args.report).write_text(
            json.dumps([asdict(r) for r in reports], indent=2), encoding="utf-8"
        )
    return 0 if all(r.ok for r in reports) else 1


def cmd_migrate(_: argparse.Namespace) -> int:
    from permitnear.db.migrate import migrate

    settings = Settings()
    with _connect(settings) as conn:
        applied = migrate(conn)
    print("applied: " + (", ".join(applied) if applied else "nothing (up to date)"))
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    from permitnear.geo.geocode import Geocoder
    from permitnear.ingest import run_scraper

    settings = Settings()
    failures = 0
    with _connect(settings) as conn, HttpClient() as http:
        geocoder = None if args.no_geocode else Geocoder(http, settings, conn)
        for cls in _selected(args.scrapers):
            try:
                result = run_scraper(conn, cls(http), geocoder)
            except Exception as exc:
                failures += 1
                log.error("%s failed: %s", cls.id, exc)
                continue
            print(
                f"{result.source}: {result.seen} air notices, {result.new} new, "
                f"{result.updated} updated, {result.located} newly located"
                + (f", {len(result.errors)} errors" if result.errors else "")
            )
    return 1 if failures else 0


def _raw_from_dict(data: dict[str, Any]) -> RawNotice:
    data = dict(data)
    for key in ("published_on", "comment_start", "comment_deadline", "hearing_on", "issued_on"):
        if data.get(key):
            data[key] = date.fromisoformat(str(data[key]))
    data["stage"] = Stage(data.get("stage", "draft"))
    data["pollutants"] = [PollutantAmount(**p) for p in data.get("pollutants", [])]
    data["documents"] = [Document(**d) for d in data.get("documents", [])]
    return RawNotice(**data)


def cmd_import(args: argparse.Namespace) -> int:
    """Ingest notices from JSON (``permitnear scrape --json`` or ``export`` output)."""
    from permitnear.ingest import ingest

    settings = Settings()
    items = json.loads(Path(args.file).read_text(encoding="utf-8"))
    notices = [_raw_from_dict(item) for item in items]
    with _connect(settings) as conn:
        by_source: dict[str, list[RawNotice]] = {}
        for notice in notices:
            by_source.setdefault(notice.source, []).append(notice)
        for source, group in by_source.items():
            result = ingest(conn, group, source=source, geocoder=None)
            conn.commit()
            print(f"{source}: {result.seen} notices, {result.new} new, {result.updated} updated")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    """Export stored notices, with facility coordinates, as importable JSON."""
    settings = Settings()
    with _connect(settings) as conn:
        rows = conn.execute(
            "SELECT n.raw, ST_Y(f.location::geometry), ST_X(f.location::geometry), "
            "f.location_precision, f.address, f.city, f.zip_code, f.county_fips "
            "FROM notices n JOIN facilities f ON f.id = n.facility_id ORDER BY n.state, n.id"
        ).fetchall()
    out = []
    for raw, lat, lon, precision, address, city, zip_code, county_fips in rows:
        if lat is not None and precision in {"exact", "address"}:
            raw["latitude"], raw["longitude"] = round(lat, 6), round(lon, 6)
        # Carry over what geocoding learned about the facility.
        for key, value in (("address", address), ("city", city), ("zip_code", zip_code),
                           ("county_fips", county_fips)):  # fmt: skip
            if value and not raw.get(key):
                raw[key] = value
        out.append(raw)
    text = json.dumps(out, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


def cmd_alerts(_: argparse.Namespace) -> int:
    from permitnear.alerts.matcher import queue_alerts

    settings = Settings()
    with _connect(settings) as conn:
        result = queue_alerts(conn, settings, date.today())
        conn.commit()
    print(
        f"queued alerts: {result.new} new, {result.hearing} hearing, "
        f"{result.reminder} reminder, {result.decision} decision"
    )
    return 0


def cmd_send(args: argparse.Namespace) -> int:
    from permitnear.alerts.send import deliver_pending, senders_from

    settings = Settings()
    senders = senders_from(settings)
    with _connect(settings) as conn:
        sent, failed = deliver_pending(conn, senders, limit=args.limit)
    print(f"sent {sent}, failed {failed}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    status = cmd_ingest(args)
    cmd_alerts(args)
    cmd_send(argparse.Namespace(limit=500))
    return status


def _parse_interval(text: str) -> int:
    units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    if text and text[-1] in units:
        return int(float(text[:-1]) * units[text[-1]])
    return int(text)


def cmd_worker(args: argparse.Namespace) -> int:
    """Long-running worker: sends the outbox as soon as rows appear (LISTEN/NOTIFY)
    and runs ingest + alerts on a schedule."""
    import psycopg

    from permitnear.alerts.send import deliver_pending, senders_from
    from permitnear.db.migrate import migrate

    settings = Settings()
    senders = senders_from(settings)
    interval = _parse_interval(args.ingest_every) if args.ingest_every else 0
    next_ingest = time.monotonic() + (0 if args.ingest_now else interval)

    with _connect(settings) as conn:
        migrate(conn)
    listener = psycopg.connect(settings.require_database(), autocommit=True)
    listener.execute("LISTEN outbox")
    log.info("worker %s started (ingest every %s)", version_string(), args.ingest_every or "never")
    try:
        while True:
            with _connect(settings) as conn:
                deliver_pending(conn, senders, limit=200)
            if interval and time.monotonic() >= next_ingest:
                try:
                    cmd_ingest(argparse.Namespace(scrapers=[], no_geocode=False))
                    cmd_alerts(args)
                except Exception:
                    log.exception("scheduled ingest failed")
                next_ingest = time.monotonic() + interval
            # Wake on NOTIFY or after 30 seconds, whichever comes first.
            if select.select([listener.fileno()], [], [], 30)[0]:
                for _ in listener.notifies(timeout=0):
                    pass
    except KeyboardInterrupt:
        return 0
    finally:
        listener.close()


def cmd_load_schools(args: argparse.Namespace) -> int:
    from permitnear.loaders import NCES_SCHOOLS_URL, load_schools

    settings = Settings()
    states = {s.upper() for s in args.state} if args.state else None
    with _connect(settings) as conn:
        count = load_schools(conn, args.source or NCES_SCHOOLS_URL, states)
        conn.commit()
    print(f"loaded {count} schools")
    return 0


def cmd_load_population(args: argparse.Namespace) -> int:
    from permitnear.loaders import load_population, population_url

    settings = Settings()
    sources = [args.source] if args.source else [population_url(s) for s in args.state]
    if not sources:
        raise SystemExit("give --state XX (one or more) or --source PATH")
    total = 0
    with _connect(settings) as conn:
        for source in sources:
            total += load_population(conn, source)
        conn.commit()
    print(f"loaded {total} block groups")
    return 0


def cmd_locate(args: argparse.Namespace) -> int:
    """Set a facility's location by hand, from a notice slug."""
    settings = Settings()
    with _connect(settings) as conn:
        row = conn.execute(
            "UPDATE facilities SET location = ST_SetSRID(ST_MakePoint(%s, %s), 4326),"
            " location_precision = 'exact', location_source = 'manual', updated_at = now()"
            " WHERE id = (SELECT facility_id FROM notices WHERE slug = %s) RETURNING name",
            (args.longitude, args.latitude, args.slug),
        ).fetchone()
        conn.commit()
    if not row:
        raise SystemExit(f"no notice with slug {args.slug!r}")
    print(f"located {row[0]} at {args.latitude}, {args.longitude}")
    return 0


# -- parser --------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="permitnear", description="Alerts for air permits proposed near you."
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    parser.add_argument("--version", action="version", version=f"permitnear {version_string()}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, func: Any, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text, description=help_text)
        p.set_defaults(func=func)
        return p

    add("version", cmd_version, "print the version and build number")
    add("scrapers", cmd_scrapers, "list installed state scrapers")
    p = add("scrape", cmd_scrape, "scrape agencies and print notices (no database)")
    p.add_argument("scrapers", nargs="*", help="scraper ids (default: all)")
    p.add_argument("--json", action="store_true", help="print JSON instead of a summary")
    p = add("check", cmd_check, "check live agency pages still parse (exit 1 if broken)")
    p.add_argument("scrapers", nargs="*")
    p.add_argument("--report", help="write a JSON report to this file")
    add("migrate", cmd_migrate, "create or upgrade the database schema")
    for name, func, text in (
        ("ingest", cmd_ingest, "scrape agencies and store notices"),
        ("run", cmd_run, "ingest, queue alerts and send them"),
    ):
        p = add(name, func, text)
        p.add_argument("scrapers", nargs="*")
        p.add_argument("--no-geocode", action="store_true", help="skip online geocoders")
    p = add("import", cmd_import, "store notices from a JSON file")
    p.add_argument("file")
    p = add("export", cmd_export, "export stored notices as JSON")
    p.add_argument("-o", "--output")
    add("alerts", cmd_alerts, "queue alerts for new notices, hearings, reminders, decisions")
    p = add("send", cmd_send, "deliver queued email and SMS")
    p.add_argument("--limit", type=int, default=200)
    p = add("worker", cmd_worker, "long-running sender and scheduler")
    p.add_argument(
        "--ingest-every",
        default=os.environ.get("INGEST_EVERY", "6h"),
        help="e.g. 6h; empty to disable (default from INGEST_EVERY or 6h)",
    )
    p.add_argument("--ingest-now", action="store_true", help="ingest once at start-up")
    p = add("load-schools", cmd_load_schools, "load school locations (NCES by default)")
    p.add_argument("--source", help="path or URL (NCES EDGE .zip/.txt, or CSV)")
    p.add_argument("--state", action="append", help="only these states (repeatable)")
    p = add("load-population", cmd_load_population, "load Census block-group population")
    p.add_argument("--state", action="append", default=[], help="state code (repeatable)")
    p.add_argument("--source", help="path or URL of a CenPop2020_Mean_BG file")
    p = add("locate", cmd_locate, "set a facility location by hand")
    p.add_argument("slug")
    p.add_argument("latitude", type=float)
    p.add_argument("longitude", type=float)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    return int(args.func(args) or 0)
