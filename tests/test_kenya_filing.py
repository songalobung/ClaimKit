from datetime import date

import pytest

from common import ROOT, read_json, registry, validate
from generate_case import assess


TODAY = date(2026, 12, 8)


@pytest.fixture
def case():
    return read_json(ROOT / "examples" / "ke-payment-complaint.json")


def test_verified_kenya_filing_excludes_occurrence_date(case):
    result = assess(case, registry(), TODAY)
    validate(result, "assessment")
    assert result["status"] == "verified_rule_match"
    assert result["calculation"] == {
        "kind": "ke_payment_complaint", "deadline": "2026-12-08", "as_of": "due_today",
    }
    assert len(result["supporting_sources"]) == 2
    assert "ke_verified_working_day" not in result["timeline"]


@pytest.mark.parametrize(("occurrence", "verified_day"), [
    ("2026-11-20", "2026-12-05"),  # Saturday
    ("2026-11-21", "2026-12-06"),  # Sunday
    ("2026-11-23", "2026-12-09"),  # Verification refers to a different date
    ("2026-11-23", None),  # Unverified holiday status
    ("9999-12-31", "2026-12-08"),  # Invalid assessment timeline
])
def test_kenya_filing_refuses_unverified_dates(case, occurrence, verified_day):
    case["dates"]["payment_service_occurrence"] = occurrence
    case["evidence"][0]["observed_dates"]["payment_service_occurrence"] = occurrence
    if verified_day is None:
        case.pop("ke_verified_working_day")
    else:
        case["ke_verified_working_day"] = verified_day
    result = assess(case, registry(), TODAY)
    assert result["status"] == "uncertain"
    assert result["calculation"] is None


def test_kenya_filing_requires_reviewed_anchor_and_current_supporting_source(case):
    data = registry()
    stale = registry()
    stale["rules"]["ke_psp_filing"]["supporting_sources"][0]["reviewed_on"] = "2026-01-01"
    assert assess(case, stale, TODAY)["calculation"] is None
    assert assess(case, data, TODAY, withhold_rule=True)["calculation"] is None
    case["evidence"][0].pop("observed_dates")
    assert assess(case, data, TODAY)["calculation"] is None


def test_kenya_filing_excludes_out_of_scope_products(case):
    case["facts"]["ke_payment_service_covered"] = False
    result = assess(case, registry(), TODAY)
    assert result["status"] == "unsupported"
    assert result["calculation"] is None
