"""Integration tests against a real PostGIS database.

Run with ``PERMITNEAR_TEST_DATABASE_URL=postgresql://.../permitnear_test pytest -m db``.
The schema in that database is dropped and recreated.
"""

from __future__ import annotations

import os
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import psycopg
import pytest

from permitnear.alerts.matcher import queue_alerts
from permitnear.alerts.send import MAX_ATTEMPTS, deliver_pending
from permitnear.config import Settings
from permitnear.db.migrate import migrate
from permitnear.ingest import ingest, notice_slug
from permitnear.loaders import parse_population, parse_schools
from permitnear.models import PollutantAmount, RawNotice, Stage

URL = os.environ.get("PERMITNEAR_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.db,
    pytest.mark.skipif(not URL, reason="PERMITNEAR_TEST_DATABASE_URL is not set"),
]
TODAY = date(2026, 12, 16)
SETTINGS = Settings(site_url="https://permitnear.example")
GYPSUM = (41.654706, -87.470092)  # 301 Riley Road, East Chicago, IN
TABLES = (
    "outbox, alerts, watch_areas, subscribers, notice_events, notices, facilities, sites, "
    "population_points, scraper_runs, geocode_cache"
)


@pytest.fixture(scope="module")
def schema():
    assert URL
    with psycopg.connect(URL, autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")
    with psycopg.connect(URL) as conn:
        assert migrate(conn) == ["0001_init"]
        assert migrate(conn) == []  # idempotent
    return URL


@pytest.fixture
def conn(schema):
    with psycopg.connect(schema) as connection:
        connection.execute(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE")
        connection.commit()
        yield connection


def notice(**overrides: Any) -> RawNotice:
    base: dict[str, Any] = {
        "source": "in-idem",
        "source_id": "089-50680-00333:notice_20270114_air_50680pn-cm",
        "state": "IN",
        "agency": "Indiana Department of Environmental Management",
        "facility_name": "United States Gypsum Company",
        "facility_id": "089-00333",
        "title": "Significant Modification to a Part 70 Operating Permit",
        "source_url": "https://www.in.gov/idem/files/notice_20270114_air_50680pn-cm.pdf",
        "permit_number": "089-50680-00333",
        "county": "Lake",
        "county_fips": "18089",
        "address": "301 Riley Road, East Chicago, Indiana 46312",
        "latitude": GYPSUM[0],
        "longitude": GYPSUM[1],
        "published_on": date(2026, 12, 15),
        "comment_start": date(2026, 12, 15),
        "comment_deadline": date(2027, 1, 14),
        "comment_email": "reviewer@idem.IN.gov",
        "pollutants": [PollutantAmount("NOX")],
    }
    base.update(overrides)
    return RawNotice(**base)


def subscribe(
    conn: psycopg.Connection,
    *,
    channel: str = "email",
    address: str = "neighbor@example.org",
    locale: str = "en",
    confirmed: bool = True,
    center: tuple[float, float] | None = (41.6487, -87.4610),  # ~0.6 mi from the plant
    radius_m: int = 1609,
    polygon: str | None = None,
    counties: list[str] | None = None,
) -> str:
    row = conn.execute(
        "INSERT INTO subscribers (channel, address, locale, token, confirmed_at) "
        "VALUES (%s, %s, %s, md5(random()::text), CASE WHEN %s THEN now() END) RETURNING id",
        (channel, address, locale, confirmed),
    ).fetchone()
    assert row
    if polygon:
        conn.execute(
            "INSERT INTO watch_areas (subscriber_id, label, kind, area, county_fips, "
            "confirmed_at) VALUES (%s, 'My block', 'polygon', ST_GeogFromText(%s), %s, "
            "CASE WHEN %s THEN now() END)",
            (row[0], polygon, counties or [], confirmed),
        )
    elif center:
        conn.execute(
            "INSERT INTO watch_areas (subscriber_id, label, kind, center, radius_m, area, "
            "county_fips, confirmed_at) VALUES (%s, 'Home', 'radius', "
            "ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s, "
            "ST_Buffer(ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s), %s, "
            "CASE WHEN %s THEN now() END)",
            (row[0], center[1], center[0], radius_m, center[1], center[0], radius_m,
             counties or [], confirmed),
        )  # fmt: skip
    conn.commit()
    return str(row[0])


def outbox(conn: psycopg.Connection) -> list[tuple[Any, ...]]:
    return conn.execute(
        "SELECT channel, recipient, subject, body_text, body_html FROM outbox ORDER BY id"
    ).fetchall()


# -- schema & ingest -----------------------------------------------------------


def test_counties_are_loaded(conn):
    count = conn.execute("SELECT count(*) FROM counties").fetchone()[0]
    assert count > 3000
    name = conn.execute("SELECT name FROM counties WHERE fips = '22019'").fetchone()[0]
    assert name == "Calcasieu Parish"


def test_ingest_creates_located_notice_with_explainer(conn):
    result = ingest(conn, [notice()], source="in-idem", geocoder=None)
    conn.commit()
    assert (result.seen, result.new, result.located) == (1, 1, 1)
    row = conn.execute(
        "SELECT n.slug, n.permit_kind, n.action, n.plain->'en'->>'headline', "
        "n.plain->'es'->>'headline', f.location_precision, f.county_fips "
        "FROM notices n JOIN facilities f ON f.id = n.facility_id"
    ).fetchone()
    assert row[0] == notice_slug(notice())
    assert row[0].startswith("in-united-states-gypsum-company-")
    assert row[1:3] == ("title_v", "modification")
    assert row[3] == "United States Gypsum Company wants to change its air permit"
    assert row[4] == "United States Gypsum Company quiere cambiar su permiso de aire"
    assert row[5:] == ("exact", "18089")
    events = conn.execute("SELECT kind FROM notice_events").fetchall()
    assert events == [("published",)]


def test_reingest_is_a_no_op_until_something_changes(conn):
    ingest(conn, [notice()], source="in-idem", geocoder=None)
    again = ingest(conn, [notice()], source="in-idem", geocoder=None)
    assert (again.new, again.updated) == (0, 0)
    moved = ingest(
        conn,
        [notice(comment_deadline=date(2027, 1, 28), hearing_on=date(2027, 1, 20))],
        source="in-idem",
        geocoder=None,
    )
    assert (moved.new, moved.updated) == (0, 1)
    kinds = [r[0] for r in conn.execute("SELECT kind FROM notice_events ORDER BY id")]
    assert kinds == ["published", "deadline_changed", "hearing"]


def test_county_fallback_without_geocoder(conn):
    ingest(
        conn,
        [notice(latitude=None, longitude=None, address=None)],
        source="in-idem",
        geocoder=None,
    )
    precision, source = conn.execute(
        "SELECT location_precision, location_source FROM facilities"
    ).fetchone()
    assert (precision, source) == ("county", "county")


def test_county_name_lookup(conn):
    ingest(
        conn,
        [notice(source="co-cdphe", state="CO", county="Adams", county_fips=None,
                facility_id=None, latitude=None, longitude=None, address=None)],
        source="co-cdphe",
        geocoder=None,
    )  # fmt: skip
    assert conn.execute("SELECT county_fips FROM facilities").fetchone()[0] == "08001"


def test_final_decision_is_recorded(conn):
    ingest(conn, [notice()], source="in-idem", geocoder=None)
    ingest(
        conn,
        [notice(stage=Stage.FINAL, issued_on=date(2027, 2, 2))],
        source="in-idem",
        geocoder=None,
    )
    decision = conn.execute("SELECT decision, stage FROM notices").fetchone()
    assert decision == ("issued", "final")
    assert ("final",) in conn.execute("SELECT kind FROM notice_events").fetchall()


# -- alerts ----------------------------------------------------------------------


def test_new_notice_alert_is_sent_once(conn):
    ingest(conn, [notice()], source="in-idem", geocoder=None)
    subscribe(conn)
    result = queue_alerts(conn, SETTINGS, TODAY)
    conn.commit()
    assert result.new == 1
    [(channel, recipient, subject, text, html)] = outbox(conn)
    assert (channel, recipient) == ("email", "neighbor@example.org")
    assert subject == "Air permit near you: United States Gypsum Company (comments due Jan 14)"
    assert "About 0.6 miles from Home." in text
    assert "Nitrogen oxides" in text
    assert "https://permitnear.example/permits/in-united-states-gypsum-company-" in text
    assert "https://permitnear.example/manage/" in text
    assert html and '<html lang="en">' in html
    assert queue_alerts(conn, SETTINGS, TODAY).total == 0  # idempotent


def test_spanish_sms_alert(conn):
    ingest(conn, [notice()], source="in-idem", geocoder=None)
    subscribe(conn, channel="sms", address="+15555550123", locale="es")
    queue_alerts(conn, SETTINGS, TODAY)
    [(channel, recipient, subject, text, html)] = outbox(conn)
    assert (channel, recipient, subject, html) == ("sms", "+15555550123", None, None)
    assert text.startswith("Permitnear: United States Gypsum Company (a unas 0.6 millas de Home)")
    assert "Comentarios hasta el 14 de enero" in text
    assert "/es/permits/" in text
    assert text.endswith("Responda STOP para cancelar.")
    assert len(text) <= 320


def test_far_away_and_unconfirmed_subscribers_get_nothing(conn):
    ingest(conn, [notice()], source="in-idem", geocoder=None)
    subscribe(conn, address="far@example.org", center=(39.7684, -86.1581))  # Indianapolis
    subscribe(conn, address="pending@example.org", confirmed=False)
    assert queue_alerts(conn, SETTINGS, TODAY).total == 0


def test_drawn_polygon_matches(conn):
    ingest(conn, [notice()], source="in-idem", geocoder=None)
    lat, lon = GYPSUM
    square = (
        f"POLYGON(({lon - 0.01} {lat - 0.01}, {lon + 0.01} {lat - 0.01}, "
        f"{lon + 0.01} {lat + 0.01}, {lon - 0.01} {lat + 0.01}, {lon - 0.01} {lat - 0.01}))"
    )
    subscribe(conn, polygon=square, center=None)
    assert queue_alerts(conn, SETTINGS, TODAY).new == 1


def test_county_level_notice_matches_by_county(conn):
    ingest(
        conn,
        [notice(latitude=None, longitude=None, address=None)],
        source="in-idem",
        geocoder=None,
    )
    subscribe(conn, address="lake@example.org", counties=["18089"], center=(41.5, -87.3))
    subscribe(conn, address="porter@example.org", counties=["18127"], center=(41.5, -87.1))
    queue_alerts(conn, SETTINGS, TODAY)
    rows = outbox(conn)
    assert [r[1] for r in rows] == ["lake@example.org"]
    assert "In Lake County." in rows[0][3]


def test_closed_comment_periods_are_not_announced(conn):
    ingest(conn, [notice(comment_deadline=TODAY - timedelta(days=1))], source="in-idem",
           geocoder=None)  # fmt: skip
    subscribe(conn)
    assert queue_alerts(conn, SETTINGS, TODAY).total == 0


def test_digest_for_several_notices(conn):
    second = notice(
        source_id="089-49986-00360:notice_20270107_air_49986pn-cm",
        facility_name="RJR Drying, Inc",
        facility_id="089-00360",
        permit_number="089-49986-00360",
        latitude=GYPSUM[0] + 0.004,
        longitude=GYPSUM[1],
    )
    ingest(conn, [notice(), second], source="in-idem", geocoder=None)
    subscribe(conn)
    assert queue_alerts(conn, SETTINGS, TODAY).new == 2
    [(_, _, subject, text, _)] = outbox(conn)
    assert subject == "2 air permits proposed near you"
    assert "RJR Drying" in text
    assert "United States Gypsum" in text


def test_reminder_hearing_and_decision_follow_ups(conn):
    ingest(conn, [notice()], source="in-idem", geocoder=None)
    subscribe(conn)
    queue_alerts(conn, SETTINGS, TODAY)
    conn.execute("UPDATE alerts SET created_at = now() - interval '10 days'")

    # a hearing is announced later
    ingest(conn, [notice(hearing_on=date(2027, 1, 7), stage=Stage.HEARING)],
           source="in-idem", geocoder=None)  # fmt: skip
    assert queue_alerts(conn, SETTINGS, TODAY).hearing == 1

    # five days before the deadline
    assert queue_alerts(conn, SETTINGS, date(2027, 1, 9)).reminder == 1
    assert queue_alerts(conn, SETTINGS, date(2027, 1, 10)).reminder == 0

    # the agency issues the permit
    ingest(conn, [notice(stage=Stage.FINAL, issued_on=date(2027, 2, 2))],
           source="in-idem", geocoder=None)  # fmt: skip
    assert queue_alerts(conn, SETTINGS, date(2027, 2, 3)).decision == 1
    subjects = [r[2] for r in outbox(conn)]
    assert subjects[1] == "Public hearing set for United States Gypsum Company on Jan 7"
    assert subjects[2] == "5 days left to comment on United States Gypsum Company"
    assert subjects[3] == "Decision made on the air permit for United States Gypsum Company"


def test_unconfirmed_area_of_confirmed_subscriber_is_ignored(conn):
    ingest(conn, [notice()], source="in-idem", geocoder=None)
    sid = subscribe(conn)
    conn.execute("UPDATE watch_areas SET confirmed_at = NULL WHERE subscriber_id = %s", (sid,))
    assert queue_alerts(conn, SETTINGS, TODAY).total == 0


def test_unsubscribed_get_nothing(conn):
    ingest(conn, [notice()], source="in-idem", geocoder=None)
    sid = subscribe(conn)
    conn.execute("UPDATE subscribers SET unsubscribed_at = now() WHERE id = %s", (sid,))
    assert queue_alerts(conn, SETTINGS, TODAY).total == 0


# -- delivery --------------------------------------------------------------------


class FakeSender:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[dict[str, Any]] = []

    def send(self, row: dict[str, Any]) -> None:
        if self.fail:
            raise RuntimeError("smtp down")
        self.sent.append(row)


def test_deliver_and_retry(conn):
    conn.execute(
        "INSERT INTO outbox (channel, recipient, subject, body_text) VALUES "
        "('email', 'a@example.org', 'Hi', 'Hello'), ('sms', '+15555550123', NULL, 'Hi')"
    )
    conn.commit()
    email, sms = FakeSender(), FakeSender(fail=True)
    assert deliver_pending(conn, {"email": email, "sms": sms}) == (1, 1)
    assert [r["recipient"] for r in email.sent] == ["a@example.org"]
    status = conn.execute(
        "SELECT channel, status, attempts, send_after > now() FROM outbox ORDER BY id"
    ).fetchall()
    assert status == [("email", "sent", 1, False), ("sms", "pending", 1, True)]

    conn.execute("UPDATE outbox SET attempts = %s, send_after = now() WHERE channel = 'sms'",
                 (MAX_ATTEMPTS - 1,))  # fmt: skip
    conn.commit()
    deliver_pending(conn, {"email": email, "sms": sms})
    assert conn.execute("SELECT status FROM outbox WHERE channel = 'sms'").fetchone() == ("failed",)


def test_outbox_insert_notifies(conn, schema):
    with psycopg.connect(schema, autocommit=True) as listener:
        listener.execute("LISTEN outbox")
        conn.execute("INSERT INTO outbox (channel, recipient, body_text) VALUES ('sms', 'x', 'y')")
        conn.commit()
        notes = list(listener.notifies(timeout=2, stop_after=1))
    assert notes
    assert notes[0].channel == "outbox"


# -- reference data --------------------------------------------------------------

NCES_SAMPLE = (
    "180327000656|1803270|Carrie Gosch Elementary School|18|455 E 148th St|East Chicago|IN|"
    "46312|18|18089|Lake County|21|41.636010|-87.451760|16980|Chicago|1|176|Chicago|1801|"
    "18002|18001|2025-2026\r\n"
    "220027000221|2200270|Sulphur High School|22|100 Sycamore St|Sulphur|LA|70663|22|"
    "22019|Calcasieu Parish|32|30.234|-93.377|29340|Lake Charles|1|||0103|22034|22025|2025-2026\r\n"
)


def test_parse_nces_schools():
    rows = list(parse_schools(NCES_SAMPLE, {"IN"}))
    assert len(rows) == 1
    assert rows[0]["name"] == "Carrie Gosch Elementary School"
    assert rows[0]["source"] == "nces"
    assert rows[0]["source_id"] == "180327000656"
    assert rows[0]["latitude"] == pytest.approx(41.63601)


def test_parse_csv_sites():
    rows = list(
        parse_schools("name,latitude,longitude,kind\nLittle Sprouts,41.6,-87.4,childcare\n")
    )
    assert rows[0]["kind"] == "childcare"
    assert rows[0]["source"] == "csv"


def test_parse_population():
    text = (
        "﻿STATEFP,COUNTYFP,TRACTCE,BLKGRPCE,POPULATION,LATITUDE,LONGITUDE\n"
        "18,089,030100,1,812,+41.636,-087.455\n"
    )
    assert list(parse_population(text.lstrip("﻿"))) == [("180890301001", 812, 41.636, -87.455)]


def test_load_sites_and_population(conn, tmp_path):
    from permitnear.loaders import load_population, load_schools

    (tmp_path / "schools.txt").write_text(NCES_SAMPLE)
    (tmp_path / "pop.txt").write_text(
        "STATEFP,COUNTYFP,TRACTCE,BLKGRPCE,POPULATION,LATITUDE,LONGITUDE\n"
        "18,089,030100,1,812,+41.650,-087.468\n18,089,030100,2,500,+41.900,-087.900\n"
    )
    assert load_schools(conn, str(tmp_path / "schools.txt")) == 2
    assert load_population(conn, str(tmp_path / "pop.txt")) == 2
    near = conn.execute(
        "SELECT (SELECT count(*) FROM sites WHERE ST_DWithin(location, p, 1609.344)), "
        "(SELECT sum(population) FROM population_points WHERE ST_DWithin(location, p, 1609.344)) "
        "FROM (SELECT ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography AS p) q",
        (GYPSUM[1], GYPSUM[0]),
    ).fetchone()
    assert near == (0, 812)


def test_replace_keeps_dataclass_semantics():
    assert replace(notice(), stage=Stage.FINAL).stage is Stage.FINAL


def test_cli_end_to_end(conn, schema, tmp_path, monkeypatch, capsys):
    """import -> export -> alerts -> send, through the command line."""
    import json

    from permitnear import cli

    monkeypatch.setenv("DATABASE_URL", schema)
    monkeypatch.setenv("PUBLIC_SITE_URL", "https://permitnear.example")
    assert cli.main(["migrate"]) == 0
    source = tmp_path / "notices.json"
    # cli alerts uses today's date, so keep the comment period open whenever this runs
    upcoming = notice(comment_deadline=date.today() + timedelta(days=20))
    source.write_text(json.dumps([upcoming.to_dict()]))
    assert cli.main(["import", str(source)]) == 0
    exported = tmp_path / "export.json"
    assert cli.main(["export", "-o", str(exported)]) == 0
    data = json.loads(exported.read_text())
    assert data[0]["latitude"] == pytest.approx(GYPSUM[0])
    subscribe(conn)
    assert cli.main(["alerts"]) == 0
    assert cli.main(["send"]) == 0
    out = capsys.readouterr().out
    assert "queued alerts: 1 new" in out
    assert "sent 1, failed 0" in out
    slug = notice_slug(upcoming)
    assert cli.main(["locate", slug, "41.0", "-87.0"]) == 0
    assert conn.execute("SELECT location_source FROM facilities").fetchone() == ("manual",)
