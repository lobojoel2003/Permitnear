"""Classify a notice's permit type and requested action from agency wording."""

from __future__ import annotations

import re
from dataclasses import dataclass

from permitnear.models import Action, PermitKind, RawNotice

_KIND_RULES: tuple[tuple[PermitKind, re.Pattern[str]], ...] = (
    (PermitKind.TITLE_V, re.compile(r"\bpart\s*70\b|\btitle\s*v\b|\btitle\s*5\b", re.I)),
    (
        PermitKind.PSD,
        re.compile(
            r"\bPSD\b|prevention of significant deterioration|nonattainment new source", re.I
        ),
    ),
    (
        PermitKind.STATE_OPERATING,
        re.compile(r"\bFESOP\b|federally enforceable state operating", re.I),
    ),
    (PermitKind.MINOR, re.compile(r"\bMSOP\b|minor source", re.I)),
    (PermitKind.GENERAL, re.compile(r"general permit", re.I)),
    (PermitKind.REGISTRATION, re.compile(r"\bregistration\b", re.I)),
    (PermitKind.CONSTRUCTION, re.compile(r"\bconstruction\b|new source review", re.I)),
)

_RENEW = re.compile(r"\brenew(al|ing|ed)?\b|\bre-?issu", re.I)
_MODIFY = re.compile(r"\bmodif|\brevis|\bamend|\bchange", re.I)
_NEW = re.compile(r"\binitial\b|\bnew source\b|\bconstruct\b|\bnew (plant|facility)\b", re.I)


@dataclass(frozen=True, slots=True)
class Classification:
    kind: PermitKind
    action: Action


def classify(notice: RawNotice) -> Classification:
    """Use the subject first, then the longer description as a fallback."""
    subject = notice.title or ""
    text = f"{subject} {notice.description or ''}"

    kind = PermitKind.AIR_PERMIT
    for candidate, pattern in _KIND_RULES:
        if pattern.search(subject):
            kind = candidate
            break
    else:
        for candidate, pattern in _KIND_RULES:
            if pattern.search(text):
                kind = candidate
                break

    action = _action(subject) or _action(text) or Action.OTHER
    return Classification(kind=kind, action=action)


def _action(text: str) -> Action | None:
    renew = bool(_RENEW.search(text))
    modify = bool(_MODIFY.search(text))
    if renew and modify:
        return Action.RENEWAL_MODIFICATION
    if renew:
        return Action.RENEWAL
    if _NEW.search(text):
        return Action.NEW
    if modify:
        return Action.MODIFICATION
    return None
