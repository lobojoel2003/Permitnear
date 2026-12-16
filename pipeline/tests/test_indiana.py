from datetime import date

import pytest
import respx
from httpx import Response

from permitnear.http import FetchError, HttpClient
from permitnear.models import Stage
from permitnear.scrapers.base import PageStructureError
from permitnear.scrapers.indiana import LIST_URL, IndianaIDEM, parse_listing, parse_notice_text


@pytest.fixture
def notices(fixture_text):
    return parse_listing(fixture_text("indiana/public-notices-all-regions.html"))


def by_name(notices, name):
    return next(n for n in notices if n.facility_name == name)


def test_keeps_air_permits_only(notices):
    assert len(notices) == 33
    assert all("air" in n.source_url for n in notices)
    assert not any("NPDES" in n.title for n in notices)


def test_row_details(notices):
    gypsum = by_name(notices, "United States Gypsum Company")
    assert gypsum.county == "Lake"
    assert gypsum.county_fips == "18089"  # county FIPS from the permit number
    assert gypsum.facility_id == "089-00333"  # county + plant id
    assert gypsum.permit_number == "089-50680-00333"
    assert gypsum.comment_start == date(2026, 12, 15)
    assert gypsum.comment_deadline == date(2027, 1, 14)
    assert gypsum.stage is Stage.DRAFT
    assert gypsum.source_url == "https://www.in.gov/idem/files/notice_20270114_air_50680pn-cm.pdf"


def test_hearings(notices):
    eki = by_name(notices, "Microsoft EKI Campus")
    assert eki.stage is Stage.HEARING
    assert eki.hearing_on == date(2027, 1, 13)
    assert eki.hearing_details and "Virtual Public Hearing" in eki.hearing_details
    assert len(eki.documents) == 3
    pending = next(n for n in notices if n.permit_number == "089-50590-00739")
    assert pending.comment_deadline is None  # "to be determined"
    assert pending.hearing_details == "Public Hearing being scheduled"


def test_permit_prefixes_and_portable_sources(notices):
    assert by_name(notices, "Ellison Bakery, LLC").county_fips == "18003"
    assert by_name(notices, "Ellison Bakery, LLC").facility_id == "003-00552"
    # 777 is IDEM's code for portable sources, not a county
    rieth = by_name(notices, "Rieth Riley Construction Company, Inc.")
    assert rieth.county_fips is None
    assert rieth.facility_id == "777-05371"
    assert by_name(notices, "Nix Industrial").permit_number == "129-50657-00074"


def test_year_typo_is_repaired(notices):
    assert by_name(notices, "Outland Custom Coatings LLC").comment_deadline == date(2027, 1, 9)


def test_notice_text(fixture_text):
    found = parse_notice_text(fixture_text("indiana/notice_20270114_air_50680pn-cm.txt"))
    assert found["title"] == "Significant Modification to a Part 70 Operating Permit"
    assert found["address"] == "301 Riley Road, East Chicago, Indiana 46312"
    assert found["city"] == "East Chicago"
    assert found["zip_code"] == "46312"
    assert found["comment_email"] == "reviewer@idem.IN.gov"
    assert found["contact_phone"] == "(317) 555-0142"
    assert found["comment_address"] == (
        "IDEM, Office of Air Quality, Indiana Government Center North, "
        "100 North Senate Avenue, Room 13W, Indianapolis, Indiana 46204-2251"
    )
    assert found["files_location"] == (
        "East Chicago Public Library Main Branch, 2401 E Columbus Dr, East Chicago, IN 46312"
    )
    assert "NOx emission factor" in str(found["description"])


@pytest.mark.parametrize(
    ("name", "title", "city"),
    [
        (
            "notice_20261216_air_50314pn-js.txt",
            "Renewal of a Federally Enforceable State Operating Permit (FESOP)",
            "Richmond",
        ),
        (
            "notice_20261224_air_50792pn-cm.txt",
            "New Source Construction and Minor Source Operating Permit (MSOP)",
            "Fort Wayne",
        ),
        (
            "notice_20270118_air_50527pn-js.txt",
            "New Source Construction and Federally Enforceable State Operating Permit (FESOP)",
            "Granger",
        ),
    ],
)
def test_notice_text_variants(fixture_text, name, title, city):
    found = parse_notice_text(fixture_text(f"indiana/{name}"))
    assert found["title"] == title
    assert found["city"] == city
    assert found["comment_email"] == "reviewer@idem.IN.gov"


def test_redesign_is_detected():
    with pytest.raises(PageStructureError):
        parse_listing("<table><tr><th>Facility</th></tr></table>")


@respx.mock
def test_scrape_enriches_from_pdf(fixture_text, monkeypatch):
    respx.get(LIST_URL).mock(
        return_value=Response(200, text=fixture_text("indiana/public-notices-all-regions.html"))
    )
    pdf_text = fixture_text("indiana/notice_20270114_air_50680pn-cm.txt")

    def fake_pdf(self, url):
        if url.endswith("50680pn-cm.pdf"):
            return pdf_text
        raise FetchError("404")

    monkeypatch.setattr(HttpClient, "get_pdf_text", fake_pdf)
    with HttpClient(min_interval=0, retries=0) as http:
        notices = list(IndianaIDEM(http).scrape())
    assert len(notices) == 33
    gypsum = by_name(notices, "United States Gypsum Company")
    assert gypsum.address == "301 Riley Road, East Chicago, Indiana 46312"
    assert gypsum.title == "Significant Modification to a Part 70 Operating Permit"
    assert [p.code for p in gypsum.pollutants] == ["NOX"]
    # a notice whose PDF failed keeps the listing data
    assert by_name(notices, "RJR Drying, Inc").address is None
