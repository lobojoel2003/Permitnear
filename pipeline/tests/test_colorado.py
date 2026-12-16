from datetime import date

import pytest
import respx
from httpx import Response

from permitnear.http import HttpClient
from permitnear.scrapers.base import PageStructureError
from permitnear.scrapers.colorado import LIST_URL, ColoradoCDPHE, parse_listing


@pytest.fixture
def notices(fixture_text):
    return parse_listing(fixture_text("colorado/air-permit-public-notices.html"))


def test_parses_all_current_notices(notices):
    assert len(notices) == 17
    first = notices[0]
    assert first.facility_name == "TruStile Doors, LLC - TruStile Denver"
    assert first.county == "Adams"
    assert first.address == "1111 E. 71st Avenue, Denver, CO 80229"
    assert first.ej_community is True
    assert first.comment_start == date(2026, 12, 15)
    assert first.comment_deadline == date(2027, 1, 14)
    assert first.comment_email == "cdphe_apcd_airpermitcomments@state.co.us"
    assert first.comment_url and "docs.google.com/forms" in first.comment_url
    assert first.source_id == "1FgVDWfMsArZIO0DP9GAxEQX9CNWTivir"
    assert first.documents[0].url.startswith("https://drive.google.com/")


def test_legal_land_descriptions_are_kept(notices):
    sky_ranch = next(n for n in notices if n.facility_name.startswith("Sky Ranch"))
    assert sky_ranch.address is None
    assert sky_ranch.location_note == "NESE Sec 10, T4S, R65W"
    assert sky_ranch.county == "Arapahoe"


def test_address_with_land_description(notices):
    terminal = next(n for n in notices if "Buckingham Terminal" in n.facility_name)
    assert terminal.address and terminal.address.endswith("Colorado 80742")
    assert terminal.location_note == terminal.address


def test_ej_is_none_when_not_stated(notices):
    hen = next(n for n in notices if "Hen Sec 8" in n.facility_name)
    assert hen.ej_community is None


def test_source_ids_are_unique(notices):
    assert len({n.source_id for n in notices}) == len(notices)


def test_redesign_is_detected():
    with pytest.raises(PageStructureError):
        parse_listing("<html><h2>Something else</h2></html>")


def test_empty_listing_is_allowed():
    html = (
        "<h2><a id='currentpublicnoticeperiods'></a>Current public notice periods</h2><p>None.</p>"
    )
    assert parse_listing(html) == []


@respx.mock
def test_scrape(fixture_text):
    respx.get(LIST_URL).mock(
        return_value=Response(200, text=fixture_text("colorado/air-permit-public-notices.html"))
    )
    with HttpClient(min_interval=0, retries=0) as http:
        assert len(list(ColoradoCDPHE(http).scrape())) == 17
