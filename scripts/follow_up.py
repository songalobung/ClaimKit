"""Summarize a user's case activity without interpreting legal deadlines."""
from datetime import date


EVENT_LABELS = {
    "complaint_sent": "Complaint sent",
    "acknowledged": "Acknowledgment received",
    "response_received": "Substantive response received",
    "escalated": "Complaint escalated",
    "resolved": "Resolution recorded",
    "reopened": "Case reopened",
}

EVENT_STATUS = {
    "complaint_sent": "awaiting_reply",
    "acknowledged": "awaiting_reply",
    "response_received": "response_to_review",
    "escalated": "escalated",
    "resolved": "resolved",
    "reopened": "open",
}

NEXT_ACTION = {
    "awaiting_reply": "Keep proof of contact and check for a reply.",
    "response_to_review": "Review the response and record whether it resolved the dispute.",
    "escalated": "Keep proof of escalation and record the next response when it arrives.",
    "resolved": "Keep the written outcome and any proof that the remedy was delivered.",
    "open": "Confirm what remains unresolved before contacting the business again.",
    "needs_review": "Review the flagged events before relying on this follow-up log.",
}


def _activity_issues(events, evidence_ids, as_of):
    issues = []
    previous_day = None
    closed = False
    for index, event in enumerate(events, 1):
        day = date.fromisoformat(event["date"])
        kind = event["type"]
        prefix = f"Event {index}"
        if day > as_of:
            issues.append(f"{prefix} is after the assessment date.")
        if previous_day is not None and day < previous_day:
            issues.append(f"{prefix} is out of chronological order.")
        if event.get("evidence_id") and event["evidence_id"] not in evidence_ids:
            issues.append(f"{prefix} refers to an evidence ID missing from the case.")
        if "promised_reply_by" in event and date.fromisoformat(event["promised_reply_by"]) < day:
            issues.append(f"{prefix} has a promised reply date earlier than the event.")
        if closed and kind != "reopened":
            issues.append(f"{prefix} follows a recorded resolution without a reopening.")
        if kind == "reopened" and not closed:
            issues.append(f"{prefix} reopens a case without a recorded resolution.")
        if kind in {"resolved", "reopened"}:
            closed = kind == "resolved"
        previous_day = day
    return issues


def summarize_follow_up(events, evidence, as_of):
    issues = _activity_issues(events, {item["id"] for item in evidence}, as_of)
    last = events[-1]
    status = "needs_review" if issues else EVENT_STATUS[last["type"]]
    next_action = NEXT_ACTION[status]
    target = None
    if status == "awaiting_reply":
        for event in reversed(events):
            if event["type"] == "complaint_sent" or "promised_reply_by" in event:
                target = event.get("promised_reply_by")
                break
            if event["type"] != "acknowledged":
                break
    reply_target = None
    if target:
        target_day = date.fromisoformat(target)
        relative = "upcoming"
        if target_day < as_of:
            relative = "passed"
            next_action = "Follow up with the business and include proof of the prior complaint."
        elif target_day == as_of:
            relative = "today"
        reply_target = {"date": target, "as_of": relative}
    return {
        "status": status,
        "next_action": next_action,
        "promised_reply": reply_target,
        "issues": issues,
        "events": events,
    }


def follow_up_text(follow_up):
    label = follow_up["status"].replace("_", " ")
    lines = ["PRIVATE CASE FOLLOW-UP", "", f"Status: {label}", follow_up["next_action"]]
    target = follow_up["promised_reply"]
    if target:
        lines.append(f"Business's promised reply date: {target['date']} ({target['as_of']}).")
    lines.extend(follow_up["issues"])
    lines.extend(("", "Recorded activity"))
    for event in follow_up["events"]:
        line = f"{event['date']} | {EVENT_LABELS[event['type']]}"
        if event.get("evidence_id"):
            line += f" | {event['evidence_id']}"
        if event.get("promised_reply_by"):
            line += f" | reply promised by {event['promised_reply_by']}"
        lines.append(line)
    return "\n".join(lines) + "\n"
