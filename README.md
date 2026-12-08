# ClaimKit

**Prepare a consumer complaint with a clear timeline, an evidence checklist, and editable drafts.**

ClaimKit is an open-source Agent Skill and Python CLI for consumer disputes in the United States, United Kingdom, and Kenya. It helps you organize what happened, identify a possible escalation route, and apply a small set of calculations backed by official sources.

[![Tests](https://github.com/songalobung/ClaimKit/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/songalobung/ClaimKit/actions/workflows/tests.yml)

[Quickstart](#quickstart) · [Coverage](#coverage) · [How it works](#how-it-works) · [Contributing](#contributing)

Prefer a form or an integration? Try the [local browser workbench](web/README.md) or [MCP server](references/mcp.md).

## Quickstart

### Run a sample case

Clone the repository or download its source. From the repository root, use Python 3.11 or later to run the synthetic US flight cancellation example.

```sh
python -m pip install -r requirements.txt
python scripts/generate_case.py examples/us-flight.json --out demo.zip
```

Open `demo.zip` to see the assessment, evidence index, complaint draft, and escalation draft. The sample models a USD 650 unused ticket. To run it again, choose a new output filename. [Sample case JSON](examples/us-flight.json)

### Use ClaimKit with an agent

For Codex, copy the `claimkit` folder into your project’s `.agents/skills/` directory, then open a new Codex session in that project and invoke `$claimkit`. You can also open the repository and direct an agent to its skill instructions. Start with a synthetic case or a redacted summary of the facts. [Agent Skill instructions](SKILL.md) · [Intake and privacy guide](references/intake.md)

## Coverage

Each dispute type includes an evidence checklist and draft package. The table shows where the MVP can also calculate a deadline or estimate a refund.

| Dispute | United States | United Kingdom | Kenya |
| --- | --- | --- | --- |
| Refunds and returns | Complaint preparation | Standard distance-sale cancellation deadline | Complaint preparation |
| Unauthorized charges | Standard billing-error notice deadline for covered credit cards | Complaint preparation | Standard filing date for covered payment services when the final working day is verified |
| Subscriptions | Complaint preparation | Complaint preparation | Complaint preparation |
| Flight cancellations | Potential ticket-price refund in qualifying cases | Complaint preparation | Complaint preparation |
| Defective products | Complaint preparation | Standard short-term rejection deadline in qualifying cases | Complaint preparation |

[United States reference](references/jurisdictions/us.md) · [United Kingdom reference](references/jurisdictions/uk.md) · [Kenya reference](references/jurisdictions/ke.md)

## How it works

1. **Record the facts.** Confirm the jurisdiction and dispute type, add relevant dates and amounts, and record which evidence you reviewed. [Case schema](schemas/case.schema.json)
2. **Check the assessment.** ClaimKit calculates an outcome only when the required facts and evidence match a reviewed rule. Missing or conflicting inputs return `uncertain`. Cases outside the calculation’s scope return `unsupported` and may still have a complaint route. [Official source registry](references/registry.json) · [Assessment schema](schemas/assessment.schema.json)
3. **Review the drafts.** Use the evidence index to choose what to attach, fill in necessary details, and submit the complaint yourself. If you record activity in the case JSON, the ZIP also includes a private `follow-up.txt` with the latest status and any reply date promised by the business. [Follow-up guide](references/follow-up.md)

The offline CLI uses the dated source registry and withholds rules and routes after 90 days without review. For a live case, the agent rechecks the official source and whether it applies. A calculated date describes the specific window named in the assessment. Review the draft and its assumptions before relying on it. [Source maintenance](references/source-maintenance.md)

## Privacy

The CLI processes local files and makes no network requests. The case ZIP uses structured facts and evidence IDs, while original documents stay with you. Case dates, amounts, and follow-up entries can still be sensitive.

For a text-based PDF, install the optional PDF dependency and generate a separate text copy for review. Review it manually for identifiers the pattern-based redaction may miss. [Security and privacy guidance](SECURITY.md)

```sh
python -m pip install -r requirements-pdf.txt
python scripts/redact_sensitive_data.py sample.pdf --out sample.review.txt
```

## Contributing

Run the test suite before submitting a change. GitHub Actions tests Windows and Ubuntu with Python 3.11 and 3.13. Use synthetic fixtures, and include the official source, scope, and boundary tests when adding a rule. [Contribution guide](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## License

Apache License 2.0. Copyright 2026 @songalobung. [License](LICENSE) · [Notice](NOTICE)
