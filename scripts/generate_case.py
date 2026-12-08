"""Generate a local ZIP with an assessment and editable complaint drafts."""
import argparse
import io
import json
import zipfile
from datetime import date
from pathlib import Path

from calculate_compensation import airfare_refund
from calculate_deadlines import deadline_result, kenya_nominal_date
from common import CaseError, ROOT, read_json, registry, validate, write_new
from follow_up import follow_up_text, summarize_follow_up
from validate_evidence import check_evidence

# A maintenance window, not a statement about when each law took effect.
MAX_REVIEW_AGE_DAYS = 90
EARLIEST_MVP_DATE = date(2025, 1, 1)
LATEST_MVP_DATE = date(2099, 12, 31)
DEADLINE_LABELS = {
    "credit_notice": "Standard written notice receipt deadline",
    "distance_notice": "Standard deadline to communicate cancellation",
    "defect_notice": "Standard short-term rejection deadline",
    "ke_payment_complaint": "Standard filing date with the payment service provider",
}
NOTICE_DRAFT_GUIDANCE = {
    "credit_notice": (
        "If you intend this letter to be the written billing-error notice, identify the account "
        "as required by the issuer and include the type, date, amount and reason for the alleged "
        "error. Use the designated billing-inquiries address or an electronic method the issuer accepts."
    ),
    "distance_notice": (
        "If you are exercising the cancellation right, clearly state that you are cancelling the "
        "identified contract and keep evidence of when you communicated it to the trader."
    ),
    "defect_notice": (
        "If you are exercising the short-term right to reject, clearly tell the trader you are "
        "rejecting the identified goods and treating the contract as at an end."
    ),
    "ke_payment_complaint": (
        "File promptly through the provider's official complaint channel. This date applies "
        "to the verified working-day scenario only. Keep proof of filing and acknowledgment."
    ),
}


def current(source, as_of):
    age = (as_of - date.fromisoformat(source["reviewed_on"])).days
    return 0 <= age <= MAX_REVIEW_AGE_DAYS


def assess(case, data, as_of, *, withhold_rule=False, withhold_route=False):
    validate(case, "case")
    dispute = data["disputes"].get(case["dispute_type"], {})
    evidence, reviewed, conflicts = check_evidence(case, dispute.get("evidence", []))
    result = {
        "schema_version": 1,
        "case_id": case["case_id"],
        "jurisdiction": case["jurisdiction"],
        "dispute_type": case["dispute_type"],
        "assessment_date": as_of.isoformat(),
        "status": "unsupported",
        "reasons": [],
        "evidence": evidence,
        "timeline": case.get("dates", {}) if case.get("facts_confirmed") and not conflicts else {},
        "calculation": None,
        "legal_source": None,
        "escalation": None,
    }
    if case.get("activity"):
        result["follow_up"] = summarize_follow_up(case["activity"], evidence["items"], as_of)
    reasons = result["reasons"]
    country = data["jurisdictions"].get(case["jurisdiction"], {})
    entry = country.get(case["dispute_type"])
    if entry is None:
        reasons.extend(["The jurisdiction or dispute type is outside the MVP.", *conflicts])
        return result
    if not case.get("jurisdiction_confirmed"):
        result["status"] = "uncertain"
        reasons.extend(["Confirm the applicable jurisdiction before using this route.", *conflicts])
        return result
    route_issue = None
    if withhold_route:
        route_issue = "The official escalation route could not be confirmed for this case."
    elif not current(entry["route"], as_of):
        route_issue = "The escalation source requires a current review."
    route_is_current = route_issue is None
    if route_is_current:
        result["escalation"] = {key: entry[key] for key in ("recipient", "route", "route_note")}

    if "rule" not in entry:
        reasons.extend(["This scenario has complaint preparation and no automated legal calculation.", *conflicts])
        if route_issue:
            reasons.append(route_issue)
        return result

    rule = data["rules"][entry["rule"]]
    if withhold_rule:
        reasons.append("The official rule could not be confirmed for this case.")
    elif all(current(source, as_of) for source in [rule["source"], *rule.get("supporting_sources", [])]):
        result["legal_source"] = rule["source"]
        if rule.get("supporting_sources"):
            result["supporting_sources"] = rule["supporting_sources"]
    else:
        reasons.append("The calculation source requires a current review.")

    if not case.get("facts_confirmed"):
        reasons.append("Confirm the case facts against reviewed evidence.")
    reasons.extend(conflicts)
    facts = case.get("facts", {})
    outside_scope = False
    for fact in rule["facts"]:
        if fact not in facts:
            reasons.append(f"Unconfirmed condition: {fact}.")
        elif not facts[fact]:
            outside_scope = True
            reasons.append(f"Condition outside this calculation's scope: {fact}.")
    for kind in sorted(set(rule["evidence"]) - reviewed):
        reasons.append(f"Review evidence of type {kind}.")
    dates = {}
    for key in rule["dates"]:
        if key not in case.get("dates", {}):
            reasons.append(f"Missing date: {key}.")
            continue
        value = date.fromisoformat(case["dates"][key])
        if not EARLIEST_MVP_DATE <= value <= min(as_of, LATEST_MVP_DATE):
            reasons.append(f"Date outside the supported timeline or after assessment: {key}.")
        dates[key] = value

    kind = rule["calculation"]
    amount = case.get("amount")
    if kind == "airfare_refund" and (not amount or amount["currency"] != "USD"):
        reasons.append("Confirm a positive USD ticket-only price from the receipt.")
    if kind == "ke_payment_complaint" and "payment_service_occurrence" in dates:
        occurrence = dates["payment_service_occurrence"]
        if EARLIEST_MVP_DATE <= occurrence <= min(as_of, LATEST_MVP_DATE):
            nominal_date = kenya_nominal_date(occurrence)
            if nominal_date.weekday() >= 5:
                reasons.append("The nominal filing date falls on a weekend. Check excluded-day rules manually.")
            elif case.get("ke_verified_working_day") != nominal_date.isoformat():
                reasons.append("Verify the nominal filing day against Kenyan public holidays and official non-working days.")
        if not any(
            item["kind"] == "statement" and item["status"] == "reviewed"
            and item.get("observed_dates", {}).get("payment_service_occurrence") == occurrence.isoformat()
            for item in case.get("evidence", [])
        ):
            reasons.append("Confirm the occurrence date against the reviewed payment record.")
    blocked = bool(reasons)
    if route_issue:
        reasons.append(route_issue)
    if blocked:
        result["status"] = "unsupported" if outside_scope and case.get("facts_confirmed") and not conflicts else "uncertain"
        return result
    if kind == "airfare_refund":
        result["calculation"] = airfare_refund(amount)
    else:
        result["calculation"] = deadline_result(kind, dates, as_of)
    result["status"] = "verified_rule_match"
    reasons.append("Matches a reviewed rule on the confirmed facts supplied. Check applicability and evidence before relying on it.")
    return result


def _assessment_text(result):
    lines = [f"Assessment: {result['status']}", *result["reasons"]]
    calculation = result["calculation"]
    if calculation:
        if calculation["kind"] == "airfare_refund":
            money = calculation["potential_refund"]
            whole, fractional = divmod(money["minor_units"], 100)
            lines.append(f"Potential ticket-price refund: {money['currency']} {whole}.{fractional:02d}.")
        else:
            kind = calculation["kind"]
            label = DEADLINE_LABELS[kind]
            lines.append(f"{label}: {calculation['deadline']} ({calculation['as_of'].replace('_', ' ')}).")
            lines.append(NOTICE_DRAFT_GUIDANCE[kind])
    if result["legal_source"]:
        source = result["legal_source"]
        lines.append(f"Rule source: {source['title']} ({source['url']}), reviewed {source['reviewed_on']}.")
    for source in result.get("supporting_sources", []):
        lines.append(f"Supporting source: {source['title']} ({source['url']}), reviewed {source['reviewed_on']}.")
    if result["escalation"]:
        route = result["escalation"]
        lines.append(route["route_note"])
        lines.append(f"Route source: {route['route']['url']}")
    if "follow_up" in result:
        status = result["follow_up"]["status"].replace("_", " ")
        lines.append(f"Case follow-up: {status}. See follow-up.txt for the activity log.")
    return "\n".join(lines) + "\n"


def build_package(case, data, as_of, *, withhold_rule=False, withhold_route=False):
    result = assess(case, data, as_of, withhold_rule=withhold_rule, withhold_route=withhold_route)
    validate(result, "assessment")
    dispute = data["disputes"].get(case["dispute_type"], {})
    route = result["escalation"]
    evidence = result["evidence"]
    evidence_lines = [f"{item['id']} | {item['kind']} | {item['status']}" for item in evidence["items"]]
    missing = ", ".join(evidence["not_reviewed"]) or "None from the standard checklist"
    evidence_lines += [f"\nEvidence still to review: {missing}.", "Attach only copies you have reviewed and redacted for the recipient."]
    timeline = sorted(result["timeline"].items(), key=lambda item: (item[1], item[0]))
    template_data = {
        "recipient": route["recipient"] if route else "[confirm recipient]",
        "topic": dispute.get("label", "Consumer complaint").lower(),
        "request": dispute.get("request", "Please review this matter and respond in writing."),
        "evidence_ids": ", ".join(item["id"] for item in evidence["items"] if item["status"] == "reviewed") or "[add reviewed evidence]",
        "channel": route["route"]["title"] if route else "[confirm escalation channel]",
        "timeline": "\n".join(f"{key.replace('_', ' ').capitalize()}: {value}" for key, value in timeline) or "[add confirmed event dates]",
    }
    files = {
        "assessment.json": json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        "assessment.txt": _assessment_text(result),
        "evidence-index.txt": "\n".join(evidence_lines) + "\n",
    }
    if "follow_up" in result:
        files["follow-up.txt"] = follow_up_text(result["follow_up"])
    for name in ("complaint-draft.txt", "escalation-draft.txt"):
        template = (ROOT / "assets" / "complaint-templates" / name).read_text(encoding="utf-8")
        files[name] = template.format_map(template_data)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return output.getvalue(), result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--out", required=True, type=Path, help="New local ZIP path. Existing files are preserved.")
    parser.add_argument("--withhold-rule", action="store_true", help="Suppress an independently unconfirmed calculation.")
    parser.add_argument("--withhold-route", action="store_true", help="Suppress an independently unconfirmed escalation route.")
    args = parser.parse_args()
    try:
        if args.out.suffix.lower() != ".zip":
            raise CaseError("Choose a .zip output path.")
        output, result = build_package(
            read_json(args.case), registry(), date.today(),
            withhold_rule=args.withhold_rule, withhold_route=args.withhold_route,
        )
        write_new(args.out, output)
    except FileExistsError:
        parser.exit(2, "Error: The output already exists. Choose a new path.\n")
    except OSError:
        parser.exit(2, "Error: Could not read the input or write the local package.\n")
    except CaseError as exc:
        parser.exit(2, f"Error: {exc}\n")
    print(f"Wrote case package ({result['status']}).")


if __name__ == "__main__":
    main()
