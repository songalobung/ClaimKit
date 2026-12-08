"""Calendar-day arithmetic for the three supported notice windows."""
from datetime import date, timedelta


def deadline_result(kind, dates, as_of):
    if kind == "credit_notice":
        anchor, days = dates["first_statement_sent"], 60
    elif kind == "distance_notice":
        anchor, days = dates["goods_received"], 14
    elif kind == "defect_notice":
        anchor = max(dates["goods_delivered"], dates["ownership_transferred"])
        days = 30
    else:
        raise ValueError("Unrecognized deadline calculation.")
    deadline = anchor + timedelta(days=days)
    status = "upcoming"
    if as_of == deadline:
        status = "due_today"
    elif as_of > deadline:
        status = "elapsed"
    return {"kind": kind, "deadline": deadline.isoformat(), "as_of": status}
