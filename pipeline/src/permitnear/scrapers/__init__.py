"""Scraper plugin registry.

Built-in plugins and third-party packages register through the
``permitnear.scrapers`` entry-point group::

    [project.entry-points."permitnear.scrapers"]
    tx-tceq = "permitnear_texas:TexasTCEQ"
"""

from __future__ import annotations

from importlib.metadata import entry_points

from permitnear.scrapers.base import CheckReport, PageStructureError, Scraper
from permitnear.scrapers.colorado import ColoradoCDPHE
from permitnear.scrapers.indiana import IndianaIDEM
from permitnear.scrapers.louisiana import LouisianaLDEQ

BUILTIN: tuple[type[Scraper], ...] = (ColoradoCDPHE, IndianaIDEM, LouisianaLDEQ)

__all__ = ["BUILTIN", "CheckReport", "PageStructureError", "Scraper", "registry"]


def registry() -> dict[str, type[Scraper]]:
    """Return every installed scraper keyed by id, built-ins first."""
    found: dict[str, type[Scraper]] = {cls.id: cls for cls in BUILTIN}
    for ep in entry_points(group="permitnear.scrapers"):
        if ep.name in found:
            continue
        cls = ep.load()
        if isinstance(cls, type) and issubclass(cls, Scraper):
            found[cls.id] = cls
    return dict(sorted(found.items()))
