import httpx
import pytest
import respx

from permitnear import version_string
from permitnear.http import FetchError, HttpClient
from permitnear.models import RawNotice
from permitnear.scrapers import BUILTIN, registry
from permitnear.scrapers.base import Scraper, validate


def test_registry_has_builtins():
    found = registry()
    assert {"la-ldeq", "co-cdphe", "in-idem"} <= set(found)
    for cls in BUILTIN:
        assert issubclass(cls, Scraper)
        assert len(cls.state) == 2
        assert cls.list_url.startswith("https://")


def test_version_string(monkeypatch):
    monkeypatch.delenv("PERMITNEAR_BUILD", raising=False)
    assert version_string().count(".") == 2
    monkeypatch.setenv("PERMITNEAR_BUILD", "42")
    assert version_string().endswith("+build.42")


@respx.mock
def test_retries_transient_errors():
    route = respx.get("https://agency.example/list").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, text="ok")]
    )
    with HttpClient(min_interval=0, retries=2) as http:
        http_sleep = pytest.MonkeyPatch()
        http_sleep.setattr("permitnear.http.time.sleep", lambda s: None)
        assert http.get_text("https://agency.example/list") == "ok"
        http_sleep.undo()
    assert route.call_count == 2


@respx.mock
def test_does_not_retry_404(monkeypatch):
    monkeypatch.setattr("permitnear.http.time.sleep", lambda s: None)
    route = respx.get("https://agency.example/gone").mock(return_value=httpx.Response(404))
    with HttpClient(min_interval=0, retries=3) as http, pytest.raises(FetchError):
        http.get("https://agency.example/gone")
    assert route.call_count == 1


@respx.mock
def test_pdf_requires_pdf_bytes(monkeypatch):
    respx.get("https://agency.example/x.pdf").mock(return_value=httpx.Response(200, text="<html>"))
    with HttpClient(min_interval=0, retries=0) as http, pytest.raises(FetchError):
        http.get_pdf_text("https://agency.example/x.pdf")


def test_validate_flags_suspicious_rows():
    good = RawNotice("x", "1", "LA", "A", "Plant", "T", "https://a")
    dup = RawNotice("x", "1", "LA", "A", "Plant", "T", "relative/url")
    problems = list(validate([good, dup]))
    assert any("duplicate" in p for p in problems)
    assert any("not absolute" in p for p in problems)
