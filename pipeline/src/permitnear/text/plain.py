"""Turn a notice into a short plain-language explainer in English and Spanish.

The explainer is generated from structured fields with fixed templates, not
machine translation, so the Spanish text is as accurate as the English. Free
text from the agency is shown separately on the site, labelled as the
agency's own words.
"""

from __future__ import annotations

from datetime import date
from typing import Any, TypedDict

from permitnear.models import Action, PermitKind, PollutantAmount, RawNotice, Stage
from permitnear.text.classify import Classification
from permitnear.text.pollutants import lookup

LANGS = ("en", "es")

KIND_TEXT: dict[PermitKind, dict[str, tuple[str, str]]] = {
    PermitKind.TITLE_V: {
        "en": (
            "Title V operating permit",
            "Large sources of air pollution need this permit to run. It lists every pollution "
            "limit the plant must meet, and how the plant must check and report its pollution.",
        ),
        "es": (
            "Permiso de operación Título V",
            "Las fuentes grandes de contaminación del aire necesitan este permiso para operar. "
            "Enumera todos los límites de contaminación que la planta debe cumplir y cómo debe "
            "medir e informar su contaminación.",
        ),
    },
    PermitKind.PSD: {
        "en": (
            "Major new pollution source permit (PSD)",
            "This permit is needed before building a large new source of air pollution, or before "
            "a big change that adds a lot of pollution.",
        ),
        "es": (
            "Permiso para una nueva fuente mayor de contaminación (PSD)",
            "Este permiso se necesita antes de construir una fuente grande y nueva de "
            "contaminación del aire, o antes de un cambio grande que agrega mucha contaminación.",
        ),
    },
    PermitKind.CONSTRUCTION: {
        "en": (
            "Construction permit",
            "This permit is needed before building or changing equipment that puts pollution "
            "into the air.",
        ),
        "es": (
            "Permiso de construcción",
            "Este permiso se necesita antes de construir o cambiar equipo que echa contaminación "
            "al aire.",
        ),
    },
    PermitKind.STATE_OPERATING: {
        "en": (
            "State operating permit",
            "This permit sets limits that keep a plant's pollution below the level of a major "
            "source.",
        ),
        "es": (
            "Permiso estatal de operación",
            "Este permiso pone límites para que la contaminación de la planta quede por debajo "
            "del nivel de una fuente mayor.",
        ),
    },
    PermitKind.MINOR: {
        "en": (
            "Minor source permit",
            "This permit is for sites that put smaller amounts of pollution into the air.",
        ),
        "es": (
            "Permiso de fuente menor",
            "Este permiso es para lugares que echan cantidades más pequeñas de contaminación "
            "al aire.",
        ),
    },
    PermitKind.GENERAL: {
        "en": (
            "General permit",
            "One standard permit that many small sites of the same type can sign up for.",
        ),
        "es": (
            "Permiso general",
            "Un permiso estándar al que se pueden inscribir muchos lugares pequeños del mismo "
            "tipo.",
        ),
    },
    PermitKind.REGISTRATION: {
        "en": ("Registration", "A short sign-up form for very small sources of air pollution."),
        "es": (
            "Registro",
            "Un formulario corto para fuentes muy pequeñas de contaminación del aire.",
        ),
    },
    PermitKind.AIR_PERMIT: {
        "en": ("Air permit", "A permit that sets limits on the air pollution a site may release."),
        "es": (
            "Permiso de aire",
            "Un permiso que pone límites a la contaminación del aire que un lugar puede echar.",
        ),
    },
}

ACTION_TEXT: dict[Action, dict[str, str]] = {
    Action.NEW: {"en": "get its first air permit", "es": "obtener su primer permiso de aire"},
    Action.RENEWAL: {"en": "renew its air permit", "es": "renovar su permiso de aire"},
    Action.MODIFICATION: {"en": "change its air permit", "es": "cambiar su permiso de aire"},
    Action.RENEWAL_MODIFICATION: {
        "en": "renew and change its air permit",
        "es": "renovar y cambiar su permiso de aire",
    },
    Action.OTHER: {"en": "update its air permit", "es": "actualizar su permiso de aire"},
}

STAGE_TEXT: dict[Stage, dict[str, str]] = {
    Stage.DRAFT: {
        "en": "The agency wrote a draft permit and wants to hear from the public before it "
        "decides.",
        "es": "La agencia escribió un borrador del permiso y quiere escuchar al público antes "
        "de decidir.",
    },
    Stage.PROPOSED: {
        "en": "The agency has proposed a permit. The public and the U.S. EPA can still weigh in "
        "before it is final.",
        "es": "La agencia propuso un permiso. El público y la EPA de EE. UU. todavía pueden "
        "opinar antes de que sea final.",
    },
    Stage.HEARING: {
        "en": "The agency will hold a public hearing. You can speak or send written comments.",
        "es": "La agencia tendrá una audiencia pública. Usted puede hablar o mandar comentarios "
        "por escrito.",
    },
    Stage.FINAL: {
        "en": "The agency has made its final decision on this permit.",
        "es": "La agencia ya tomó su decisión final sobre este permiso.",
    },
}

MONTHS_ES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip
WEEKDAYS_ES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MONTHS_EN = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip
WEEKDAYS_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


class PollutantText(TypedDict):
    code: str
    name: str
    about: str
    amount: str | None


class Explainer(TypedDict):
    headline: str
    stage: str
    permit_name: str
    permit_about: str
    pollutants: list[PollutantText]
    pollutants_missing: str | None
    deadline: str | None
    how_to_comment: list[str]
    hearing: str | None
    ej: str | None


def format_date(value: date, lang: str) -> str:
    """Long date in English ("Thursday, January 14, 2027") or Spanish."""
    if lang == "es":
        return (
            f"{WEEKDAYS_ES[value.weekday()]} {value.day} de "
            f"{MONTHS_ES[value.month - 1]} de {value.year}"
        )
    return f"{WEEKDAYS_EN[value.weekday()]}, {MONTHS_EN[value.month - 1]} {value.day}, {value.year}"


def _number(value: float) -> str:
    """1234.5 -> "1,234.5"; 12.0 -> "12". Same digits as the agency documents."""
    return f"{value:,.1f}".rstrip("0").rstrip(".")


def amount_text(item: PollutantAmount, lang: str) -> str | None:
    if item.tons_per_year is None:
        return None
    number = _number(item.tons_per_year)
    unit = "ton" if item.tons_per_year == 1 else "tons"
    unit_es = "tonelada" if item.tons_per_year == 1 else "toneladas"
    if item.change == "increase":
        return (
            f"an increase of {number} {unit} a year"
            if lang == "en"
            else f"un aumento de {number} {unit_es} al año"
        )
    if item.change == "decrease":
        return (
            f"a decrease of {number} {unit} a year"
            if lang == "en"
            else f"una reducción de {number} {unit_es} al año"
        )
    return f"up to {number} {unit} a year" if lang == "en" else f"hasta {number} {unit_es} al año"


def explain(notice: RawNotice, classification: Classification) -> dict[str, Explainer]:
    """Build the explainer for every supported language."""
    return {lang: _explain(notice, classification, lang) for lang in LANGS}


def _explain(notice: RawNotice, c: Classification, lang: str) -> Explainer:
    en = lang == "en"
    name = notice.facility_name.strip()
    action = ACTION_TEXT[c.action][lang]

    if notice.stage is Stage.FINAL:
        headline = (
            f"Final decision on the air permit for {name}"
            if en
            else f"Decisión final sobre el permiso de aire de {name}"
        )
    elif notice.stage is Stage.HEARING:
        headline = (
            f"Public hearing on the air permit for {name}"
            if en
            else f"Audiencia pública sobre el permiso de aire de {name}"
        )
    else:
        headline = f"{name} wants to {action}" if en else f"{name} quiere {action}"

    permit_name, permit_about = KIND_TEXT[c.kind][lang]

    pollutants: list[PollutantText] = []
    for item in notice.pollutants:
        info = lookup(item.code)
        if info is None:
            continue
        pollutants.append(
            {
                "code": info.code,
                "name": info.name(lang),
                "about": info.about(lang),
                "amount": amount_text(item, lang),
            }
        )
    missing = None
    if not pollutants:
        missing = (
            "The notice on the agency website does not say which pollutants or how much. "
            "You can ask the agency for this in your comment."
            if en
            else "El aviso en el sitio de la agencia no dice qué contaminantes ni cuánto. "
            "Puede pedirle esta información a la agencia en su comentario."
        )
    elif all(p["amount"] is None for p in pollutants):
        missing = (
            "The notice does not say how much of these pollutants the site may release. "
            "You can ask the agency for the amounts in your comment."
            if en
            else "El aviso no dice cuánto de estos contaminantes puede echar el lugar. "
            "Puede pedirle las cantidades a la agencia en su comentario."
        )
    elif any(p["amount"] is None for p in pollutants):
        missing = (
            "The notice does not give amounts for every pollutant. You can ask for them in "
            "your comment."
            if en
            else "El aviso no da la cantidad de cada contaminante. Puede pedirla en su comentario."
        )

    deadline = None
    if notice.comment_deadline and notice.stage is not Stage.FINAL:
        when = format_date(notice.comment_deadline, lang)
        deadline = (
            f"Send your comments by {when}."
            if en
            else f"Mande sus comentarios a más tardar el {when}."
        )

    how: list[str] = []
    if notice.comment_email:
        how.append(
            f"Email your comments to {notice.comment_email}."
            if en
            else f"Mande sus comentarios por correo electrónico a {notice.comment_email}."
        )
    if notice.comment_url:
        if en:
            how.append(f"{'Or use' if how else 'Use'} the comment form on the agency website.")
        else:
            verb = "O use" if how else "Use"
            how.append(f"{verb} el formulario de comentarios en el sitio de la agencia.")
    if notice.comment_address:
        how.append(
            f"You can also mail a letter to: {notice.comment_address}."
            if en
            else f"También puede mandar una carta a: {notice.comment_address}."
        )
    if notice.permit_number:
        how.append(
            f"Include the permit number {notice.permit_number} in your comment."
            if en
            else f"Incluya el número de permiso {notice.permit_number} en su comentario."
        )

    hearing = None
    if notice.hearing_on:
        when = format_date(notice.hearing_on, lang)
        hearing = (
            f"A public hearing is set for {when}."
            if en
            else f"Hay una audiencia pública el {when}."
        )
        if notice.hearing_details:
            hearing += f" {notice.hearing_details}"
    elif notice.stage is not Stage.FINAL:
        hearing = (
            "You can ask for a public hearing in your comment. Say how the permit affects you."
            if en
            else "En su comentario, puede pedir una audiencia pública. Diga cómo le afecta "
            "el permiso."
        )

    ej = None
    if notice.ej_community:
        ej = (
            "The agency says this site is in a community that already carries more pollution "
            "and health risks than others."
            if en
            else "La agencia dice que este lugar está en una comunidad que ya tiene más "
            "contaminación y riesgos para la salud que otras."
        )

    return {
        "headline": headline,
        "stage": STAGE_TEXT[notice.stage][lang],
        "permit_name": permit_name,
        "permit_about": permit_about,
        "pollutants": pollutants,
        "pollutants_missing": missing,
        "deadline": deadline,
        "how_to_comment": how,
        "hearing": hearing,
        "ej": ej,
    }


def to_jsonable(explainer: dict[str, Explainer]) -> dict[str, Any]:
    return {lang: dict(value) for lang, value in explainer.items()}
