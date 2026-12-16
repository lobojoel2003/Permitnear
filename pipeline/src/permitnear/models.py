"""Data model shared by every scraper plugin and the pipeline.

Scrapers emit :class:`RawNotice` objects. They describe what the agency page
says, nothing more. Classification, plain-language text, geocoding and storage
happen later in the pipeline so that a plugin stays small and easy to fix
when an agency redesigns its pages.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any


class Stage(StrEnum):
    """Where a permit is in the public-participation process."""

    DRAFT = "draft"  # draft permit out for public comment
    PROPOSED = "proposed"  # proposed Title V permit (public comment and/or EPA review)
    HEARING = "hearing"  # a public hearing has been announced
    FINAL = "final"  # the agency issued or denied the permit


class Action(StrEnum):
    """What the facility is asking for."""

    NEW = "new"
    RENEWAL = "renewal"
    MODIFICATION = "modification"
    RENEWAL_MODIFICATION = "renewal_modification"
    OTHER = "other"


class PermitKind(StrEnum):
    TITLE_V = "title_v"
    PSD = "psd"
    CONSTRUCTION = "construction"
    STATE_OPERATING = "state_operating"
    MINOR = "minor"
    GENERAL = "general"
    REGISTRATION = "registration"
    AIR_PERMIT = "air_permit"


@dataclass(slots=True)
class Document:
    title: str
    url: str


@dataclass(slots=True)
class PollutantAmount:
    """A pollutant the notice mentions, with an amount when the notice gives one."""

    code: str
    tons_per_year: float | None = None
    change: str | None = None  # "increase" | "decrease" | None


@dataclass(slots=True)
class RawNotice:
    """One public notice as published by an agency."""

    source: str  # scraper id, e.g. "la-ldeq"
    source_id: str  # stable id of this notice within the source
    state: str  # two-letter postal code
    agency: str
    facility_name: str
    title: str  # agency's own subject line
    source_url: str
    permit_number: str | None = None
    facility_id: str | None = None  # agency facility id (Louisiana "AI" number, ...)
    address: str | None = None
    city: str | None = None
    county: str | None = None
    county_fips: str | None = None  # 5-digit state+county FIPS code
    zip_code: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    location_note: str | None = None  # legal description such as "SWNE Sec 8 T4N R64W"
    published_on: date | None = None
    comment_start: date | None = None
    comment_deadline: date | None = None
    hearing_on: date | None = None
    hearing_details: str | None = None
    issued_on: date | None = None
    stage: Stage = Stage.DRAFT
    description: str | None = None
    pollutants: list[PollutantAmount] = field(default_factory=list)
    documents: list[Document] = field(default_factory=list)
    comment_url: str | None = None
    comment_email: str | None = None
    comment_address: str | None = None
    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    files_location: str | None = None  # library or office holding paper copies
    ej_community: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key, value in data.items():
            if isinstance(value, date):
                data[key] = value.isoformat()
        data["stage"] = str(self.stage)
        return data

    def content_hash(self) -> str:
        """Hash of everything the agency published; changes trigger a re-ingest."""
        payload = json.dumps(self.to_dict(), sort_keys=True, default=str)
        return hashlib.sha256(payload.encode()).hexdigest()[:32]
