"""Louisiana Department of Environmental Quality (LDEQ).

LDEQ publishes every permit public notice in one paginated table at
https://www.deq.louisiana.gov/public-notices. Each row lists the company,
the facility's "Agency Interest" (AI) number, the permit number, a subject
line, the media (air, water, waste), dates and attachment links. The
"Issue Date" column fills in when the final permit is issued.

The table has no street address, so the pipeline locates each facility
through EPA's Facility Registry Service using the AI number (``LA-TEMPO``).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from urllib.parse import urlencode, urljoin

from bs4 import Tag

from permitnear.models import Document, RawNotice, Stage
from permitnear.scrapers._html import attr, clean, soup, text
from permitnear.scrapers.base import PageStructureError, Scraper
from permitnear.text.dates import parse_date

REQUIRED_COLUMNS = (
    "company",
    "public notice ai",
    "activity",
    "permit number",
    "subject",
    "media",
    "publication date",
    "comment deadline",
    "hearing date",
    "issue date",
    "attachments",
    "submit comment",
)
LIST_URL = "https://www.deq.louisiana.gov/public-notices"


@dataclass(slots=True)
class ListingPage:
    notices: list[RawNotice]
    current_page: int
    last_page: int  # highest page in the (sliding) pagination window


def parse_listing(html: str, base_url: str = LIST_URL) -> ListingPage:
    """Parse one page of the LDEQ public-notice table, keeping air notices only."""
    doc = soup(html)
    table = doc.select_one("table.pn-table") or doc.find("table")
    if not isinstance(table, Tag):
        raise PageStructureError("LDEQ public-notice table not found")

    headers = [text(th).lower() for th in table.select("thead th")]
    missing = [col for col in REQUIRED_COLUMNS if col not in headers]
    if missing:
        raise PageStructureError(f"LDEQ table is missing columns: {', '.join(missing)}")
    col = {name: headers.index(name) for name in REQUIRED_COLUMNS}

    notices: list[RawNotice] = []
    body = table.find("tbody")
    for row in (body if isinstance(body, Tag) else table).find_all("tr", recursive=False):
        cells = row.find_all("td", recursive=False)
        if len(cells) < len(REQUIRED_COLUMNS):
            continue  # "no results" or spacer rows
        media = text(cells[col["media"]])
        subject = text(cells[col["subject"]])
        # Air rows also carry state plans and emission reports; keep permit actions only.
        if "air" not in media.lower() or "permit" not in subject.lower():
            continue
        notices.append(_parse_row(doc, cells, col, base_url))

    values = (attr(x, "data-value") for x in doc.select("#pagination [data-value]"))
    pages = [int(v) for v in values if v and v.isdigit()]
    current = doc.select_one("#pagination [aria-current] [data-value]")
    current_value = attr(current, "data-value")
    current_page = int(current_value) if current_value and current_value.isdigit() else 1
    return ListingPage(notices=notices, current_page=current_page, last_page=max(pages, default=1))


def _parse_row(doc: Tag, cells: list[Tag], col: dict[str, int], base_url: str) -> RawNotice:
    def cell(name: str) -> str | None:
        return clean(text(cells[col[name]]))

    company = cell("company") or "Unknown facility"
    ai_match = re.search(r"\d+", cell("public notice ai") or "")
    ai = ai_match.group(0) if ai_match else None
    activity = cell("activity")
    permit = cell("permit number")
    subject = cell("subject") or "Air permit public notice"
    issued = parse_date(cell("issue date"))
    hearing = parse_date(cell("hearing date"))
    published = parse_date(cell("publication date"))
    pub_cell = cells[col["publication date"]]
    published = parse_date(attr(pub_cell, "data-pub-date")) or published

    if issued:
        stage = Stage.FINAL
    elif re.search(r"\bhearing\b", subject, re.I):
        stage = Stage.HEARING
    elif subject.upper().startswith("PROPOSED"):
        stage = Stage.PROPOSED
    else:
        stage = Stage.DRAFT

    documents: list[Document] = []
    button = cells[col["attachments"]].find(attrs={"aria-controls": True})
    dialog_id = attr(button, "aria-controls") if isinstance(button, Tag) else None
    if dialog_id:
        dialog = doc.find(id=dialog_id)
        if isinstance(dialog, Tag):
            for link in dialog.find_all("a", href=True):
                url = urljoin(base_url, str(link["href"]))
                documents.append(Document(title=text(link), url=url))

    comment_link = cells[col["submit comment"]].find("a", href=True)
    comment_url = str(comment_link["href"]).strip() if isinstance(comment_link, Tag) else None

    source_id = ":".join(part for part in (ai, activity, permit) if part) or company
    query = urlencode({"q": permit or company})
    return RawNotice(
        source=LouisianaLDEQ.id,
        source_id=source_id,
        state="LA",
        agency=LouisianaLDEQ.agency,
        facility_name=company,
        facility_id=ai,
        title=subject,
        permit_number=permit,
        source_url=f"{base_url}?{query}",
        published_on=published,
        comment_start=published,
        comment_deadline=parse_date(cell("comment deadline")),
        hearing_on=hearing,
        issued_on=issued,
        stage=stage,
        documents=documents,
        comment_url=comment_url,
        contact_phone="(225) 219-5337",
    )


class LouisianaLDEQ(Scraper):
    id = "la-ldeq"
    state = "LA"
    agency = "Louisiana Department of Environmental Quality"
    agency_short = "LDEQ"
    homepage = "https://www.deq.louisiana.gov"
    list_url = LIST_URL
    frs_program = "LA-TEMPO"
    min_expected = 1
    max_pages = 25

    def scrape(self) -> Iterator[RawNotice]:
        seen: set[str] = set()
        page = 1
        while page <= self.max_pages:
            html = self.http.get_text(self.list_url, params={"pn": str(page)})
            listing = parse_listing(html, self.list_url)
            if listing.current_page != page:
                break  # asked past the end; the site served another page instead
            for notice in listing.notices:
                if notice.source_id not in seen:
                    seen.add(notice.source_id)
                    yield notice
            if page >= listing.last_page:
                break
            page += 1
