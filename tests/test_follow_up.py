import io
import json
import zipfile
from datetime import date

import pytest

from common import CaseError, ROOT, read_json, registry
from generate_case import assess, build_package


TODAY = date(2026, 12, 8)


@pytest.fixture
def case():
    return read_json(ROOT / "examples" / "ke-subscription-follow-up.json")


@pytest.fixture
def data():
    return registry()


def test_missed_reply_has_a_separate_status_and_private_export(case, data):
    package, assessment = build_package(case, data, TODAY)
    assert assessment["calculation"] is None
    follow_up = assessment["follow_up"]
    assert follow_up["status"] == "awaiting_reply"
    assert follow_up["promised_reply"] == {"date": "2026-12-04", "as_of": "passed"}
    assert follow_up["issues"] == []
    with zipfile.ZipFile(io.BytesIO(package)) as archive:
        primary = archive.read("assessment.txt").decode()
        log = archive.read("follow-up.txt").decode()
        assert "Case follow-up: awaiting reply" in primary
        assert "Business's promised reply date: 2026-12-04 (passed)." in log
        assert "Follow up with the business" in log
        assert "2026-11-24 | Acknowledgment received | E2" in log
        assert json.loads(archive.read("assessment.json")) == assessment


@pytest.mark.parametrize(("today", "status"), [(date(2026, 12, 3), "upcoming"), (date(2026, 12, 4), "today")])
def test_reply_target_comparison_is_inclusive(case, data, today, status):
    assert assess(case, data, today)["follow_up"]["promised_reply"]["as_of"] == status


def test_acknowledgment_carries_forward_promise_until_new_contact(case, data):
    case["activity"].append({"type": "acknowledged", "date": "2026-11-25"})
    assert assess(case, data, TODAY)["follow_up"]["promised_reply"]["date"] == "2026-12-04"
    case["activity"].append({"type": "complaint_sent", "date": "2026-12-05"})
    assert assess(case, data, TODAY)["follow_up"]["promised_reply"] is None


@pytest.mark.parametrize(("event", "status"), [
    ("response_received", "response_to_review"),
    ("escalated", "escalated"),
    ("resolved", "resolved"),
])
def test_case_progress_clears_the_old_reply_target(case, data, event, status):
    case["activity"].append({"type": event, "date": "2026-12-07"})
    follow_up = assess(case, data, TODAY)["follow_up"]
    assert follow_up["status"] == status
    assert follow_up["promised_reply"] is None


def test_same_day_resolution_and_reopening_use_recorded_order(case, data):
    case["activity"].extend([
        {"type": "resolved", "date": "2026-12-07"},
        {"type": "reopened", "date": "2026-12-07"},
    ])
    assert assess(case, data, TODAY)["follow_up"]["status"] == "open"


@pytest.mark.parametrize(("event", "issue"), [
    ({"type": "acknowledged", "date": "2026-12-09"}, "after the assessment date"),
    ({"type": "acknowledged", "date": "2026-11-22"}, "out of chronological order"),
    ({"type": "acknowledged", "date": "2026-11-25", "evidence_id": "E99"}, "evidence ID missing"),
    ({"type": "acknowledged", "date": "2026-11-25", "promised_reply_by": "2026-11-24"}, "earlier than the event"),
    ({"type": "reopened", "date": "2026-11-25"}, "without a recorded resolution"),
])
def test_bad_history_does_not_invent_a_follow_up_status(case, data, event, issue):
    case["activity"].append(event)
    follow_up = assess(case, data, TODAY)["follow_up"]
    assert follow_up["status"] == "needs_review"
    assert follow_up["promised_reply"] is None
    assert any(issue in message for message in follow_up["issues"])


def test_new_contact_after_resolution_requires_a_reopening(case, data):
    case["activity"].extend([
        {"type": "resolved", "date": "2026-12-06"},
        {"type": "complaint_sent", "date": "2026-12-07"},
    ])
    result = assess(case, data, TODAY)["follow_up"]
    assert result["status"] == "needs_review"
    assert any("without a reopening" in issue for issue in result["issues"])


@pytest.mark.parametrize("private", [
    {"notes": "Fixture private text"},
    {"recipient": "shopper@example.invalid"},
    {"type": "response_received", "promised_reply_by": "2026-12-05"},
])
def test_activity_schema_rejects_unstructured_data_or_wrong_event_fields(case, data, private):
    case["activity"][1].update(private)
    with pytest.raises(CaseError, match="failed schema validation"):
        assess(case, data, TODAY)


def test_follow_up_has_no_effect_on_legal_calculation(case, data):
    legal = read_json(ROOT / "examples" / "us-credit.json")
    expected = assess(legal, data, TODAY)["calculation"]
    legal["activity"] = case["activity"]
    outcome = assess(legal, data, TODAY)
    assert outcome["calculation"] == expected
    assert outcome["follow_up"]["status"] == "needs_review"  # E2 is absent.
