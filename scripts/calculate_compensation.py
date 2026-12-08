"""Potential ticket-price reimbursement for cases within the verified DOT scope."""


def airfare_refund(amount):
    return {
        "kind": "airfare_refund",
        "potential_refund": {"currency": amount["currency"], "minor_units": int(amount["minor_units"])},
    }
