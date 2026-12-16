"""Indiana Department of Environmental Management (IDEM).

IDEM lists every public notice, by county, at
https://www.in.gov/idem/public-notices/public-notices-all-regions. Air
permits appear as "Notice of 30-Day Public Comment Period for Draft Air
Permit" rows that link to a PDF notice. The PDF gives the facility address,
what the company applied for, and where to send comments, so the plugin
reads it too.

IDEM air permit numbers are "<county>-<tracking>-<plant>": "089-50680-00333"
is plant 00333 in Lake County (FIPS 18089). County plus plant id identify a
facility across permits. County code 777 is used for portable sources.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from dataclasses import replace
from urllib.parse import urljoin

from bs4 import Tag

from permitnear.http import FetchError
from permitnear.models import Document, RawNotice, Stage
from permitnear.scrapers._html import clean, soup, text
from permitnear.scrapers.base import PageStructureError, Scraper
from permitnear.text.dates import parse_date, parse_range
from permitnear.text.pollutants import find_pollutants

log = logging.getLogger(__name__)

LIST_URL = "https://www.in.gov/idem/public-notices/public-notices-all-regions"
HEADERS = (
    "name or facility",
    "type of notice/event",
    "publication dates",
    "public comment?",
    "additional information",
)


def parse_listing(html: str, base_url: str = LIST_URL) -> list[RawNotice]:
    doc = soup(html)
    tables = [
        t
        for t in doc.find_all("table")
        if [text(th).lower() for th in t.select("tr th.subhead")][:5] == list(HEADERS)
    ]
    if not tables:
        raise PageStructureError("no IDEM public-notice tables with the expected columns")

    notices: list[RawNotice] = []
    seen: set[str] = set()
    for table in tables:
        county: str | None = None
        for row in table.find_all("tr"):
            header = row.find("th", attrs={"colspan": True})
            if isinstance(header, Tag):
                label = text(header)
                county = None if "multi-county" in label.lower() else label
                continue
            cells = row.find_all("td", recursive=False)
            if len(cells) != len(HEADERS):
                continue
            notice = _parse_row(cells, county, base_url)
            if notice and notice.source_id not in seen:
                seen.add(notice.source_id)
                notices.append(notice)
    return notices


def _parse_row(cells: list[Tag], county: str | None, base_url: str) -> RawNotice | None:
    name = clean(text(cells[0]))
    links = [a for a in cells[1].find_all("a", href=True) if isinstance(a, Tag)]
    if not name or not links:
        return None
    main = links[0]
    kind = clean(re.sub(r"\[PDF\]", "", text(main), flags=re.I)) or "Public notice"
    href = urljoin(base_url, str(main["href"]))
    if "air permit" not in kind.lower() and "_air_" not in href:
        return None

    documents = [
        Document(
            title=clean(re.sub(r"\[PDF\]", "", text(a), flags=re.I)) or "Notice",
            url=urljoin(base_url, str(a["href"])),
        )
        for a in links
    ]
    has_hearing = any("hearing" in d.title.lower() for d in documents)

    info_lines = [clean(line) for line in cells[4].get_text("\n", strip=True).split("\n")]
    info = [line for line in info_lines if line]
    permit = None
    for line in info:
        match = re.match(r"(?:Permit Number|IDEM ID Number):\s*(.+)", line, re.I)
        if match:
            permit = match.group(1).strip()
            break
    hearing_lines: list[str] = []
    for index, line in enumerate(info):
        if re.search(r"hearing|meeting", line, re.I):
            hearing_lines = info[index:]
            break
    hearing_text = " ".join(hearing_lines) or None
    hearing_on = parse_date(" ".join(hearing_lines[1:])) if len(hearing_lines) > 1 else None

    start, end = parse_range(text(cells[2]))
    county_fips = plant_id = None
    code = re.match(r"^[A-Z]?\s?(\d{3})-\d{5}-(\d{5})", permit or "")
    if code:
        plant_id = f"{code.group(1)}-{code.group(2)}"  # county + plant: stable across permits
        if int(code.group(1)) % 2 == 1 and int(code.group(1)) <= 183:
            county_fips = "18" + code.group(1)
    filename = href.rsplit("/", 1)[-1].removesuffix(".pdf")
    return RawNotice(
        source=IndianaIDEM.id,
        source_id=f"{permit or name}:{filename}",
        state="IN",
        agency=IndianaIDEM.agency,
        facility_name=name,
        title=kind,
        permit_number=permit,
        facility_id=plant_id,
        county=county,
        county_fips=county_fips,
        source_url=href,
        published_on=start,
        comment_start=start,
        comment_deadline=end,
        stage=Stage.HEARING if has_hearing or hearing_on else Stage.DRAFT,
        hearing_on=hearing_on,
        hearing_details=hearing_text,
        documents=documents,
    )


def _squash(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def parse_notice_text(raw: str) -> dict[str, str]:
    """Pull structured details out of the text of an IDEM air notice PDF."""
    flat = _squash(raw)
    found: dict[str, str] = {}

    title = re.search(r"Preliminary Findings Regarding (?:an?\s+)?(.+?)\s+for\s+\S", flat)
    if title:
        found["title"] = re.sub(r"^the\s+", "", title.group(1), flags=re.I)

    address = re.search(
        r"located at\s+(.+?\b(?:Indiana|IN),?\s+\d{5}(?:-\d{4})?)", flat, flags=re.I
    )
    if address:
        found["address"] = address.group(1).strip(" ,")
        zip_match = re.search(r"(\d{5})(?:-\d{4})?$", found["address"])
        if zip_match:
            found["zip_code"] = zip_match.group(1)
        city = re.search(r",\s*([^,]+),\s*(?:Indiana|IN),?\s+\d{5}", found["address"])
        if city:
            found["city"] = city.group(1).strip()

    description = re.search(
        r"((?:The Indiana Department of Environmental Management|IDEM)[^.]*has received an "
        r"application.+?)(?=\s*A copy of)",
        flat,
    )
    if description:
        found["description"] = description.group(1)[:2000]

    library = re.search(r"have been sent to:\s*\n(.+?)\n\s*\n", raw, flags=re.S)
    if library:
        lines = [_squash(line) for line in library.group(1).splitlines() if line.strip()]
        found["files_location"] = ", ".join(lines)

    contact_block = re.search(r"Comments should be sent to:\s*\n(.+?)(?:\n\s*\n|In order to)",
                              raw, flags=re.S | re.I)  # fmt: skip
    if contact_block:
        lines = [_squash(line) for line in contact_block.group(1).splitlines() if line.strip()]
        if lines:
            found["contact_name"] = lines[0]
        address_lines = []
        for line in lines[1:]:
            if re.match(r"^\(?\d{3}\)|^or dial|^fax|^e-?mail", line, re.I):
                break
            address_lines.append(line)
        if address_lines:
            found["comment_address"] = ", ".join(address_lines)
        block = " ".join(lines)
        email = re.search(r"E-?mail:\s*([\w.+-]+@[\w-]+(?:\.[\w-]+)+)", block, re.I)
        if email:
            found["comment_email"] = email.group(1)
            found["contact_email"] = email.group(1)
        phone = re.search(r"dial directly:\s*(\(\d{3}\)\s*\d{3}-\d{4})", block, re.I) or re.search(
            r"(\(\d{3}\)\s*\d{3}-\d{4})", block
        )
        if phone:
            found["contact_phone"] = phone.group(1)

    return found


class IndianaIDEM(Scraper):
    id = "in-idem"
    state = "IN"
    agency = "Indiana Department of Environmental Management"
    agency_short = "IDEM"
    homepage = "https://www.in.gov/idem/"
    list_url = LIST_URL
    min_expected = 1

    def scrape(self) -> Iterator[RawNotice]:
        for notice in parse_listing(self.http.get_text(self.list_url), self.list_url):
            yield self.enrich(notice)

    def enrich(self, notice: RawNotice) -> RawNotice:
        try:
            details = parse_notice_text(self.http.get_pdf_text(notice.source_url))
        except (FetchError, ValueError) as exc:
            log.warning("could not read IDEM notice %s: %s", notice.source_url, exc)
            return notice
        title = details.pop("title", None)
        description = details.get("description")
        updated = replace(
            notice,
            title=title or notice.title,
            pollutants=find_pollutants(description) if description else [],
        )
        for key, value in details.items():
            setattr(updated, key, value)
        return updated
