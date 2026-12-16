"""Geocoders used to place facilities on the map.

The pipeline tries, in order:

1. coordinates published by the agency,
2. EPA's Facility Registry Service (FRS), looked up by the agency's own
   facility id (Louisiana AI numbers live in FRS as program ``LA-TEMPO``),
3. the U.S. Census Bureau geocoder for a street address,
4. OpenStreetMap Nominatim for addresses Census cannot match,
5. the county's internal point, flagged as approximate.

Every answer is cached in ``geocode_cache`` so re-runs do not hit the
services again.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

import psycopg

from permitnear.config import Settings
from permitnear.http import FetchError, HttpClient

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class GeoResult:
    latitude: float
    longitude: float
    precision: str  # exact | address | county
    source: str
    matched: str | None = None
    county_fips: str | None = None
    registry_id: str | None = None
    address: str | None = None
    city: str | None = None
    zip_code: str | None = None


class Geocoder:
    def __init__(
        self, http: HttpClient, settings: Settings, conn: psycopg.Connection | None = None
    ) -> None:
        self.http = http
        self.settings = settings
        self.conn = conn
        self._failures: dict[str, int] = {}

    #: consecutive failures after which a provider is skipped for the rest of the run
    MAX_FAILURES = 3

    # -- cache ---------------------------------------------------------------
    def _cached(
        self, provider: str, query: str, fetch: Callable[[], GeoResult | None]
    ) -> GeoResult | None:
        if self.conn is not None:
            row = self.conn.execute(
                "SELECT result FROM geocode_cache WHERE provider = %s AND query = %s",
                (provider, query),
            ).fetchone()
            if row is not None:
                return GeoResult(**row[0]) if row[0] else None
        if self._failures.get(provider, 0) >= self.MAX_FAILURES:
            return None  # the service is down or rate-limiting us; try again next run
        try:
            result = fetch()
        except (FetchError, ValueError, KeyError, TypeError) as exc:
            self._failures[provider] = self._failures.get(provider, 0) + 1
            log.warning("%s geocoder failed for %r: %s", provider, query, exc)
            if self._failures[provider] == self.MAX_FAILURES:
                log.warning("skipping %s for the rest of this run", provider)
            return None  # do not cache failures: the service may be down
        self._failures[provider] = 0
        if self.conn is not None:
            self.conn.execute(
                "INSERT INTO geocode_cache (provider, query, result) VALUES (%s, %s, %s) "
                "ON CONFLICT (provider, query) DO UPDATE SET result = EXCLUDED.result, "
                "created_at = now()",
                (provider, query, json.dumps(asdict(result)) if result else None),
            )
        return result

    # -- providers -----------------------------------------------------------
    def census(self, address: str) -> GeoResult | None:
        """U.S. Census Bureau one-line address geocoder (with county)."""

        def fetch() -> GeoResult | None:
            data = self.http.get_json(
                f"{self.settings.census_geocoder_url}/geographies/onelineaddress",
                params={
                    "address": address,
                    "benchmark": "Public_AR_Current",
                    "vintage": "Current_Current",
                    "layers": "Counties",
                    "format": "json",
                },
            )
            return parse_census(data)

        return self._cached("census", address.lower(), fetch)

    def census_county_at(self, latitude: float, longitude: float) -> str | None:
        """County FIPS for a point, from the Census geographies service."""
        data = self.http.get_json(
            f"{self.settings.census_geocoder_url}/geographies/coordinates",
            params={
                "x": f"{longitude:.6f}",
                "y": f"{latitude:.6f}",
                "benchmark": "Public_AR_Current",
                "vintage": "Current_Current",
                "layers": "Counties",
                "format": "json",
            },
        )
        counties = _dig(data, "result", "geographies", "Counties") or []
        return str(counties[0]["GEOID"]) if counties else None

    def frs(self, program: str, program_id: str) -> GeoResult | None:
        """EPA Facility Registry Service lookup by a state program id."""

        def fetch() -> GeoResult | None:
            data = self.http.get_json(
                self.settings.frs_url,
                params={"pgm_sys_acrnm": program, "pgm_sys_id": program_id, "output": "JSON"},
            )
            return parse_frs(data)

        return self._cached("frs", f"{program}:{program_id}", fetch)

    def frs_by_name(self, name: str, state: str, city: str | None = None) -> GeoResult | None:
        """FRS search by facility name; accepted only when exactly one facility matches."""

        def fetch() -> GeoResult | None:
            params = {"facility_name": name, "state_abbr": state, "output": "JSON"}
            if city:
                params["city_name"] = city
            data = self.http.get_json(self.settings.frs_url, params=params)
            facilities = _dig(data, "Results", "FRSFacility") or []
            return parse_frs(data) if len(facilities) == 1 else None

        return self._cached("frs-name", f"{state}:{city or ''}:{name}".lower(), fetch)

    def nominatim(self, query: str) -> GeoResult | None:
        """OpenStreetMap Nominatim (max 1 request per second, cached)."""

        def fetch() -> GeoResult | None:
            data = self.http.get_json(
                f"{self.settings.nominatim_url}/search",
                params={"q": query, "format": "jsonv2", "countrycodes": "us", "limit": "1"},
            )
            if not isinstance(data, list) or not data:
                return None
            hit = data[0]
            return GeoResult(
                latitude=float(hit["lat"]),
                longitude=float(hit["lon"]),
                precision="address",
                source="nominatim",
                matched=hit.get("display_name"),
            )

        return self._cached("nominatim", query.lower(), fetch)


def _dig(data: Any, *keys: str) -> Any:
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def parse_census(data: Any) -> GeoResult | None:
    matches = _dig(data, "result", "addressMatches") or []
    if not matches:
        return None
    best = matches[0]
    coords = best["coordinates"]
    counties = _dig(best, "geographies", "Counties") or []
    parts = best.get("addressComponents") or {}
    return GeoResult(
        latitude=float(coords["y"]),
        longitude=float(coords["x"]),
        precision="address",
        source="census",
        matched=best.get("matchedAddress"),
        county_fips=str(counties[0]["GEOID"]) if counties else None,
        city=(parts.get("city") or "").title() or None,
        zip_code=parts.get("zip") or None,
    )


def parse_frs(data: Any) -> GeoResult | None:
    facilities = _dig(data, "Results", "FRSFacility") or []
    located = [f for f in facilities if f.get("Latitude83") and f.get("Longitude83")]
    if not located:
        return None
    best = located[0]
    return GeoResult(
        latitude=float(best["Latitude83"]),
        longitude=float(best["Longitude83"]),
        precision="exact",
        source="frs",
        matched=best.get("FacilityName"),
        county_fips=best.get("FIPSCode") or None,
        registry_id=best.get("RegistryId") or None,
        address=best.get("LocationAddress") or None,
        city=(best.get("CityName") or "").title() or None,
        zip_code=best.get("ZipCode") or None,
    )
