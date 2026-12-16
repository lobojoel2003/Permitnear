import json
import smtplib
from typing import Any, ClassVar

import httpx
import pytest
import respx

from permitnear import cli
from permitnear.alerts.send import ConsoleSender, SmtpSender, TwilioSender, senders_from
from permitnear.config import Settings
from permitnear.geo.geocode import Geocoder, parse_census, parse_frs
from permitnear.http import HttpClient
from permitnear.scrapers.base import CheckReport
from permitnear.scrapers.colorado import LIST_URL as CO_URL
from permitnear.scrapers.colorado import ColoradoCDPHE

CENSUS = {
    "result": {
        "addressMatches": [
            {
                "matchedAddress": "301 RILEY RD, EAST CHICAGO, IN, 46312",
                "coordinates": {"x": -87.470091878052, "y": 41.654705978826},
                "addressComponents": {"city": "EAST CHICAGO", "zip": "46312"},
                "geographies": {"Counties": [{"GEOID": "18089", "NAME": "Lake County"}]},
            }
        ]
    }
}
FRS = {
    "Results": {
        "FRSFacility": [
            {
                "RegistryId": "110041921935",
                "FacilityName": "FIRESTONE POLYMERS LLC - LAKE CHARLES FACILITY",
                "LocationAddress": "1801 LA-108",
                "CityName": "SULPHUR",
                "CountyName": "CALCASIEU PARISH",
                "StateAbbr": "LA",
                "ZipCode": "70665",
                "FIPSCode": "22019",
                "Latitude83": "30.191065",
                "Longitude83": "-93.334069",
            }
        ]
    }
}


def test_parse_census():
    hit = parse_census(CENSUS)
    assert hit is not None
    assert (round(hit.latitude, 4), round(hit.longitude, 4)) == (41.6547, -87.4701)
    assert (hit.county_fips, hit.city, hit.zip_code, hit.precision) == (
        "18089",
        "East Chicago",
        "46312",
        "address",
    )
    assert parse_census({"result": {"addressMatches": []}}) is None


def test_parse_frs():
    hit = parse_frs(FRS)
    assert hit is not None
    assert (hit.precision, hit.source, hit.registry_id, hit.county_fips) == (
        "exact",
        "frs",
        "110041921935",
        "22019",
    )
    assert hit.city == "Sulphur"
    assert parse_frs({"Results": {"FRSFacility": []}}) is None


@respx.mock
def test_geocoder_calls_and_breaker():
    settings = Settings()
    census = respx.get(f"{settings.census_geocoder_url}/geographies/onelineaddress").mock(
        return_value=httpx.Response(200, json=CENSUS)
    )
    frs = respx.get(settings.frs_url).mock(return_value=httpx.Response(429))
    with HttpClient(min_interval=0, retries=0) as http:
        geocoder = Geocoder(http, settings)
        assert geocoder.census("301 Riley Road, East Chicago, IN") is not None
        assert census.calls[0].request.url.params["layers"] == "Counties"
        for ai in ("1", "2", "3", "4", "5"):
            assert geocoder.frs("LA-TEMPO", ai) is None
    assert frs.call_count == Geocoder.MAX_FAILURES  # then it stops asking


@respx.mock
def test_nominatim_and_frs_by_name():
    settings = Settings()
    respx.get(f"{settings.nominatim_url}/search").mock(
        return_value=httpx.Response(
            200, json=[{"lat": "39.7", "lon": "-104.9", "display_name": "X"}]
        )
    )
    respx.get(settings.frs_url).mock(return_value=httpx.Response(200, json=FRS))
    with HttpClient(min_interval=0, retries=0) as http:
        geocoder = Geocoder(http, settings)
        hit = geocoder.nominatim("O'Malley Avenue, Schriever SFB, CO")
        assert hit is not None
        assert hit.source == "nominatim"
        assert geocoder.frs_by_name("Firestone Polymers", "LA") is not None


@respx.mock
def test_twilio_sender():
    settings = Settings(
        sms_backend="twilio",
        twilio_account_sid="AC123",
        twilio_auth_token="secret",
        twilio_from="+15555550100",
    )
    route = respx.post("https://api.twilio.com/2010-04-01/Accounts/AC123/Messages.json").mock(
        return_value=httpx.Response(201, json={"sid": "SM1"})
    )
    TwilioSender(settings).send({"recipient": "+15555550123", "body_text": "Hello"})
    body = route.calls[0].request.content.decode()
    assert "To=%2B15555550123" in body
    assert "From=%2B15555550100" in body
    assert route.calls[0].request.headers["Authorization"].startswith("Basic ")

    route.mock(return_value=httpx.Response(400, text="bad number"))
    with pytest.raises(RuntimeError, match="Twilio HTTP 400"):
        TwilioSender(settings).send({"recipient": "+1", "body_text": "Hello"})


def test_twilio_needs_credentials():
    with pytest.raises(SystemExit):
        TwilioSender(Settings(sms_backend="twilio"))


class FakeSMTP:
    instances: ClassVar[list["FakeSMTP"]] = []

    def __init__(self, host: str, port: int, timeout: int) -> None:
        self.host, self.port = host, port
        self.messages: list[Any] = []
        self.tls = False
        self.login_args: tuple[str, str] | None = None
        FakeSMTP.instances.append(self)

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def starttls(self, context: object) -> None:
        self.tls = True

    def login(self, user: str, password: str) -> None:
        self.login_args = (user, password)

    def send_message(self, msg: Any) -> None:
        self.messages.append(msg)


def test_smtp_sender(monkeypatch):
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    settings = Settings(
        email_backend="smtp",
        smtp_host="smtp.example.org",
        smtp_username="user",
        smtp_password="pw",
        email_from="Permitnear <alerts@permitnear.example>",
        site_url="https://permitnear.example",
    )
    SmtpSender(settings).send(
        {
            "recipient": "neighbor@example.org",
            "subject": "Air permit near you",
            "body_text": "Hello",
            "body_html": "<p>Hello</p>",
            "headers": {"token": "abc"},
        }
    )
    smtp = FakeSMTP.instances[-1]
    assert smtp.tls
    assert smtp.login_args == ("user", "pw")
    msg = smtp.messages[0]
    assert msg["List-Unsubscribe"] == "<https://permitnear.example/api/unsubscribe/abc>"
    assert msg["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert msg.get_body(("html",)).get_content().strip() == "<p>Hello</p>"


def test_senders_default_to_console():
    senders = senders_from(Settings())
    assert isinstance(senders["email"], ConsoleSender)
    assert isinstance(senders["sms"], ConsoleSender)
    ConsoleSender().send({"channel": "sms", "recipient": "+1", "body_text": "hi"})


@respx.mock
def test_check_reports_redesigns(fixture_text):
    respx.get(CO_URL).mock(return_value=httpx.Response(200, text="<h2>New site</h2>"))
    with HttpClient(min_interval=0, retries=0) as http:
        report = ColoradoCDPHE(http).check()
    assert isinstance(report, CheckReport)
    assert not report.ok
    assert "page structure changed" in report.summary()

    respx.get(CO_URL).mock(
        return_value=httpx.Response(
            200, text=fixture_text("colorado/air-permit-public-notices.html")
        )
    )
    with HttpClient(min_interval=0, retries=0) as http:
        assert ColoradoCDPHE(http).check().ok


@respx.mock
def test_check_reports_blocked_sites():
    respx.get(CO_URL).mock(return_value=httpx.Response(403))
    with HttpClient(min_interval=0, retries=0) as http:
        report = ColoradoCDPHE(http).check()
    assert not report.ok
    assert "403" in report.summary()


def test_cli_version_and_scrapers(capsys):
    assert cli.main(["version"]) == 0
    assert cli.main(["scrapers"]) == 0
    out = capsys.readouterr().out
    assert "la-ldeq" in out
    assert "co-cdphe" in out


@respx.mock
def test_cli_scrape_json_and_check(fixture_text, capsys, tmp_path, monkeypatch):
    monkeypatch.setattr("permitnear.cli.HttpClient", lambda: HttpClient(min_interval=0, retries=0))
    respx.get(CO_URL).mock(
        return_value=httpx.Response(
            200, text=fixture_text("colorado/air-permit-public-notices.html")
        )
    )
    assert cli.main(["scrape", "co-cdphe", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data) == 17
    assert data[0]["state"] == "CO"
    report = tmp_path / "report.json"
    assert cli.main(["check", "co-cdphe", "--report", str(report)]) == 0
    assert json.loads(report.read_text())[0]["ok"] is True


def test_cli_rejects_unknown_scraper():
    with pytest.raises(SystemExit):
        cli.main(["scrape", "zz-nope"])


def test_cli_requires_database(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit, match="DATABASE_URL"):
        cli.main(["migrate"])


def test_parse_interval():
    assert cli._parse_interval("6h") == 21600
    assert cli._parse_interval("30m") == 1800
    assert cli._parse_interval("90") == 90
