"""Plain-language glossary of air pollutants, in English and Spanish.

Agency notices use codes such as ``NOX``, ``VOC`` and ``PM2.5``. Each entry
here gives the everyday name and one or two short sentences on what the
pollutant is and why it matters, written at about an 8th-grade reading level.
Health statements follow U.S. EPA, CDC and IARC summaries.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from permitnear.models import PollutantAmount


@dataclass(frozen=True, slots=True)
class Pollutant:
    code: str
    name_en: str
    name_es: str
    about_en: str
    about_es: str
    patterns: tuple[str, ...]

    def name(self, lang: str) -> str:
        return self.name_es if lang == "es" else self.name_en

    def about(self, lang: str) -> str:
        return self.about_es if lang == "es" else self.about_en


GLOSSARY: tuple[Pollutant, ...] = (
    Pollutant(
        "NOX",
        "Nitrogen oxides",
        "Óxidos de nitrógeno",
        "Gases made when fuel is burned. They irritate the lungs and help form smog.",
        "Gases que se forman al quemar combustible. Irritan los pulmones y ayudan a formar smog.",
        (
            r"\bNO\s?[xX]\b",
            r"nitrogen oxides?",
            r"oxides of nitrogen",
            r"\bNO2\b",
            r"nitrogen dioxide",
        ),
    ),
    Pollutant(
        "SO2",
        "Sulfur dioxide",
        "Dióxido de azufre",
        "A gas from burning coal, oil and other fuels that contain sulfur. "
        "It can make it hard to breathe, most of all for people with asthma.",
        "Un gas que sale al quemar carbón, petróleo y otros combustibles con azufre. "
        "Puede dificultar la respiración, sobre todo en personas con asma.",
        (
            r"\bSO\s?2\b",
            r"\bSO\s?[xX]\b",
            r"sulfur dioxide",
            r"sulphur dioxide",
            r"oxides of sulfur",
        ),
    ),
    Pollutant(
        "CO",
        "Carbon monoxide",
        "Monóxido de carbono",
        "A gas with no color or smell that comes from burning fuel. "
        "It lowers the amount of oxygen your blood can carry.",
        "Un gas sin color ni olor que sale al quemar combustible. "
        "Reduce el oxígeno que puede llevar la sangre.",
        (
            r"carbon monoxide",
            r"\(CO\)",
            r"(?<![\w.&])CO(?=\s*(?:,\s*(?:NO|SO|VOC|PM|and)|/|\s+(?:and|emissions?|limits?)\b))",
        ),
    ),
    Pollutant(
        "VOC",
        "Volatile organic compounds",
        "Compuestos orgánicos volátiles",
        "Chemical vapors from fuels, solvents and paints. They help form smog, "
        "and some of them can cause cancer.",
        "Vapores químicos de combustibles, solventes y pinturas. Ayudan a formar smog "
        "y algunos pueden causar cáncer.",
        (r"\bVOCs?\b", r"volatile organic compounds?"),
    ),
    Pollutant(
        "PM2.5",
        "Fine particles (PM2.5)",
        "Partículas finas (PM2.5)",
        "Very tiny bits of soot and smoke. They go deep into the lungs and blood "
        "and are linked to heart and lung disease.",
        "Partículas muy pequeñas de hollín y humo. Llegan hasta el fondo de los pulmones "
        "y la sangre, y se relacionan con enfermedades del corazón y los pulmones.",
        (r"\bPM\s?-?\s?2\.5\b", r"fine particulate"),
    ),
    Pollutant(
        "PM10",
        "Coarse particles (PM10)",
        "Partículas gruesas (PM10)",
        "Dust and soot small enough to breathe in. They irritate the nose, throat and lungs.",
        "Polvo y hollín tan pequeños que se pueden respirar. Irritan la nariz, la garganta "
        "y los pulmones.",
        (r"\bPM\s?-?\s?10\b",),
    ),
    Pollutant(
        "PM",
        "Particle pollution (soot and dust)",
        "Contaminación por partículas (hollín y polvo)",
        "Tiny bits of soot, dust and smoke in the air. The smallest ones get deep into the lungs.",
        "Pedacitos de hollín, polvo y humo en el aire. Los más pequeños llegan al fondo "
        "de los pulmones.",
        (
            r"(?<!\d)(?<!\d\s)(?<!\d:\d\d\s)\bPM\b(?!\s?-?\s?(?:2\.5|10))(?!\s*hour)",
            r"particulate matter",
            r"\bTSP\b",
        ),
    ),
    Pollutant(
        "HAP",
        "Toxic air pollutants",
        "Contaminantes tóxicos del aire",
        "A group of 188 toxic chemicals the law calls hazardous air pollutants. "
        "They can cause cancer or other serious harm.",
        "Un grupo de 188 sustancias químicas tóxicas que la ley llama contaminantes "
        "peligrosos del aire. Pueden causar cáncer u otros daños graves.",
        (r"\bHAPs?\b", r"hazardous air pollutants?"),
    ),
    Pollutant(
        "H2S",
        "Hydrogen sulfide",
        "Sulfuro de hidrógeno",
        "A gas that smells like rotten eggs. It causes headaches and nausea, "
        "and it is poisonous at high levels.",
        "Un gas que huele a huevo podrido. Causa dolor de cabeza y náuseas, "
        "y es venenoso en niveles altos.",
        (r"\bH2S\b", r"hydrogen sulfide"),
    ),
    Pollutant(
        "NH3",
        "Ammonia",
        "Amoníaco",
        "A sharp-smelling gas. It irritates the eyes, nose and lungs, and it helps form "
        "fine particles.",
        "Un gas de olor fuerte. Irrita los ojos, la nariz y los pulmones, y ayuda a formar "
        "partículas finas.",
        (r"\bNH3\b", r"\bammonia\b"),
    ),
    Pollutant(
        "PB",
        "Lead",
        "Plomo",
        "A toxic metal. There is no safe amount for children. It harms the brain and nerves.",
        "Un metal tóxico. No hay una cantidad segura para los niños. Daña el cerebro "
        "y los nervios.",
        (r"\bPb\b", r"\blead (?:emissions?|compounds)\b"),
    ),
    Pollutant(
        "GHG",
        "Greenhouse gases",
        "Gases de efecto invernadero",
        "Gases such as carbon dioxide and methane. They trap heat and drive climate change.",
        "Gases como el dióxido de carbono y el metano. Atrapan el calor y causan el cambio "
        "climático.",
        (
            r"\bGHGs?\b",
            r"greenhouse gas(?:es)?",
            r"\bCO2e?\b",
            r"carbon dioxide",
            r"\bmethane\b",
            r"\bCH4\b",
        ),
    ),
    Pollutant(
        "BENZENE",
        "Benzene",
        "Benceno",
        "A chemical in gasoline and crude oil. Breathing it over time can cause leukemia, "
        "a blood cancer.",
        "Una sustancia química de la gasolina y el petróleo. Respirarla por mucho tiempo "
        "puede causar leucemia, un cáncer de la sangre.",
        (r"\bbenzene\b",),
    ),
    Pollutant(
        "ETO",
        "Ethylene oxide",
        "Óxido de etileno",
        "A gas used to sterilize medical tools and to make chemicals. It can cause cancer.",
        "Un gas que se usa para esterilizar equipo médico y fabricar químicos. "
        "Puede causar cáncer.",
        (r"ethylene oxide", r"\bEtO\b"),
    ),
    Pollutant(
        "FORMALDEHYDE",
        "Formaldehyde",
        "Formaldehído",
        "A chemical with a strong smell. It irritates the eyes and lungs and can cause cancer.",
        "Una sustancia química de olor fuerte. Irrita los ojos y los pulmones y puede "
        "causar cáncer.",
        (r"formaldehyde",),
    ),
    Pollutant(
        "BUTADIENE",
        "1,3-Butadiene",
        "1,3-butadieno",
        "A gas used to make rubber and plastics. It can cause cancer.",
        "Un gas que se usa para fabricar caucho y plásticos. Puede causar cáncer.",
        (r"1,3[- ]butadiene", r"\bbutadiene\b"),
    ),
    Pollutant(
        "CHLOROPRENE",
        "Chloroprene",
        "Cloropreno",
        "A chemical used to make synthetic rubber. EPA says it likely causes cancer.",
        "Una sustancia química que se usa para fabricar caucho sintético. La EPA dice que "
        "probablemente causa cáncer.",
        (r"chloroprene",),
    ),
    Pollutant(
        "VINYL_CHLORIDE",
        "Vinyl chloride",
        "Cloruro de vinilo",
        "A gas used to make PVC plastic. It can cause liver cancer.",
        "Un gas que se usa para fabricar plástico PVC. Puede causar cáncer de hígado.",
        (r"vinyl chloride",),
    ),
    Pollutant(
        "HCL",
        "Hydrogen chloride",
        "Cloruro de hidrógeno",
        "An acid gas. It burns the eyes, skin and lungs.",
        "Un gas ácido. Quema los ojos, la piel y los pulmones.",
        (r"\bHCl\b", r"hydrogen chloride", r"hydrochloric acid"),
    ),
    Pollutant(
        "CL2",
        "Chlorine",
        "Cloro",
        "A strong-smelling gas that burns the eyes, nose and lungs.",
        "Un gas de olor fuerte que quema los ojos, la nariz y los pulmones.",
        (r"\bchlorine\b(?! dioxide)", r"\bCl2\b"),
    ),
)

BY_CODE: dict[str, Pollutant] = {p.code: p for p in GLOSSARY}
_COMPILED: tuple[tuple[Pollutant, tuple[re.Pattern[str], ...]], ...] = tuple(
    (
        p,
        tuple(
            # Patterns written with capitals ("NOx", "PM10") are case-sensitive so
            # that "pm" in "6 pm" or "co" in "co-op" never match; the rest are not.
            re.compile(rx) if any(c.isupper() for c in rx) else re.compile(rx, re.IGNORECASE)
            for rx in p.patterns
        ),
    )
    for p in GLOSSARY
)

_TPY = r"(?:tons?\s+per\s+year|tons?/(?:year|yr)|tpy)"
_NUMBER = r"(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)"


def lookup(code: str) -> Pollutant | None:
    return BY_CODE.get(code.upper())


def find_pollutants(text: str) -> list[PollutantAmount]:
    """Find every glossary pollutant mentioned in ``text``, with amounts if stated.

    Codes are returned in glossary order. ``PM`` is dropped when a more
    specific ``PM2.5`` or ``PM10`` is present. An amount is attached only when
    it sits right next to the pollutant ("45 tpy of SO2", "NOx: 12 tons per
    year") and no other pollutant is mentioned in between.
    """
    mentions: list[tuple[int, int, str]] = []
    for pollutant, patterns in _COMPILED:
        for rx in patterns:
            mentions += [(m.start(), m.end(), pollutant.code) for m in rx.finditer(text)]
    mentions.sort()

    found: dict[str, PollutantAmount] = {}
    for index, (start, end, code) in enumerate(mentions):
        previous_end = max(
            (e for s, e, c in mentions[:index] if c != code and e <= start), default=0
        )
        next_start = min(
            (s for s, _, c in mentions[index + 1 :] if c != code and s >= end), default=len(text)
        )
        before = text[max(previous_end, start - 60) : start]
        after = text[end : min(next_start, end + 80)]
        amount = _amount(before, after)
        current = found.get(code)
        if current is None or (current.tons_per_year is None and amount.tons_per_year is not None):
            found[code] = PollutantAmount(code, amount.tons_per_year, amount.change)

    ordered = [found[p.code] for p in GLOSSARY if p.code in found]
    if "PM" in found and found.keys() & {"PM2.5", "PM10"}:
        ordered = [f for f in ordered if f.code != "PM"]
    return ordered


def _amount(before: str, after: str) -> PollutantAmount:
    match = re.search(rf"{_NUMBER}\s*{_TPY}\s*(?:of\s+)?$", before, re.I)
    if match is None:
        match = re.search(rf"^[^.;\n]{{0,40}}?{_NUMBER}\s*{_TPY}(?!\s+of\b)", after, re.I)
    if match is None:
        return PollutantAmount(code="")
    window = f"{before[-40:]} {after[:60]}".lower()
    change = None
    if "increas" in window:
        change = "increase"
    elif "decreas" in window or "reduc" in window:
        change = "decrease"
    tons = float(match.group(1).replace(",", ""))
    return PollutantAmount(code="", tons_per_year=tons, change=change)
