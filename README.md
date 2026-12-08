# ClaimKit

ClaimKit is an Apache-2.0 Agent Skill for preparing consumer complaints. It uses a closed case schema, a dated registry of official sources, and offline Python scripts. An agent helps confirm facts and review evidence. The script applies the narrow rules and builds the package.

## Coverage

| Dispute | United States | United Kingdom | Kenya |
|---|---|---|---|
| Refunds and returns | Draft and routing | Standard distance-sale cancellation deadline | Draft and routing |
| Unauthorized charges | Standard covered credit-card billing notice deadline | Draft and routing | Draft and routing |
| Subscriptions | Draft and routing | Draft and routing | Draft and routing |
| Flight cancellations | Potential ticket-price refund for qualifying cases | Draft and routing | Draft and routing |
| Defective products | Draft and routing | Standard short-term rejection deadline | Draft and routing |

All cells include evidence review and complaint drafts. A rule match is preliminary and relies on confirmed inputs. An elapsed date describes only the specific window calculated. The rule registry was reviewed on 2026-12-08. The CLI suppresses stale rules and routes after 90 days. The agent checks official sources again for a live case because the offline CLI cannot detect a change to a law or route.

## Run a synthetic case

Use Python 3.11 or later. From this folder:

```sh
python -m pip install -r requirements.txt
python scripts/generate_case.py examples/us-flight.json --out demo.zip
```

On Windows, `py -3.13` can stand in for `python` if needed. To use the Agent Skill, copy the `claimkit` folder to your host's skill search path or open it as a project and direct the agent to [SKILL.md](SKILL.md). The latter also works for manual evaluation. Host discovery and invocation depend on the client.

The ZIP contains `assessment.json`, a plain-text assessment, an evidence index, a complaint draft and an escalation draft. Use a new output path. The drafts need review and can be edited after extraction. Cases with unsupported calculations still get a package.

Add optional activity entries to your local case JSON to track what happened after a complaint was prepared. Packages with activity include a private `follow-up.txt` showing the latest status, any reply date promised by the business and a suggested next action. See the [follow-up guide](references/follow-up.md).

- `verified_rule_match` means confirmed inputs meet a reviewed calculation in the registry.
- `uncertain` means applicability or an input, source or evidence check remains unresolved.
- `unsupported` means no calculation covers the scenario or a known fact falls outside it. A route may still be available.

## Prepare a local review copy

```sh
python -m pip install -r requirements-pdf.txt
python scripts/redact_sensitive_data.py sample.pdf --out sample.review.txt
```

The PDF dependency is optional for normal case preparation. Redaction is heuristic and requires manual review. The package uses structured facts only and excludes original evidence. See [security and privacy](SECURITY.md) and the [intake reference](references/intake.md).

## Develop and test

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The runtime modules handle evidence checks, rule selection, calendar arithmetic, ticket-price reimbursement, local redaction and package generation. See [contribution guidelines](CONTRIBUTING.md) for extending a rule. GitHub Actions defines a Windows and Ubuntu test matrix.
