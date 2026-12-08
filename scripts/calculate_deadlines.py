"""Calendar-day arithmetic for supported notice windows."""
from datetime import date, timedelta


def kenya_nominal_date(occurrence):
    return occurrence + timedelta(days=15)


def deadline_result(kind, dates, as_of):
    if kind == "credit_notice":
        deadline = dates["first_statement_sent"] + timedelta(days=60)
    elif kind == "distance_notice":
        deadline = dates["goods_received"] + timedelta(days=14)
    elif kind == "defect_notice":
        anchor = max(dates["goods_delivered"], dates["ownership_transferred"])
        deadline = anchor + timedelta(days=30)
    elif kind == "ke_payment_complaint":
        deadline = kenya_nominal_date(dates["payment_service_occurrence"])
    else:
        raise ValueError("Unrecognized deadline calculation.")
    status = "upcoming"
    if as_of == deadline:
        status = "due_today"
    elif as_of > deadline:
        status = "elapsed"
    return {"kind": kind, "deadline": deadline.isoformat(), "as_of": status}
