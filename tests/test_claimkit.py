import io
import json
import subprocess
import sys
import zipfile
from datetime import date, timedelta

import pytest
from jsonschema import Draft202012Validator

from calculate_deadlines import deadline_result
from common import CaseError, ROOT, read_json, registry, validate
from generate_case import MAX_REVIEW_AGE_DAYS, assess, build_package
from redact_sensitive_data import redact, review_copy

AS_OF = date(2026, 12, 8)


@pytest.fixture
def data():
    return registry()


def example(name):
    return read_json(ROOT / "examples" / f"{name}.json")


@pytest.mark.parametrize(("name", "deadline", "status"), [
    ("us-credit", "2026-12-08", "due_today"),
    ("uk-return", "2026-12-14", "upcoming"),
    ("uk-defect", "2026-12-22", "upcoming"),
])
def test_verified_calendar_rules(data, name, deadline, status):
    result = assess(example(name), data, AS_OF)
    validate(result, "assessment")
    assert result["status"] == "verified_rule_match"
    assert result["calculation"]["deadline"] == deadline
    assert result["calculation"]["as_of"] == status
    assert result["legal_source"]["url"].startswith("https://")



@pytest.mark.parametrize(("name", "today", "expected"), [
    ("us-credit", AS_OF + timedelta(days=1), "elapsed"),
    ("uk-return", date(2026, 12, 14), "due_today"),
    ("uk-defect", date(2026, 12, 23), "elapsed"),
])
def test_inclusive_boundary(data, name, today, expected):
    assert assess(example(name), data, today)["calculation"]["as_of"] == expected


def test_calendar_handles_leap_day():
    result = deadline_result("distance_notice", {"goods_received": date(2028, 2, 29)}, date(2028, 3, 14))
    assert result["deadline"] == "2028-03-14"
    assert result["as_of"] == "due_today"


def test_ticket_refund_is_exact_integer(data):
    case = example("us-flight")
    case["amount"]["minor_units"] = 65000.0
    package, result = build_package(case, data, AS_OF)
    amount = result["calculation"]["potential_refund"]
    assert amount == {"currency": "USD", "minor_units": 65000}
    assert type(amount["minor_units"]) is int
    with zipfile.ZipFile(io.BytesIO(package)) as exported:
        assert b"USD 650.00" in exported.read("assessment.txt")


@pytest.mark.parametrize(("field", "value"), [
    ("no_alternative_accepted", False),
    ("airline_canceled", False),
    ("ticket_wholly_unused", False),
    ("no_prior_refund", False),
])
def test_known_airfare_exclusions(data, field, value):
    case = example("us-flight")
    case["facts"][field] = value
    result = assess(case, data, AS_OF)
    assert result["status"] == "unsupported"
    assert result["calculation"] is None


def test_wrong_airfare_currency(data):
    case = example("us-flight")
    case["amount"]["currency"] = "KES"
    assert assess(case, data, AS_OF)["status"] == "uncertain"


@pytest.mark.parametrize(("name", "field"), [
    ("us-credit", "first_statement_transmitted"),
    ("uk-return", "required_cancellation_information_provided"),
    ("uk-defect", "no_repair_or_replacement_requested_or_agreed"),
])
def test_missing_fact_and_out_of_scope_fact_differ(data, name, field):
    case = example(name)
    del case["facts"][field]
    assert assess(case, data, AS_OF)["status"] == "uncertain"
    case["facts"][field] = False
    result = assess(case, data, AS_OF)
    assert result["status"] == "unsupported"
    assert result["calculation"] is None


def test_future_and_old_anchors(data):
    case = example("uk-return")
    for value in ("2026-12-09", "2020-01-01"):
        case["dates"]["goods_received"] = value
        assert assess(case, data, AS_OF)["calculation"] is None


def test_portable_registry_covers_all_fifteen_pairs(data):
    for country, routes in data["jurisdictions"].items():
        assert set(routes) == set(data["disputes"])
        for dispute, route in routes.items():
            minimal = {
                "schema_version": 1, "case_id": "CK-0100",
                "jurisdiction": country, "dispute_type": dispute, "jurisdiction_confirmed": True,
            }
            result = assess(minimal, data, AS_OF)
            assert result["escalation"]["route"] == route["route"]
            assert result["calculation"] is None
            assert result["status"] == ("uncertain" if "rule" in route else "unsupported")


@pytest.mark.parametrize("name", ["ke-defect", "ke-subscription"])
def test_kenya_has_evidence_and_drafts(data, name):
    package, result = build_package(example(name), data, AS_OF)
    assert result["status"] == "unsupported"
    assert result["escalation"]["route"]["url"] == "https://cak.go.ke/consumer-protection"
    with zipfile.ZipFile(io.BytesIO(package)) as files:
        assert b"DRAFT FOR REVIEW" in files.read("escalation-draft.txt")
        assert b"cancellation record" in files.read("complaint-draft.txt") or name == "ke-defect"


@pytest.mark.parametrize(("field", "value", "status"), [
    ("jurisdiction", "CA", "unsupported"),
    ("dispute_type", "other", "unsupported"),
    ("jurisdiction_confirmed", False, "uncertain"),
])
def test_scope_and_jurisdiction(data, field, value, status):
    case = example("uk-return")
    case[field] = value
    result = assess(case, data, AS_OF)
    assert result["status"] == status
    assert result["legal_source"] is result["escalation"] is result["calculation"] is None


def test_source_age_boundary_and_future_review(data):
    case = example("us-credit")
    assert assess(case, data, AS_OF + timedelta(days=MAX_REVIEW_AGE_DAYS))["calculation"]
    for today in (AS_OF + timedelta(days=MAX_REVIEW_AGE_DAYS + 1), AS_OF - timedelta(days=1)):
        result = assess(case, data, today)
        assert result["status"] == "uncertain"
        assert result["legal_source"] is result["escalation"] is result["calculation"] is None


def test_live_source_withholding_is_independent(data):
    case = example("us-flight")
    result = assess(case, data, AS_OF, withhold_rule=True)
    assert result["legal_source"] is result["calculation"] is None
    assert result["escalation"]
    result = assess(case, data, AS_OF, withhold_route=True)
    assert result["calculation"] and result["escalation"] is None


def test_contradictory_evidence_blocks_calculation(data):
    case = example("us-credit")
    case["evidence"][0]["observed_dates"] = {"first_statement_sent": "2026-10-08"}
    result = assess(case, data, AS_OF)
    assert result["status"] == "uncertain"
    assert result["calculation"] is None
    assert result["timeline"] == {}
    assert any("conflicts" in reason for reason in result["reasons"])


def test_reported_evidence_does_not_count_as_reviewed(data):
    case = example("us-flight")
    case["evidence"][0]["status"] = "reported"
    result = assess(case, data, AS_OF)
    assert result["calculation"] is None
    assert "booking" in result["evidence"]["not_reviewed"]


def test_evidence_conflict_without_a_confirmed_value(data):
    case = example("us-flight")
    case["evidence"][0]["observed_dates"] = {"purchase": "2026-11-12"}
    case["evidence"][1]["observed_dates"] = {"purchase": "2026-11-13"}
    result = assess(case, data, AS_OF)
    assert result["calculation"] is None
    assert any("disagree on purchase" in reason for reason in result["reasons"])


def test_charge_cannot_post_after_the_first_statement_showing_it(data):
    case = example("us-credit")
    case["dates"]["charge_posted"] = "2026-10-10"
    result = assess(case, data, AS_OF)
    assert result["calculation"] is None and result["timeline"] == {}


def test_export_excludes_evidence_observations_and_uses_fixed_entries(data):
    case = example("us-flight")
    case["evidence"][0]["observed_dates"] = {"flight_canceled": "2026-11-22"}
    package, result = build_package(case, data, AS_OF)
    assert result["timeline"] == {"flight_canceled": "2026-11-22"}
    with zipfile.ZipFile(io.BytesIO(package)) as files:
        assert set(files.namelist()) == {
            "assessment.json", "assessment.txt", "complaint-draft.txt",
            "escalation-draft.txt", "evidence-index.txt",
        }
        exported = json.loads(files.read("assessment.json"))
        assert exported == result
        assert "observed_dates" not in exported["evidence"]["items"][0]
        assert b"Flight canceled: 2026-11-22" in files.read("complaint-draft.txt")


@pytest.mark.parametrize("name", ["case", "jurisdiction", "assessment"])
def test_schema_is_valid_draft_2020_12(name):
    Draft202012Validator.check_schema(read_json(ROOT / "schemas" / f"{name}.schema.json"))


@pytest.mark.parametrize(("field", "value"), [
    ("case_id", "../secret"),
    ("case_id", "CK-0123\n"),
    ("schema_version", True),
    ("contact", "private@example.invalid"),
    ("dates", {"goods_received": "2026-02-30"}),
    ("amount", {"currency": "USD", "minor_units": 500.25}),
    ("evidence", [{"id": "E1", "kind": "receipt", "status": "reviewed", "path": "../original.pdf"}]),
])
def test_malformed_or_private_input_is_rejected(data, field, value):
    case = example("uk-return")
    case[field] = value
    with pytest.raises(CaseError, match="failed schema validation"):
        assess(case, data, AS_OF)


def test_duplicate_ids_and_json_properties_are_rejected(data, tmp_path):
    case = example("ke-defect")
    case["evidence"].append(case["evidence"][0])
    with pytest.raises(CaseError, match="unique"):
        assess(case, data, AS_OF)
    dup = tmp_path / "duplicate.json"
    dup.write_text('{"case_id":"CK-0001","case_id":"CK-0002"}', encoding="utf-8")
    with pytest.raises(CaseError, match="duplicate property"):
        read_json(dup)


def test_redaction_keeps_date_and_amount_but_masks_common_secrets():
    source = (
        "2026-12-08 USD 650.00\n"
        "Card: 4111\u200b 1111 1111 1111\n"
        "Email shopper@example.invalid\n"
        "Phone +254 712 345 678\n"
        "OTP: 012345\n"
        "PNR: A1B2C3\n"
        "https://example.invalid/session?key=secret"
    )
    output = redact(source)
    assert "2026-12-08 USD 650.00" in output
    for private in ("4111", "shopper@", "254", "012345", "A1B2C3", "key=secret"):
        assert private not in output


def test_pdf_extraction_redacts_and_rejects_image_only_or_empty_pdf(tmp_path):
    import pymupdf

    source = tmp_path / "fixture.pdf"
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), "Synthetic receipt. Contact: shopper@example.invalid")
        document.save(source)
    result = review_copy(source)
    assert "Synthetic receipt" in result
    assert "[email removed]" in result
    blank = tmp_path / "blank.pdf"
    with pymupdf.open() as document:
        document.new_page()
        document.save(blank)
    with pytest.raises(CaseError, match="no selectable text"):
        review_copy(blank)


def test_cli_generates_and_preserves_existing_output(tmp_path):
    output = tmp_path / "package.zip"
    cmd = [
        sys.executable, str(ROOT / "scripts" / "generate_case.py"),
        str(ROOT / "examples" / "us-flight.json"), "--out", str(output),
        "--withhold-rule", "--withhold-route",
    ]
    first = subprocess.run(cmd, capture_output=True, text=True)
    assert first.returncode == 0, first.stderr
    original = output.read_bytes()
    with zipfile.ZipFile(output) as archive:
        assessment = json.loads(archive.read("assessment.json"))
        assert assessment["calculation"] is None and assessment["escalation"] is None
    second = subprocess.run(cmd, capture_output=True, text=True)
    assert second.returncode == 2
    assert output.read_bytes() == original


def test_cli_validation_errors_do_not_echo_submitted_data(tmp_path):
    source = tmp_path / "invalid.json"
    source.write_text('{"secret":"DO-NOT-ECHO"}', encoding="utf-8")
    output = tmp_path / "case.zip"
    result = subprocess.run([
        sys.executable, str(ROOT / "scripts" / "generate_case.py"),
        str(source), "--out", str(output),
    ], capture_output=True, text=True)
    assert result.returncode == 2
    assert "DO-NOT-ECHO" not in result.stderr + result.stdout
    assert not output.exists()
