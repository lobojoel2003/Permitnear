"""Permitnear: alerts for air permits proposed near you.

This package holds the state scraper plugins, the plain-language engine,
geocoding, the PostGIS ingest pipeline and the email/SMS alert worker.
"""

from __future__ import annotations

import os

__version__ = "0.1.0"


def build_number() -> str:
    """Return the CI build number baked into release artifacts, or ``"dev"``."""
    return os.environ.get("PERMITNEAR_BUILD", "dev")


def version_string() -> str:
    """Return ``"0.1.0+build.42"`` style version for logs, the CLI and the health check."""
    build = build_number()
    return __version__ if build == "dev" else f"{__version__}+build.{build}"
