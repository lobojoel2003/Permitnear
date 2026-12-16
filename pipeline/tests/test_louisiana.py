from datetime import date

import httpx
import pytest
import respx

from permitnear.http import HttpClient
from permitnear.models import Stage
from permitnear.scrapers.base import PageStructureError
from permitnear.scrapers.louisiana import LIST_URL, LouisianaLDEQ, parse_listing


def test_parses_air_rows_only(fixture_text):
    page = parse_listing(fixture_text("louisiana/public-notices-page1.html"))
    assert page.current_page == 1
    assert page.last_page == 4
    assert len(page.notices) == 4  # 13 rows, 4 of them air quality
    first = page.notices[0]
    assert first.facility_name == "Marais Pipeline, LLC - Marias Compressor Station"
    assert first.facility_id == "250675"
    assert first.permit_number == "0520-00551-V0"
    assert first.source_id == "250675:PER20260001:0520-00551-V0"
    assert first.title == "PROPOSED INITIAL PART 70 AIR OPERATING PERMIT"
    assert first.stage is Stage.PROPOSED
    assert first.published_on == date(2026, 12, 11)
    assert first.comment_deadline == date(2027, 1, 14)
    assert first.comment_url and first.comment_url.startswith("https://internet.deq.louisiana.gov")
    assert [d.title for d in first.documents] == [
        "Initial Title V Permit",
        "Public Notice",
        "Material Associated with Proposed Permit",
    ]
    assert first.source_url.endswith("?q=0520-00551-V0")


def test_every_air_row_has_required_fields(fixture_text):
    for name in ("page1", "page4"):
        page = parse_listing(fixture_text(f"louisiana/public-notices-{name}.html"))
        for notice in page.notices:
            assert notice.state == "LA"
            assert notice.facility_id and notice.permit_number
            assert notice.comment_deadline and notice.published_on
            assert notice.comment_deadline > notice.published_on


def test_issue_date_marks_final(fixture_text):
    html = fixture_text("louisiana/public-notices-page1.html")
    html = html.replace("<td>1/14/2027</td>\n                          <td>-</td>\n"
                        "                          <td>-</td>",
                        "<td>1/14/2027</td>\n                          <td>-</td>\n"
                        "                          <td>2/01/2027</td>", 1)  # fmt: skip
    notices = parse_listing(html).notices
    finals = [n for n in notices if n.stage is Stage.FINAL]
    assert finals
    assert finals[0].issued_on == date(2027, 2, 1)


def test_redesign_is_detected():
    with pytest.raises(PageStructureError):
        parse_listing("<html><body><p>New website!</p></body></html>")
    with pytest.raises(PageStructureError, match="missing columns"):
        parse_listing("<table class='pn-table'><thead><tr><th>Company</th></tr></thead></table>")


def page_n(html: str, n: int) -> str:
    """Make the page-4 snapshot look like page ``n`` of a 5-page listing."""
    html = html.replace('<li aria-current="true"><button data-value="4">',
                        '<li><button data-value="4">')  # fmt: skip
    return html.replace(f'<li><button data-value="{n}">',
                        f'<li aria-current="true"><button data-value="{n}">', 1)  # fmt: skip


@respx.mock
def test_scrape_follows_sliding_pagination(fixture_text):
    page1 = fixture_text("louisiana/public-notices-page1.html")
    page4 = fixture_text("louisiana/public-notices-page4.html")

    def respond(request):
        number = int(request.url.params.get("pn", "1"))
        return httpx.Response(200, text=page1 if number == 1 else page_n(page4, number))

    route = respx.get(LIST_URL).mock(side_effect=respond)
    with HttpClient(min_interval=0, retries=0) as http:
        notices = list(LouisianaLDEQ(http).scrape())
    # page 1 shows pages 1-4, page 4 reveals page 5, page 5 is the last.
    assert [int(c.request.url.params["pn"]) for c in route.calls] == [1, 2, 3, 4, 5]
    assert len({n.source_id for n in notices}) == len(notices) == 8


@respx.mock
def test_scrape_stops_when_site_clamps_page(fixture_text):
    page1 = fixture_text("louisiana/public-notices-page1.html")
    route = respx.get(LIST_URL).mock(return_value=httpx.Response(200, text=page1))
    with HttpClient(min_interval=0, retries=0) as http:
        notices = list(LouisianaLDEQ(http).scrape())
    assert route.call_count == 2  # page 2 came back as page 1, so stop
    assert len(notices) == 4
