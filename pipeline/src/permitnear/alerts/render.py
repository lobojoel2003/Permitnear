"""Render alert emails and text messages in English or Spanish."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from jinja2 import Environment, PackageLoader, select_autoescape

from permitnear.text.plain import MONTHS_EN, MONTHS_ES, format_date

_env = Environment(
    loader=PackageLoader("permitnear.alerts", "templates"),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)

METERS_PER_MILE = 1609.344


@dataclass(slots=True)
class Item:
    """One notice as shown in an alert."""

    slug: str
    facility_name: str
    headline: str
    stage: str
    pollutants: list[str]
    deadline: date | None
    hearing_on: date | None
    hearing_details: str | None
    distance_m: float | None
    county: str | None
    decision: str | None
    issued_on: date | None


@dataclass(slots=True)
class Message:
    subject: str
    text: str
    html: str | None
    sms: str


COPY: dict[str, dict[str, str]] = {
    "en": {
        "new_subject": "Air permit near you: {name}",
        "new_subject_due": "Air permit near you: {name} (comments due {due})",
        "digest_subject": "{count} air permits proposed near you",
        "hearing_subject": "Public hearing set for {name} on {when}",
        "reminder_subject": "{days} days left to comment on {name}",
        "reminder_subject_1": "Last day to comment on {name}",
        "decision_subject": "Decision made on the air permit for {name}",
        "away": "about {miles} miles from {label}",
        "in_county": "in {county}",
        "unknown_place": "near {label}",
        "intro_new": "A company near you has asked for an air pollution permit.",
        "intro_digest": "Companies near you have asked for air pollution permits.",
        "intro_hearing": "The agency set a public hearing. You can speak, or send comments.",
        "intro_reminder": "The comment period ends soon. Your comment becomes part of the record.",
        "intro_decision": "The agency made its decision. See what changed and how it answered "
        "comments.",
        "read_more": "Read the plain-language summary and draft a comment",
        "read_decision": "See the decision",
        "pollutants": "Pollutants named in the notice",
        "deadline": "Comments due",
        "hearing": "Public hearing",
        "footer": "You get these alerts because you signed up at Permitnear for {label}.",
        "manage": "Change or stop alerts",
        "sms_new": "Permitnear: {name} ({where}) wants an air permit. Comments due {due}. {url}",
        "sms_new_open": "Permitnear: {name} ({where}) wants an air permit. {url}",
        "sms_digest": "Permitnear: {count} air permits proposed near {label}. {url}",
        "sms_hearing": "Permitnear: public hearing on {name}'s air permit {when}. {url}",
        "sms_reminder": "Permitnear: {days} days left to comment on {name}'s air permit. {url}",
        "sms_reminder_1": "Permitnear: today is the last day to comment on {name}'s air permit. "
        "{url}",
        "sms_decision": "Permitnear: decision made on {name}'s air permit. {url}",
        "sms_stop": "Reply STOP to opt out.",
    },
    "es": {
        "new_subject": "Permiso de aire cerca de usted: {name}",
        "new_subject_due": "Permiso de aire cerca de usted: {name} (comentarios hasta el {due})",
        "digest_subject": "{count} permisos de aire propuestos cerca de usted",
        "hearing_subject": "Audiencia pública sobre {name} el {when}",
        "reminder_subject": "Quedan {days} días para comentar sobre {name}",
        "reminder_subject_1": "Hoy es el último día para comentar sobre {name}",
        "decision_subject": "Hay una decisión sobre el permiso de aire de {name}",
        "away": "a unas {miles} millas de {label}",
        "in_county": "en {county}",
        "unknown_place": "cerca de {label}",
        "intro_new": "Una empresa cerca de usted pidió un permiso de contaminación del aire.",
        "intro_digest": "Empresas cerca de usted pidieron permisos de contaminación del aire.",
        "intro_hearing": "La agencia fijó una audiencia pública. Usted puede hablar o mandar "
        "comentarios.",
        "intro_reminder": "El periodo de comentarios termina pronto. Su comentario forma parte "
        "del expediente.",
        "intro_decision": "La agencia tomó su decisión. Vea qué cambió y cómo respondió a los "
        "comentarios.",
        "read_more": "Lea el resumen en lenguaje sencillo y prepare un comentario",
        "read_decision": "Vea la decisión",
        "pollutants": "Contaminantes que nombra el aviso",
        "deadline": "Comentarios hasta",
        "hearing": "Audiencia pública",
        "footer": "Recibe estas alertas porque se inscribió en Permitnear para {label}.",
        "manage": "Cambiar o cancelar alertas",
        "sms_new": "Permitnear: {name} ({where}) pide un permiso de aire. Comentarios hasta "
        "el {due}. {url}",
        "sms_new_open": "Permitnear: {name} ({where}) pide un permiso de aire. {url}",
        "sms_digest": "Permitnear: {count} permisos de aire propuestos cerca de {label}. {url}",
        "sms_hearing": "Permitnear: audiencia pública sobre el permiso de {name} el {when}. {url}",
        "sms_reminder": "Permitnear: quedan {days} días para comentar sobre el permiso de "
        "{name}. {url}",
        "sms_reminder_1": "Permitnear: hoy es el último día para comentar sobre el permiso de "
        "{name}. {url}",
        "sms_decision": "Permitnear: hay una decisión sobre el permiso de {name}. {url}",
        "sms_stop": "Responda STOP para cancelar.",
    },
}


def short_date(value: date, lang: str) -> str:
    if lang == "es":
        return f"{value.day} de {MONTHS_ES[value.month - 1]}"
    return f"{MONTHS_EN[value.month - 1][:3]} {value.day}"


def notice_url(site: str, slug: str, lang: str) -> str:
    return f"{site}/es/permits/{slug}" if lang == "es" else f"{site}/permits/{slug}"


def where(item: Item, label: str, lang: str) -> str:
    copy = COPY[lang]
    if item.distance_m is not None:
        miles = item.distance_m / METERS_PER_MILE
        return copy["away"].format(miles=f"{max(miles, 0.1):.1f}", label=label)
    if item.county:
        return copy["in_county"].format(county=item.county)
    return copy["unknown_place"].format(label=label)


def _truncate(name: str, limit: int = 48) -> str:
    return name if len(name) <= limit else name[: limit - 1].rstrip() + "…"


def render(
    kind: str,
    items: list[Item],
    *,
    lang: str,
    site: str,
    token: str,
    label: str,
    today: date,
) -> Message:
    """Render one message about ``items`` (several only for ``kind == "new"``)."""
    copy = COPY[lang]
    manage_url = f"{site}/{'es/' if lang == 'es' else ''}manage/{token}"
    first = items[0]
    name = first.facility_name
    url = notice_url(site, first.slug, lang)
    sms_name = _truncate(name)

    if kind == "new" and len(items) > 1:
        subject = copy["digest_subject"].format(count=len(items))
        intro = copy["intro_digest"]
        sms = copy["sms_digest"].format(count=len(items), label=label, url=manage_url)
    elif kind == "new":
        due = short_date(first.deadline, lang) if first.deadline else None
        subject = (copy["new_subject_due"] if due else copy["new_subject"]).format(
            name=name, due=due
        )
        intro = copy["intro_new"]
        template = copy["sms_new"] if due else copy["sms_new_open"]
        sms = template.format(name=sms_name, where=where(first, label, lang), due=due, url=url)
    elif kind == "hearing":
        assert first.hearing_on is not None
        when = short_date(first.hearing_on, lang)
        subject = copy["hearing_subject"].format(name=name, when=when)
        intro = copy["intro_hearing"]
        sms = copy["sms_hearing"].format(name=sms_name, when=when, url=url)
    elif kind == "reminder":
        assert first.deadline is not None
        days = (first.deadline - today).days
        if days <= 0:
            subject = copy["reminder_subject_1"].format(name=name)
            sms = copy["sms_reminder_1"].format(name=sms_name, url=url)
        else:
            subject = copy["reminder_subject"].format(name=name, days=days)
            sms = copy["sms_reminder"].format(name=sms_name, days=days, url=url)
        intro = copy["intro_reminder"]
    elif kind == "decision":
        subject = copy["decision_subject"].format(name=name)
        intro = copy["intro_decision"]
        sms = copy["sms_decision"].format(name=sms_name, url=url)
    else:
        raise ValueError(f"unknown alert kind {kind!r}")

    context: dict[str, Any] = {
        "lang": lang,
        "copy": copy,
        "subject": subject,
        "intro": intro,
        "kind": kind,
        "items": [
            {
                "item": item,
                "url": notice_url(site, item.slug, lang),
                "where": where(item, label, lang),
                "deadline": format_date(item.deadline, lang) if item.deadline else None,
                "hearing": format_date(item.hearing_on, lang) if item.hearing_on else None,
            }
            for item in items
        ],
        "label": label,
        "manage_url": manage_url,
    }
    return Message(
        subject=subject,
        text=_env.get_template("alert.txt").render(context),
        html=_env.get_template("alert.html").render(context),
        sms=f"{sms} {copy['sms_stop']}",
    )
