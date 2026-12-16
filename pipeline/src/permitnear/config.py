"""Settings, read from environment variables (see ``.env.example``)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _bool(name: str, default: bool) -> bool:
    value = _env(name)
    return default if not value else value.lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str = field(default_factory=lambda: _env("DATABASE_URL"))
    site_url: str = field(
        default_factory=lambda: _env("PUBLIC_SITE_URL", "http://localhost:3000").rstrip("/")
    )
    email_backend: str = field(default_factory=lambda: _env("EMAIL_BACKEND", "console"))
    email_from: str = field(
        default_factory=lambda: _env("EMAIL_FROM", "Permitnear <alerts@localhost>")
    )
    smtp_host: str = field(default_factory=lambda: _env("SMTP_HOST"))
    smtp_port: int = field(default_factory=lambda: int(_env("SMTP_PORT", "587")))
    smtp_username: str = field(default_factory=lambda: _env("SMTP_USERNAME"))
    smtp_password: str = field(default_factory=lambda: _env("SMTP_PASSWORD"))
    smtp_starttls: bool = field(default_factory=lambda: _bool("SMTP_STARTTLS", True))
    sms_backend: str = field(default_factory=lambda: _env("SMS_BACKEND", "console"))
    twilio_account_sid: str = field(default_factory=lambda: _env("TWILIO_ACCOUNT_SID"))
    twilio_auth_token: str = field(default_factory=lambda: _env("TWILIO_AUTH_TOKEN"))
    twilio_from: str = field(default_factory=lambda: _env("TWILIO_FROM"))
    twilio_messaging_service_sid: str = field(
        default_factory=lambda: _env("TWILIO_MESSAGING_SERVICE_SID")
    )
    census_geocoder_url: str = field(
        default_factory=lambda: _env(
            "CENSUS_GEOCODER_URL", "https://geocoding.geo.census.gov/geocoder"
        ).rstrip("/")
    )
    nominatim_url: str = field(
        default_factory=lambda: _env("NOMINATIM_URL", "https://nominatim.openstreetmap.org")
    )
    frs_url: str = field(
        default_factory=lambda: _env(
            "FRS_URL",
            "https://frs-public.epa.gov/ords/frs_public2/frs_rest_services.get_facilities",
        )
    )
    reminder_days: int = field(default_factory=lambda: int(_env("REMINDER_DAYS", "5")))

    def require_database(self) -> str:
        if not self.database_url:
            raise SystemExit("DATABASE_URL is not set (see .env.example)")
        return self.database_url
