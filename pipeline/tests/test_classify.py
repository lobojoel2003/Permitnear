import pytest

from permitnear.models import Action, PermitKind, RawNotice
from permitnear.text.classify import classify


def notice(title: str, description: str | None = None) -> RawNotice:
    return RawNotice(
        source="test",
        source_id="1",
        state="LA",
        agency="Agency",
        facility_name="Plant",
        title=title,
        source_url="https://example.gov",
        description=description,
    )


@pytest.mark.parametrize(
    ("title", "kind", "action"),
    [
        ("PROPOSED INITIAL PART 70 AIR OPERATING PERMIT", PermitKind.TITLE_V, Action.NEW),
        (
            "PROPOSED PART 70 AIR OPERATING PERMIT RENEWAL AND MODIFICATION",
            PermitKind.TITLE_V,
            Action.RENEWAL_MODIFICATION,
        ),
        (
            "PROPOSED PART 70 AIR OPERATING PERMIT RENEWAL/MODIFICATION",
            PermitKind.TITLE_V,
            Action.RENEWAL_MODIFICATION,
        ),
        ("PROPOSED PART 70 AIR OPERATING PERMIT RENEWAL", PermitKind.TITLE_V, Action.RENEWAL),
        (
            "Significant Modification to a Part 70 Operating Permit",
            PermitKind.TITLE_V,
            Action.MODIFICATION,
        ),
        (
            "Renewal of a Federally Enforceable State Operating Permit (FESOP)",
            PermitKind.STATE_OPERATING,
            Action.RENEWAL,
        ),
        (
            "New Source Construction and Minor Source Operating Permit (MSOP)",
            PermitKind.MINOR,
            Action.NEW,
        ),
        ("PSD-LA-788(M-7) PROPOSED PERMIT", PermitKind.PSD, Action.OTHER),
        ("Public comment period for a draft air permit", PermitKind.AIR_PERMIT, Action.OTHER),
    ],
)
def test_classify_subjects(title, kind, action):
    result = classify(notice(title))
    assert (result.kind, result.action) == (kind, action)


def test_classify_falls_back_to_description():
    result = classify(notice("Draft air permit", "an application to renew its Title V permit"))
    assert result.kind is PermitKind.TITLE_V
    assert result.action is Action.RENEWAL
