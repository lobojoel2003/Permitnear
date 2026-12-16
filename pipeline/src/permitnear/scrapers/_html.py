"""Small BeautifulSoup helpers shared by plugins."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag


def soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def text(node: Tag | None) -> str:
    """Visible text of ``node`` with whitespace collapsed."""
    if node is None:
        return ""
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()


def clean(value: str | None) -> str | None:
    """Collapse whitespace; map placeholders like "-" or "N/A" to ``None``."""
    if value is None:
        return None
    value = re.sub(r"\s+", " ", value).strip()
    return None if value in {"", "-", "–", "N/A", "NA", "n/a", "None"} else value


def attr(node: Tag | None, name: str) -> str | None:
    if node is None:
        return None
    value = node.get(name)
    if isinstance(value, list):
        return " ".join(value)
    return value
