import pytest

from permitnear.text.pollutants import BY_CODE, GLOSSARY, find_pollutants, lookup


def codes(text: str) -> list[str]:
    return [p.code for p in find_pollutants(text)]


def test_glossary_is_complete_in_both_languages():
    for pollutant in GLOSSARY:
        assert pollutant.name_en and pollutant.name_es
        assert pollutant.about_en.endswith(".")
        assert pollutant.about_es.endswith(".")
        assert pollutant.patterns
    assert len(BY_CODE) == len(GLOSSARY)


def test_lookup_is_case_insensitive():
    assert lookup("nox") is BY_CODE["NOX"]
    assert lookup("unknown") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("revise the NOx emission factor", ["NOX"]),
        ("emits NOX, SO2 and VOCs", ["NOX", "SO2", "VOC"]),
        ("volatile organic compounds and nitrogen oxides", ["NOX", "VOC"]),
        ("PM2.5 and PM10", ["PM2.5", "PM10"]),
        ("particulate matter", ["PM"]),
        ("ethylene oxide (EtO) sterilizer", ["ETO"]),
        ("carbon monoxide (CO)", ["CO"]),
        ("hazardous air pollutants including benzene", ["HAP", "BENZENE"]),
        ("greenhouse gases (CO2e)", ["GHG"]),
    ],
)
def test_finds_pollutants(text, expected):
    assert codes(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "The hearing starts at 6:00 PM in the library.",
        "W.R. Grace & Co. - Conn. Grace Davison",
        "Denver, CO 80229",
        "this could lead to delays",
        "a co-op grocery store",
    ],
)
def test_avoids_false_positives(text):
    assert codes(text) == []


def test_amounts_attach_to_the_right_pollutant():
    found = {p.code: p for p in find_pollutants(
        "Potential emissions: 45.2 tpy of SO2, carbon monoxide (CO) 100 tons per year, "
        "and NOx: 1,234.5 tons/year; VOC decrease of 3 tpy"
    )}  # fmt: skip
    assert found["SO2"].tons_per_year == 45.2
    assert found["CO"].tons_per_year == 100
    assert found["NOX"].tons_per_year == 1234.5
    assert found["VOC"].tons_per_year == 3
    assert found["VOC"].change == "decrease"


def test_amount_before_of_belongs_to_next_pollutant():
    found = {p.code: p for p in find_pollutants("PM10 will increase by 12.5 tons per year of VOC")}
    assert found["PM10"].tons_per_year is None
    assert found["VOC"].tons_per_year == 12.5
    assert found["VOC"].change == "increase"
