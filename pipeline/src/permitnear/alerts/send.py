"""Deliver queued messages from the ``outbox`` table.

Backends:

* ``console``: log the message (default; for development),
* ``smtp``: any SMTP server (Amazon SES, Postmark, Mailgun, your own),
* ``twilio``: SMS through the Twilio REST API.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Any, Protocol

import httpx
import psycopg
from psycopg.rows import dict_row

from permitnear.config import Settings

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 6


class Sender(Protocol):
    def send(self, row: dict[str, Any]) -> None: ...


class ConsoleSender:
    def send(self, row: dict[str, Any]) -> None:
        log.info(
            "[%s to %s] %s\n%s",
            row["channel"],
            row["recipient"],
            row.get("subject") or "",
            row["body_text"],
        )


class SmtpSender:
    def __init__(self, settings: Settings) -> None:
        if not settings.smtp_host:
            raise SystemExit("EMAIL_BACKEND=smtp needs SMTP_HOST")
        self.settings = settings

    def send(self, row: dict[str, Any]) -> None:
        s = self.settings
        msg = EmailMessage()
        msg["From"] = s.email_from
        msg["To"] = row["recipient"]
        msg["Subject"] = row["subject"] or "Permitnear"
        msg["Date"] = formatdate(localtime=False)
        msg["Message-ID"] = make_msgid(domain=s.email_from.rsplit("@", 1)[-1].strip("> "))
        token = (row.get("headers") or {}).get("token")
        if token:
            # RFC 8058 one-click unsubscribe, honoured by Gmail and Yahoo.
            msg["List-Unsubscribe"] = f"<{s.site_url}/api/unsubscribe/{token}>"
            msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
        msg.set_content(row["body_text"])
        if row.get("body_html"):
            msg.add_alternative(row["body_html"], subtype="html")
        context = ssl.create_default_context()
        if s.smtp_port == 465:
            with smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, context=context, timeout=30) as smtp:
                self._login_and_send(smtp, msg)
        else:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=30) as smtp:
                if s.smtp_starttls:
                    smtp.starttls(context=context)
                self._login_and_send(smtp, msg)

    def _login_and_send(self, smtp: smtplib.SMTP, msg: EmailMessage) -> None:
        if self.settings.smtp_username:
            smtp.login(self.settings.smtp_username, self.settings.smtp_password)
        smtp.send_message(msg)


class TwilioSender:
    API = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        if not settings.twilio_account_sid or not settings.twilio_auth_token:
            raise SystemExit("SMS_BACKEND=twilio needs TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN")
        if not (settings.twilio_from or settings.twilio_messaging_service_sid):
            raise SystemExit("SMS_BACKEND=twilio needs TWILIO_FROM or TWILIO_MESSAGING_SERVICE_SID")
        self.settings = settings
        self.client = client or httpx.Client(timeout=30)

    def send(self, row: dict[str, Any]) -> None:
        s = self.settings
        data = {"To": row["recipient"], "Body": row["body_text"]}
        if s.twilio_messaging_service_sid:
            data["MessagingServiceSid"] = s.twilio_messaging_service_sid
        else:
            data["From"] = s.twilio_from
        response = self.client.post(
            self.API.format(sid=s.twilio_account_sid),
            data=data,
            auth=(s.twilio_account_sid, s.twilio_auth_token),
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Twilio HTTP {response.status_code}: {response.text[:300]}")


def senders_from(settings: Settings) -> dict[str, Sender]:
    email: Sender = SmtpSender(settings) if settings.email_backend == "smtp" else ConsoleSender()
    sms: Sender = TwilioSender(settings) if settings.sms_backend == "twilio" else ConsoleSender()
    return {"email": email, "sms": sms}


def deliver_pending(
    conn: psycopg.Connection, senders: dict[str, Sender], *, limit: int = 100
) -> tuple[int, int]:
    """Send up to ``limit`` due messages. Returns ``(sent, failed)``.

    Rows are locked with ``SKIP LOCKED`` so several workers can run at once.
    Failures retry with exponential backoff and give up after six attempts.
    """
    sent = failed = 0
    with conn.transaction():
        rows = (
            conn.cursor(row_factory=dict_row)
            .execute(
                "SELECT * FROM outbox WHERE status = 'pending' AND send_after <= now() "
                "ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED",
                (limit,),
            )
            .fetchall()
        )
        for row in rows:
            try:
                senders[row["channel"]].send(row)
            except Exception as exc:
                attempts = row["attempts"] + 1
                status = "failed" if attempts >= MAX_ATTEMPTS else "pending"
                log.warning("send %s #%s failed (%s): %s", row["channel"], row["id"], attempts, exc)
                conn.execute(
                    "UPDATE outbox SET attempts = %s, status = %s, last_error = %s, "
                    "send_after = now() + make_interval(mins => %s) WHERE id = %s",
                    (attempts, status, str(exc)[:1000], 2**attempts, row["id"]),
                )
                failed += 1
            else:
                conn.execute(
                    "UPDATE outbox SET status = 'sent', sent_at = now(), "
                    "attempts = attempts + 1 WHERE id = %s",
                    (row["id"],),
                )
                sent += 1
    return sent, failed
