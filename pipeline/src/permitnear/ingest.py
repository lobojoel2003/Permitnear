"""Store scraped notices: classify, explain, geocode, upsert, record history."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from permitnear.geo.geocode import Geocoder, GeoResult
from permitnear.models import RawNotice, Stage
from permitnear.scrapers.base import Scraper
from permitnear.text.classify import classify
from permitnear.text.plain import explain, to_jsonable

log = logging.getLogger(__name__)

PRECISION_RANK = {"none": 0, "county": 1, "address": 2, "exact": 3}


@dataclass(slots=True)
class IngestResult:
    source: str
    seen: int = 0
    new: int = 0
    updated: int = 0
    located: int = 0
    errors: list[str] = field(default_factory=list)


def slugify(value: str, limit: int = 48) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return value[:limit].rstrip("-") or "facility"


def notice_slug(raw: RawNotice) -> str:
    digest = hashlib.sha1(f"{raw.source}:{raw.source_id}".encode()).hexdigest()[:6]
    return f"{raw.state.lower()}-{slugify(raw.facility_name)}-{digest}"


def facility_key(raw: RawNotice) -> str:
    if raw.facility_id:
        return f"id:{raw.facility_id}"
    name = re.sub(r"\b(llc|inc|corp|corporation|company|co|lp|l\.l\.c)\b\.?", "", raw.facility_name,
                  flags=re.I)  # fmt: skip
    return f"name:{slugify(name, 120)}"


def ingest(
    conn: psycopg.Connection,
    notices: Iterable[RawNotice],
    *,
    source: str,
    geocoder: Geocoder | None,
    frs_program: str | None = None,
) -> IngestResult:
    """Upsert every notice from one source inside its own transaction."""
    result = IngestResult(source=source)
    for raw in notices:
        result.seen += 1
        try:
            with conn.transaction():
                facility_id, located = upsert_facility(conn, raw, geocoder, frs_program)
                created, changed = upsert_notice(conn, raw, facility_id)
        except Exception as exc:  # one bad row must not stop the run
            log.exception("failed to ingest %s %s", source, raw.source_id)
            result.errors.append(f"{raw.source_id}: {exc}")
            continue
        result.new += created
        result.updated += changed
        result.located += located
    return result


def run_scraper(
    conn: psycopg.Connection, scraper: Scraper, geocoder: Geocoder | None
) -> IngestResult:
    """Scrape one source and ingest it, recording the run in ``scraper_runs``."""
    run = conn.execute(
        "INSERT INTO scraper_runs (source) VALUES (%s) RETURNING id", (scraper.id,)
    ).fetchone()
    assert run is not None
    conn.commit()
    try:
        notices = list(scraper.scrape())
        result = ingest(
            conn, notices, source=scraper.id, geocoder=geocoder, frs_program=scraper.frs_program
        )
    except Exception as exc:
        conn.rollback()
        conn.execute(
            "UPDATE scraper_runs SET finished_at = now(), ok = false, error = %s WHERE id = %s",
            (f"{type(exc).__name__}: {exc}", run[0]),
        )
        conn.commit()
        raise
    conn.execute(
        "UPDATE scraper_runs SET finished_at = now(), ok = %s, notices = %s, new_notices = %s, "
        "error = %s WHERE id = %s",
        (
            not result.errors,
            result.seen,
            result.new,
            "\n".join(result.errors) or None,
            run[0],
        ),
    )
    conn.commit()
    return result


# -- facilities --------------------------------------------------------------


def upsert_facility(
    conn: psycopg.Connection,
    raw: RawNotice,
    geocoder: Geocoder | None,
    frs_program: str | None,
) -> tuple[int, bool]:
    key = facility_key(raw)
    county_fips = raw.county_fips or lookup_county(conn, raw.state, raw.county)
    row = conn.execute(
        "INSERT INTO facilities (state, facility_key, name, address, city, county, county_fips, "
        " zip_code, location_note) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (state, facility_key) DO UPDATE SET "
        " name = EXCLUDED.name,"
        " address = COALESCE(EXCLUDED.address, facilities.address),"
        " city = COALESCE(EXCLUDED.city, facilities.city),"
        " county = COALESCE(EXCLUDED.county, facilities.county),"
        " county_fips = COALESCE(EXCLUDED.county_fips, facilities.county_fips),"
        " zip_code = COALESCE(EXCLUDED.zip_code, facilities.zip_code),"
        " location_note = COALESCE(EXCLUDED.location_note, facilities.location_note),"
        " updated_at = now() "
        "RETURNING id, location_precision, address",
        (
            raw.state,
            key,
            raw.facility_name,
            raw.address,
            raw.city,
            raw.county,
            county_fips,
            raw.zip_code,
            raw.location_note,
        ),
    ).fetchone()
    assert row is not None
    facility_id, precision, _ = row
    if PRECISION_RANK[precision] >= PRECISION_RANK["address"]:
        return facility_id, False

    found = locate(conn, raw, geocoder, frs_program, county_fips)
    if found is None or PRECISION_RANK[found.precision] <= PRECISION_RANK[precision]:
        return facility_id, False
    conn.execute(
        "UPDATE facilities SET location = ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography,"
        " location_precision = %s, location_source = %s,"
        " county_fips = COALESCE(county_fips, %s), frs_registry_id = COALESCE(%s, frs_registry_id),"
        " address = COALESCE(address, %s), city = COALESCE(city, %s),"
        " zip_code = COALESCE(zip_code, %s), updated_at = now() WHERE id = %s",
        (
            found.longitude,
            found.latitude,
            found.precision,
            found.source,
            found.county_fips
            if found.county_fips and _county_exists(conn, found.county_fips)
            else None,
            found.registry_id,
            found.address,
            found.city,
            found.zip_code,
            facility_id,
        ),
    )
    return facility_id, True


def _county_exists(conn: psycopg.Connection, fips: str) -> bool:
    return conn.execute("SELECT 1 FROM counties WHERE fips = %s", (fips,)).fetchone() is not None


def lookup_county(conn: psycopg.Connection, state: str, county: str | None) -> str | None:
    if not county:
        return None
    name = re.sub(r"\s+(county|parish)$", "", county.strip(), flags=re.I).lower()
    row = conn.execute(
        "SELECT fips FROM counties WHERE state = %s AND lower(short_name) = %s",
        (state, name.replace("saint ", "st. ")),
    ).fetchone()
    return row[0] if row else None


def locate(
    conn: psycopg.Connection,
    raw: RawNotice,
    geocoder: Geocoder | None,
    frs_program: str | None,
    county_fips: str | None,
) -> GeoResult | None:
    if raw.latitude is not None and raw.longitude is not None:
        return GeoResult(raw.latitude, raw.longitude, "exact", "agency", county_fips=county_fips)
    if geocoder is not None:
        if frs_program and raw.facility_id:
            hit = geocoder.frs(frs_program, raw.facility_id)
            if hit:
                return hit
        if raw.address:
            hit = geocoder.census(raw.address) or geocoder.nominatim(raw.address)
            if hit:
                return hit
        else:
            hit = geocoder.frs_by_name(raw.facility_name, raw.state, raw.city)
            if hit:
                return hit
    if county_fips:
        row = conn.execute(
            "SELECT ST_Y(centroid::geometry), ST_X(centroid::geometry) FROM counties "
            "WHERE fips = %s",
            (county_fips,),
        ).fetchone()
        if row:
            return GeoResult(row[0], row[1], "county", "county", county_fips=county_fips)
    return None


# -- notices -----------------------------------------------------------------

_TRACKED = ("comment_deadline", "hearing_on", "stage", "issued_on")


def upsert_notice(conn: psycopg.Connection, raw: RawNotice, facility_id: int) -> tuple[int, int]:
    """Insert or update a notice. Returns ``(created, changed)`` as 0/1 flags."""
    content_hash = raw.content_hash()
    existing = (
        conn.cursor(row_factory=dict_row)
        .execute(
            "SELECT id, content_hash, comment_deadline, hearing_on, stage, issued_on "
            "FROM notices WHERE source = %s AND source_id = %s",
            (raw.source, raw.source_id),
        )
        .fetchone()
    )
    if existing and existing["content_hash"] == content_hash:
        conn.execute("UPDATE notices SET last_seen_at = now() WHERE id = %s", (existing["id"],))
        return 0, 0

    c = classify(raw)
    plain = to_jsonable(explain(raw, c))
    decision = "issued" if raw.stage is Stage.FINAL and raw.issued_on else None
    values: dict[str, Any] = {
        "slug": notice_slug(raw),
        "source": raw.source,
        "source_id": raw.source_id,
        "state": raw.state,
        "agency": raw.agency,
        "facility_id": facility_id,
        "facility_name": raw.facility_name,
        "title": raw.title,
        "permit_number": raw.permit_number,
        "permit_kind": str(c.kind),
        "action": str(c.action),
        "stage": str(raw.stage),
        "description": raw.description,
        "pollutants": Jsonb([asdict(p) for p in raw.pollutants]),
        "documents": Jsonb([asdict(d) for d in raw.documents]),
        "published_on": raw.published_on,
        "comment_start": raw.comment_start,
        "comment_deadline": raw.comment_deadline,
        "hearing_on": raw.hearing_on,
        "hearing_details": raw.hearing_details,
        "issued_on": raw.issued_on,
        "comment_url": raw.comment_url,
        "comment_email": raw.comment_email,
        "comment_address": raw.comment_address,
        "contact_name": raw.contact_name,
        "contact_phone": raw.contact_phone,
        "contact_email": raw.contact_email,
        "files_location": raw.files_location,
        "ej_community": raw.ej_community,
        "source_url": raw.source_url,
        "decision": decision,
        "plain": Jsonb(plain),
        "raw": Jsonb(json.loads(json.dumps(raw.to_dict(), default=str))),
        "content_hash": content_hash,
    }
    columns = ", ".join(values)
    placeholders = ", ".join(f"%({k})s" for k in values)
    if existing is None:
        row = conn.execute(
            f"INSERT INTO notices ({columns}) VALUES ({placeholders}) RETURNING id",
            values,
        ).fetchone()
        assert row is not None
        notice_id = row[0]
        _event(conn, notice_id, "published", raw.published_on, raw.title)
        if raw.hearing_on:
            _event(conn, notice_id, "hearing", raw.hearing_on, raw.hearing_details)
        if raw.stage is Stage.FINAL:
            _event(conn, notice_id, "final", raw.issued_on, "Permit issued")
        return 1, 0

    notice_id = existing["id"]
    fixed = {"slug", "source", "source_id"}
    assignments = ", ".join(f"{k} = %({k})s" for k in values if k not in fixed)
    conn.execute(
        f"UPDATE notices SET {assignments}, last_seen_at = now(), updated_at = now() "
        "WHERE id = %(id)s",
        {**values, "id": notice_id},
    )
    if existing["comment_deadline"] != raw.comment_deadline and raw.comment_deadline:
        _event(conn, notice_id, "deadline_changed", raw.comment_deadline, None)
    if existing["hearing_on"] != raw.hearing_on and raw.hearing_on:
        _event(conn, notice_id, "hearing", raw.hearing_on, raw.hearing_details)
    if existing["stage"] != str(Stage.FINAL) and raw.stage is Stage.FINAL:
        _event(conn, notice_id, "final", raw.issued_on, "Permit issued")
    return 0, 1


def _event(
    conn: psycopg.Connection, notice_id: int, kind: str, happened_on: object, detail: str | None
) -> None:
    conn.execute(
        "INSERT INTO notice_events (notice_id, kind, happened_on, detail) VALUES (%s, %s, %s, %s)",
        (notice_id, kind, happened_on, detail),
    )
