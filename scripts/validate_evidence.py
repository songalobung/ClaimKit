"""Check the evidence index and flag disagreements with confirmed intake facts."""
from common import CaseError


def check_evidence(case, expected):
    items = case.get("evidence", [])
    if len({item["id"] for item in items}) != len(items):
        raise CaseError("Evidence IDs must be unique.")
    reviewed = {item["kind"] for item in items if item["status"] == "reviewed"}
    conflicts = []
    dates = case.get("dates", {})
    charge = dates.get("charge_posted")
    statement = dates.get("first_statement_sent")
    if charge and statement and charge > statement:
        conflicts.append("The reported charge posting is later than the statement said to show it.")

    observed_dates = {}
    observed_amount = case.get("amount")
    observed_amount_id = None
    for item in items:
        for field, observed in item.get("observed_dates", {}).items():
            confirmed = dates.get(field)
            if confirmed is not None and confirmed != observed:
                conflicts.append(f"Evidence {item['id']} conflicts with the confirmed date for {field}.")
            elif field in observed_dates:
                earlier_value, earlier_id = observed_dates[field]
                if earlier_value != observed:
                    conflicts.append(f"Evidence {item['id']} and {earlier_id} disagree on {field}.")
            else:
                observed_dates[field] = (observed, item["id"])
        if "observed_amount" in item:
            if observed_amount is None:
                observed_amount, observed_amount_id = item["observed_amount"], item["id"]
            elif item["observed_amount"] != observed_amount:
                other = f"evidence {observed_amount_id}" if observed_amount_id else "the confirmed amount"
                conflicts.append(f"Evidence {item['id']} conflicts with {other}.")
    public_items = [{key: item[key] for key in ("id", "kind", "status")} for item in items]
    return {"items": public_items, "not_reviewed": sorted(set(expected) - reviewed)}, reviewed, conflicts
