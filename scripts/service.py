"""Invoke the shared engine from interactive entry points."""
from datetime import date

from common import registry, validate
from generate_case import assess, build_package


def run_case(case, rule_source_checked=False, route_source_checked=False, *, package=False):
    options = {
        "withhold_rule": not rule_source_checked,
        "withhold_route": not route_source_checked,
    }
    data = registry()
    if package:
        return build_package(case, data, date.today(), **options)
    assessment = assess(case, data, date.today(), **options)
    validate(assessment, "assessment")
    return assessment
