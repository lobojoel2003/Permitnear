"""Load reference data: school locations and where people live.

* Schools come from the NCES EDGE public school geocode file (pipe-delimited,
  about 100,000 schools) or any CSV with ``name``, ``latitude`` and
  ``longitude`` columns (plus optional ``kind``, ``address``, ``city``,
  ``state``, ``id``).
* Population comes from the Census Bureau's 2020 block-group centers of
  population (``CenPop2020_Mean_BG``), one point per block group.
"""

from __future__ import annotations

import csv
import io
import logging
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

import psycopg

from permitnear.http import HttpClient

log = logging.getLogger(__name__)

NCES_SCHOOLS_URL = "https://nces.ed.gov/programs/edge/data/EDGE_GEOCODE_PUBLICSCH_2526.zip"
CENPOP_URL = (
    "https://www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG{fips}.txt"
)
STATE_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09",
    "DE": "10", "DC": "11", "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17",
    "IN": "18", "IA": "19", "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MD": "24",
    "MA": "25", "MI": "26", "MN": "27", "MS": "28", "MO": "29", "MT": "30", "NE": "31",
    "NV": "32", "NH": "33", "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38",
    "OH": "39", "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46",
    "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53", "WV": "54",
    "WI": "55", "WY": "56", "PR": "72",
}  # fmt: skip

# Column order of the NCES EDGE public school geocode .TXT file (no header row).
NCES_COLUMNS = ("NCESSCH", "LEAID", "NAME", "OPSTFIPS", "STREET", "CITY", "STATE", "ZIP",
                "STFIP", "CNTY", "NMCNTY", "LOCALE", "LAT", "LON")  # fmt: skip


def read_source(source: str, http: HttpClient | None = None) -> bytes:
    if source.startswith(("http://", "https://")):
        client = http or HttpClient(timeout=300)
        log.info("downloading %s", source)
        return client.get(source).content
    return Path(source).read_bytes()


def _text_from(blob: bytes) -> str:
    if blob[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith((".txt", ".csv"))]
            if not names:
                raise ValueError("zip file has no .txt or .csv member")
            blob = archive.read(names[0])
    return blob.decode("utf-8-sig", errors="replace")


def parse_schools(text: str, states: set[str] | None = None) -> Iterator[dict[str, object]]:
    first = text.split("\n", 1)[0]
    if "|" in first and not first.upper().startswith("NCESSCH|"):
        rows: Iterable[dict[str, str]] = (
            dict(zip(NCES_COLUMNS, line.rstrip("\r").split("|"), strict=False))
            for line in text.splitlines()
            if line.strip()
        )
    else:
        delimiter = "|" if "|" in first else ","
        rows = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    for row in rows:
        norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        state = norm.get("state", "").upper()
        if states and state not in states:
            continue
        lat = norm.get("lat") or norm.get("latitude")
        lon = norm.get("lon") or norm.get("longitude")
        name = norm.get("name") or norm.get("sch_name")
        if not (lat and lon and name):
            continue
        try:
            latitude, longitude = float(lat), float(lon)
        except ValueError:
            continue
        yield {
            "kind": norm.get("kind") or "school",
            "name": name,
            "address": norm.get("street") or norm.get("address") or None,
            "city": norm.get("city") or None,
            "state": state or None,
            "source": "nces" if "ncessch" in norm else "csv",
            "source_id": norm.get("ncessch") or norm.get("id") or f"{name}:{lat}:{lon}",
            "latitude": latitude,
            "longitude": longitude,
        }


def load_schools(
    conn: psycopg.Connection, source: str = NCES_SCHOOLS_URL, states: set[str] | None = None
) -> int:
    rows = list(parse_schools(_text_from(read_source(source)), states))
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO sites (kind, name, address, city, state, source, source_id, location) "
            "VALUES (%(kind)s, %(name)s, %(address)s, %(city)s, %(state)s, %(source)s, "
            "%(source_id)s, ST_SetSRID(ST_MakePoint(%(longitude)s, %(latitude)s), 4326)) "
            "ON CONFLICT (source, source_id) DO UPDATE SET name = EXCLUDED.name, "
            "kind = EXCLUDED.kind, address = EXCLUDED.address, city = EXCLUDED.city, "
            "location = EXCLUDED.location",
            rows,
        )
    return len(rows)


def parse_population(text: str) -> Iterator[tuple[str, int, float, float]]:
    for row in csv.DictReader(io.StringIO(text)):
        norm = {k.strip().upper(): v.strip() for k, v in row.items() if k}
        geoid = norm["STATEFP"] + norm["COUNTYFP"] + norm["TRACTCE"] + norm["BLKGRPCE"]
        yield geoid, int(norm["POPULATION"]), float(norm["LATITUDE"]), float(norm["LONGITUDE"])


def load_population(conn: psycopg.Connection, source: str) -> int:
    rows = list(parse_population(_text_from(read_source(source))))
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO population_points (geoid, population, location) "
            "VALUES (%s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326)) "
            "ON CONFLICT (geoid) DO UPDATE SET population = EXCLUDED.population, "
            "location = EXCLUDED.location",
            [(g, p, lon, lat) for g, p, lat, lon in rows],
        )
    return len(rows)


def population_url(state: str) -> str:
    try:
        return CENPOP_URL.format(fips=STATE_FIPS[state.upper()])
    except KeyError as exc:
        raise SystemExit(f"unknown state {state!r}") from exc
