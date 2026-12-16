"""Find who should hear about which notice, and queue the messages.

Every alert is recorded in ``alerts`` with a unique (subscriber, notice,
kind) key, so running this twice never sends twice.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from permitnear.alerts.render import Item, render
from permitnear.config import Settings
from permitnear.text.pollutants import lookup

log = logging.getLogger(__name__)

_ITEM_COLUMNS = """
    n.id AS notice_id, n.slug, n.facility_name, n.plain, n.pollutants, n.comment_deadline,
    n.hearing_on, n.hearing_details, n.decision, n.issued_on, n.stage,
    c.name AS county_name,
    s.id AS subscriber_id, s.channel, s.address, s.locale, s.token
"""

NEW_SQL = f"""
SELECT DISTINCT ON (n.id, s.id)
    {_ITEM_COLUMNS},
    COALESCE(w.label, '') AS label,
    CASE WHEN f.location_precision IN ('exact', 'address') THEN
        ST_Distance(COALESCE(w.center, ST_Centroid(w.area::geometry)::geography), f.location)
    END AS distance_m
FROM notices n
JOIN facilities f ON f.id = n.facility_id
LEFT JOIN counties c ON c.fips = f.county_fips
JOIN watch_areas w ON (
        (f.location_precision IN ('exact', 'address') AND ST_Intersects(w.area, f.location))
     OR (f.location_precision = 'county' AND f.county_fips = ANY (w.county_fips))
)
JOIN subscribers s ON s.id = w.subscriber_id
WHERE s.confirmed_at IS NOT NULL
  AND w.confirmed_at IS NOT NULL
  AND s.unsubscribed_at IS NULL
  AND n.stage <> 'final'
  AND (n.comment_deadline IS NULL OR n.comment_deadline >= %(today)s)
  AND NOT EXISTS (
      SELECT 1 FROM alerts a WHERE a.subscriber_id = s.id AND a.notice_id = n.id AND a.kind = 'new'
  )
ORDER BY n.id, s.id, distance_m NULLS LAST
"""

FOLLOW_UP_SQL = f"""
SELECT {_ITEM_COLUMNS}, a.distance_m, COALESCE(w.label, '') AS label
FROM alerts a
JOIN notices n ON n.id = a.notice_id
JOIN facilities f ON f.id = n.facility_id
LEFT JOIN counties c ON c.fips = f.county_fips
JOIN subscribers s ON s.id = a.subscriber_id
LEFT JOIN LATERAL (
    SELECT label FROM watch_areas
    WHERE subscriber_id = s.id AND confirmed_at IS NOT NULL ORDER BY created_at LIMIT 1
) w ON true
WHERE a.kind = 'new'
  AND s.confirmed_at IS NOT NULL
  AND s.unsubscribed_at IS NULL
  AND NOT EXISTS (
      SELECT 1 FROM alerts b
      WHERE b.subscriber_id = s.id AND b.notice_id = n.id AND b.kind = %(kind)s
  )
  AND {{condition}}
"""

CONDITIONS = {
    "reminder": "n.stage <> 'final' AND n.comment_deadline BETWEEN %(today)s "
    "AND %(today)s + %(days)s AND a.created_at < now() - interval '36 hours'",
    "hearing": "n.hearing_on >= %(today)s",
    "decision": "(n.stage = 'final' OR n.decision IS NOT NULL)",
}


@dataclass(slots=True)
class QueueResult:
    new: int = 0
    hearing: int = 0
    reminder: int = 0
    decision: int = 0

    @property
    def total(self) -> int:
        return self.new + self.hearing + self.reminder + self.decision


def _item(row: dict[str, Any]) -> Item:
    lang = row["locale"]
    plain = row["plain"].get(lang) or row["plain"]["en"]
    names = []
    for p in row["pollutants"]:
        info = lookup(p["code"])
        if info:
            names.append(info.name(lang))
    return Item(
        slug=row["slug"],
        facility_name=row["facility_name"],
        headline=plain["headline"],
        stage=plain["stage"],
        pollutants=names,
        deadline=row["comment_deadline"],
        hearing_on=row["hearing_on"],
        hearing_details=row["hearing_details"],
        distance_m=float(row["distance_m"]) if row["distance_m"] is not None else None,
        county=row["county_name"],
        decision=row["decision"],
        issued_on=row["issued_on"],
    )


def _default_label(lang: str) -> str:
    return "su zona" if lang == "es" else "your area"


def queue_alerts(conn: psycopg.Connection, settings: Settings, today: date) -> QueueResult:
    """Queue every alert that is due. Commit is left to the caller."""
    result = QueueResult()
    cur = conn.cursor(row_factory=dict_row)

    # New notices: one message per subscriber, listing every new nearby notice.
    by_subscriber: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for row in cur.execute(NEW_SQL, {"today": today}).fetchall():
        by_subscriber[row["subscriber_id"]].append(row)
    for rows in by_subscriber.values():
        rows.sort(key=lambda r: (r["distance_m"] is None, r["distance_m"] or 0))
        first = rows[0]
        label = first["label"] or _default_label(first["locale"])
        message = render(
            "new",
            [_item(r) for r in rows],
            lang=first["locale"],
            site=settings.site_url,
            token=first["token"],
            label=label,
            today=today,
        )
        _enqueue(conn, first, message)
        for r in rows:
            _record(conn, r, "new")
            if r["hearing_on"] and r["hearing_on"] >= today:
                _record(conn, r, "hearing")  # already mentioned in this message
        result.new += len(rows)

    for kind in ("hearing", "reminder", "decision"):
        sql = FOLLOW_UP_SQL.format(condition=CONDITIONS[kind])
        rows = cur.execute(
            sql, {"today": today, "days": settings.reminder_days, "kind": kind}
        ).fetchall()
        for row in rows:
            label = row["label"] or _default_label(row["locale"])
            message = render(
                kind,
                [_item(row)],
                lang=row["locale"],
                site=settings.site_url,
                token=row["token"],
                label=label,
                today=today,
            )
            _enqueue(conn, row, message)
            _record(conn, row, kind)
            setattr(result, kind, getattr(result, kind) + 1)
    return result


def _record(conn: psycopg.Connection, row: dict[str, Any], kind: str) -> None:
    distance = row.get("distance_m")
    conn.execute(
        "INSERT INTO alerts (subscriber_id, notice_id, kind, distance_m) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT DO NOTHING",
        (row["subscriber_id"], row["notice_id"], kind, round(distance) if distance else None),
    )


def _enqueue(conn: psycopg.Connection, row: dict[str, Any], message: Any) -> None:
    if row["channel"] == "sms":
        conn.execute(
            "INSERT INTO outbox (channel, recipient, body_text) VALUES ('sms', %s, %s)",
            (row["address"], message.sms),
        )
        return
    conn.execute(
        "INSERT INTO outbox (channel, recipient, subject, body_text, body_html, headers) "
        "VALUES ('email', %s, %s, %s, %s, %s)",
        (row["address"], message.subject, message.text, message.html,
         Jsonb({"token": row["token"]})),
    )  # fmt: skip
