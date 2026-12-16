import re
from datetime import date

from permitnear.models import Action, PermitKind, PollutantAmount, RawNotice, Stage
from permitnear.text.classify import Classification
from permitnear.text.plain import ACTION_TEXT, KIND_TEXT, STAGE_TEXT, explain, format_date
from permitnear.text.pollutants import GLOSSARY


def make(**overrides) -> RawNotice:
    base = {
        "source": "in-idem",
        "source_id": "1",
        "state": "IN",
        "agency": "Indiana Department of Environmental Management",
        "facility_name": "United States Gypsum Company",
        "title": "Significant Modification to a Part 70 Operating Permit",
        "source_url": "https://www.in.gov/idem/files/notice.pdf",
        "permit_number": "089-50680-00333",
        "comment_deadline": date(2027, 1, 14),
        "comment_email": "reviewer@idem.IN.gov",
        "pollutants": [PollutantAmount("NOX")],
    }
    base.update(overrides)
    return RawNotice(**base)


TITLE_V_MOD = Classification(PermitKind.TITLE_V, Action.MODIFICATION)


def test_format_date_both_languages():
    assert format_date(date(2027, 1, 14), "en") == "Thursday, January 14, 2027"
    assert format_date(date(2027, 1, 14), "es") == "jueves 14 de enero de 2027"


def test_explainer_english():
    en = explain(make(), TITLE_V_MOD)["en"]
    assert en["headline"] == "United States Gypsum Company wants to change its air permit"
    assert en["permit_name"] == "Title V operating permit"
    assert en["deadline"] == "Send your comments by Thursday, January 14, 2027."
    assert en["pollutants"][0]["name"] == "Nitrogen oxides"
    assert "Email your comments to reviewer@idem.IN.gov." in en["how_to_comment"]
    assert any("089-50680-00333" in line for line in en["how_to_comment"])
    assert "public hearing" in en["hearing"]
    assert en["ej"] is None


def test_explainer_spanish():
    es = explain(make(ej_community=True), TITLE_V_MOD)["es"]
    assert es["headline"] == "United States Gypsum Company quiere cambiar su permiso de aire"
    assert es["deadline"] == "Mande sus comentarios a más tardar el jueves 14 de enero de 2027."
    assert es["pollutants"][0]["name"] == "Óxidos de nitrógeno"
    assert es["ej"] and "comunidad" in es["ej"]


def test_missing_pollutants_are_called_out():
    en = explain(make(pollutants=[]), TITLE_V_MOD)["en"]
    assert en["pollutants"] == []
    assert en["pollutants_missing"] and "does not say" in en["pollutants_missing"]


def test_all_amounts_missing():
    en = explain(make(), TITLE_V_MOD)["en"]
    assert en["pollutants_missing"] is not None
    assert "does not say how much" in en["pollutants_missing"]
    es = explain(make(), TITLE_V_MOD)["es"]
    assert es["pollutants_missing"] is not None
    assert "no dice cuánto" in es["pollutants_missing"]


def test_some_amounts_missing():
    en = explain(
        make(pollutants=[PollutantAmount("SO2", 45.2), PollutantAmount("NOX")]), TITLE_V_MOD
    )["en"]
    assert en["pollutants_missing"] is not None
    assert "every pollutant" in en["pollutants_missing"]


def test_amounts_are_described():
    en = explain(
        make(pollutants=[PollutantAmount("SO2", 45.2), PollutantAmount("VOC", 3, "decrease")]),
        TITLE_V_MOD,
    )["en"]
    amounts = [p["amount"] for p in en["pollutants"]]
    assert amounts == ["up to 45.2 tons a year", "a decrease of 3 tons a year"]
    assert en["pollutants_missing"] is None


def test_final_and_hearing_headlines():
    final = explain(make(stage=Stage.FINAL), TITLE_V_MOD)
    assert final["en"]["headline"].startswith("Final decision")
    assert final["en"]["deadline"] is None
    hearing = explain(make(stage=Stage.HEARING, hearing_on=date(2027, 1, 7)), TITLE_V_MOD)
    assert "January 7, 2027" in hearing["en"]["hearing"]
    assert "7 de enero de 2027" in hearing["es"]["hearing"]


def test_every_template_exists_in_both_languages():
    for table in (KIND_TEXT, STAGE_TEXT, ACTION_TEXT):
        for entry in table.values():
            assert set(entry) == {"en", "es"}


# --- plain language ---------------------------------------------------------
# The UCS review graded agency notices on readability. Our own text should stay
# at or below about an 8th-grade level (Flesch-Kincaid).


def syllables(word: str) -> int:
    word = word.lower().strip(".,;:()'\"")
    if not word:
        return 0
    groups = re.findall(r"[aeiouy]+", word)
    count = len(groups)
    if word.endswith("e") and not word.endswith(("le", "ee")) and count > 1:
        count -= 1
    return max(count, 1)


def fk_grade(text: str) -> float:
    sentences = max(len(re.findall(r"[.!?](\s|$)", text)), 1)
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", text)
    syl = sum(syllables(w) for w in words)
    return 0.39 * (len(words) / sentences) + 11.8 * (syl / len(words)) - 15.59


def test_english_text_is_plain():
    texts = [entry["en"] for entry in STAGE_TEXT.values()]
    texts += [entry["en"][1] for entry in KIND_TEXT.values()]
    texts += [p.about_en for p in GLOSSARY]
    grades = [fk_grade(t) for t in texts]
    assert sum(grades) / len(grades) <= 8.0, grades
    assert max(grades) <= 11.0, max(zip(grades, texts, strict=True))
