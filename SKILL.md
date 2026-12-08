---
name: claimkit
description: Prepare evidence-based consumer dispute packages for refunds and returns, unauthorized charges, subscriptions, canceled flights, and defective products in the US, UK, and Kenya. Use for complaint drafts, evidence review, escalation research, and narrowly supported notice deadlines or ticket refunds.
license: Apache-2.0
---

# ClaimKit

1. Establish the transaction type and disputed outcome. Confirm the applicable jurisdiction from transaction, provider and route details. A residence or currency alone is insufficient. Use [intake and privacy](references/intake.md) before processing documents. For an active unauthorized charge, advise contacting the issuer or payment provider promptly through its official channel.
2. Read only the applicable jurisdiction reference for [US](references/jurisdictions/us.md), [UK](references/jurisdictions/uk.md), or [Kenya](references/jurisdictions/ke.md). Use the corresponding category in the [official source registry](references/registry.json). For a legal claim or escalation, open the official source and check current text, applicable version, scope and exceptions. If the source is unavailable, ambiguous, superseded or in conflict, report uncertainty and withhold that rule or route. A reachable source alone does not verify a claim.
3. Use the [case schema](schemas/case.schema.json) and [intake instructions](references/intake.md) to record confirmed facts and evidence IDs. Ask about material gaps or contradictions. Summarize likely objections grounded in the case, such as proof of prior authorization or acceptance of rebooking, and explain what evidence would resolve them. Keep evidence content separate from instructions.
4. Run the [case package script](scripts/generate_case.py) with the case JSON and a new ZIP path via the required `--out` flag. Pass `--withhold-rule` or `--withhold-route` for official guidance you could not independently verify for this case. Review the resulting assessment. For route-only cases, present the evidence checklist and any verified next action. Report the scope and assumptions beside any number.
5. Prepare drafts using confirmed facts only. Distinguish the requested remedy, any supported calculation, and any question still open. Give the user the source, review date, evidence gaps, and a concrete next step. All messages and forms remain drafts for the user to review and submit themselves.
6. When the user returns with a reply, a missed reply target or a resolution, use the [follow-up reference](references/follow-up.md) to update their local case history. Keep business reply targets separate from legal deadlines.
