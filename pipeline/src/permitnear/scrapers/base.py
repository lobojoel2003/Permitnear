"""Base class for state scraper plugins.

A plugin turns one agency's public-notice pages into :class:`RawNotice`
objects. Keep the parsing in pure functions that take HTML or text, so they
can be tested against saved fixtures, and keep network access in
:meth:`Scraper.scrape`.

When an agency redesigns its site the parser should fail loudly with
:class:`PageStructureError` instead of quietly returning nothing. The
scheduled canary workflow runs :meth:`Scraper.check` against the live site
and opens a GitHub issue when that happens.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import ClassVar

from permitnear.http import HttpClient
from permitnear.models import RawNotice


class PageStructureError(RuntimeError):
    """The agency page no longer looks the way the parser expects."""


@dataclass(slots=True)
class CheckReport:
    scraper: str
    ok: bool
    notices: int = 0
    problems: list[str] = field(default_factory=list)

    def summary(self) -> str:
        status = "OK" if self.ok else "BROKEN"
        lines = [f"{self.scraper}: {status} ({self.notices} air notices parsed)"]
        lines += [f"  - {problem}" for problem in self.problems]
        return "\n".join(lines)


class Scraper(ABC):
    """One plugin per agency. Subclasses set the class attributes below."""

    id: ClassVar[str]
    state: ClassVar[str]
    agency: ClassVar[str]
    agency_short: ClassVar[str]
    homepage: ClassVar[str]
    list_url: ClassVar[str]
    #: EPA Facility Registry Service program acronym for ``RawNotice.facility_id``
    frs_program: ClassVar[str | None] = None
    #: How many notices a healthy listing normally has at minimum. Zero means the
    #: listing may legitimately be empty, so the canary only checks structure.
    min_expected: ClassVar[int] = 0

    def __init__(self, http: HttpClient) -> None:
        self.http = http

    @abstractmethod
    def scrape(self) -> Iterator[RawNotice]:
        """Fetch the agency's listing (and detail pages) and yield air notices."""

    def check(self) -> CheckReport:
        """Fetch the live site and verify the parser still understands it."""
        report = CheckReport(scraper=self.id, ok=True)
        try:
            notices = list(self.scrape())
        except PageStructureError as exc:
            return CheckReport(self.id, ok=False, problems=[f"page structure changed: {exc}"])
        except Exception as exc:
            return CheckReport(self.id, ok=False, problems=[f"{type(exc).__name__}: {exc}"])
        report.notices = len(notices)
        if len(notices) < self.min_expected:
            report.ok = False
            report.problems.append(
                f"expected at least {self.min_expected} notices, parsed {len(notices)}"
            )
        report.problems += list(validate(notices))
        report.ok = report.ok and not report.problems
        return report


def validate(notices: Iterable[RawNotice]) -> Iterator[str]:
    """Yield problems that suggest the parser is reading the wrong cells."""
    seen: set[str] = set()
    for notice in notices:
        label = f"{notice.source_id} ({notice.facility_name!r})"
        if notice.source_id in seen:
            yield f"duplicate source_id {label}"
        seen.add(notice.source_id)
        if not notice.facility_name or len(notice.facility_name) > 250:
            yield f"implausible facility name for {label}"
        if notice.comment_deadline and notice.published_on:
            days = (notice.comment_deadline - notice.published_on).days
            if not 0 <= days <= 180:
                yield f"comment period of {days} days for {label}"
        if not notice.source_url.startswith("http"):
            yield f"source_url is not absolute for {label}"
