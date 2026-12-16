"""Colorado Department of Public Health and Environment, Air Pollution Control Division.

The "Current public notice periods" section of
https://cdphe.colorado.gov/apcd/air-permit-public-notices groups notices
under bold "Public Notice Period: <start> through <end>." headings. Each
notice is a list item linking to a Google Drive folder (public notice,
draft permit, analysis), titled "<facility> - <operator> - <County> County",
with nested items for the address or legal land description and, when the
facility filed an Environmental Justice Summary, whether it sits in a
disproportionately impacted community.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from urllib.parse import urljoin

from bs4 import Tag

from permitnear.models import Document, RawNotice, Stage
from permitnear.scrapers._html import clean, soup, text
from permitnear.scrapers.base import PageStructureError, Scraper
from permitnear.text.dates import parse_range

LIST_URL = "https://cdphe.colorado.gov/apcd/air-permit-public-notices"
ANCHOR_ID = "currentpublicnoticeperiods"
PERIOD = re.compile(r"public notice period:\s*(.+)", re.I)
PLSS = re.compile(r"\b(?:sec(?:tion)?\.?\s*\d+|T\s?\d+\s?[NS]\b|R\s?\d+\s?[EW]\b)", re.I)
ZIP = re.compile(r"\b8\d{4}(?:-\d{4})?\b")
DRIVE_ID = re.compile(r"/folders/([\w-]+)")


def parse_listing(html: str, base_url: str = LIST_URL) -> list[RawNotice]:
    doc = soup(html)
    anchor = doc.find(id=ANCHOR_ID)
    heading = anchor.find_parent(["h2", "h3"]) if isinstance(anchor, Tag) else None
    if not isinstance(heading, Tag):
        heading = next(
            (h for h in doc.find_all(["h2", "h3"]) if "current public notice" in text(h).lower()),
            None,
        )
    if not isinstance(heading, Tag):
        raise PageStructureError("'Current public notice periods' heading not found")

    comment_email = _find_mailto(doc, "airpermitcomments")
    feedback = doc.find("a", href=re.compile(r"docs\.google\.com/forms"))
    comment_url = str(feedback["href"]) if isinstance(feedback, Tag) else None

    notices: list[RawNotice] = []
    start: date | None = None
    end: date | None = None
    for node in heading.find_next_siblings():
        if not isinstance(node, Tag):
            continue
        if node.name in {"h2", "h3"}:
            break
        if node.name == "p":
            match = PERIOD.search(text(node))
            if match:
                start, end = parse_range(match.group(1))
            continue
        if node.name == "ul" and start is not None:
            for item in node.find_all("li", recursive=False):
                notice = _parse_item(item, start, end, base_url, comment_email, comment_url)
                if notice:
                    notices.append(notice)
    return notices


def _find_mailto(doc: Tag, needle: str) -> str | None:
    for link in doc.find_all("a", href=re.compile(r"^mailto:", re.I)):
        address = str(link["href"]).split(":", 1)[1].split("?")[0].strip()
        if needle in address.lower():
            return address
    return None


def _parse_item(
    item: Tag,
    start: date,
    end: date | None,
    base_url: str,
    comment_email: str | None,
    comment_url: str | None,
) -> RawNotice | None:
    link = item.find("a", href=True)
    if isinstance(link, Tag):
        title: str | None = text(link)
    else:
        first = item.find(string=True, recursive=False)
        title = clean(str(first)) if first else None
    if not title:
        return None
    parts = [p.strip() for p in re.split(r"\s+[-–]\s+", title) if p.strip()]
    county = None
    if parts and re.search(r"\bcounty\b", parts[-1], re.I):
        county = re.sub(r"\s*county\s*$", "", parts.pop(), flags=re.I).strip()
    facility = " - ".join(parts) or title

    address = location_note = None
    ej: bool | None = None
    details = item.find("ul")
    for detail in details.find_all("li", recursive=False) if isinstance(details, Tag) else []:
        line = text(detail)
        lower = line.lower()
        if "disproportionately impacted" in lower:
            ej = not re.search(r"\bnot\b", lower)
        elif ZIP.search(line) or re.match(r"^\d+\s+\w", line):
            address = line
            if PLSS.search(line):
                location_note = line
        elif PLSS.search(line):
            location_note = line
        elif address is None and location_note is None:
            address = line

    href = str(link["href"]) if isinstance(link, Tag) else base_url
    folder = DRIVE_ID.search(href)
    slug = re.sub(r"[^a-z0-9]+", "-", facility.lower()).strip("-")[:60]
    source_id = folder.group(1) if folder else f"{slug}:{start}"
    documents = [Document("Public notice, draft permit and analysis", urljoin(base_url, href))]

    return RawNotice(
        source=ColoradoCDPHE.id,
        source_id=source_id,
        state="CO",
        agency=ColoradoCDPHE.agency,
        facility_name=facility,
        title="Public comment period for a draft air permit",
        source_url=f"{base_url}#{ANCHOR_ID}",
        county=county,
        address=address,
        location_note=location_note,
        published_on=start,
        comment_start=start,
        comment_deadline=end,
        stage=Stage.DRAFT,
        documents=documents,
        comment_email=comment_email,
        comment_url=comment_url,
        ej_community=ej,
    )


class ColoradoCDPHE(Scraper):
    id = "co-cdphe"
    state = "CO"
    agency = "Colorado Department of Public Health and Environment"
    agency_short = "CDPHE"
    homepage = "https://cdphe.colorado.gov/apcd"
    list_url = LIST_URL

    def scrape(self) -> Iterator[RawNotice]:
        yield from parse_listing(self.http.get_text(self.list_url), self.list_url)
