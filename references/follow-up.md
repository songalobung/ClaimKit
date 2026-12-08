# Case follow-up

Keep your case JSON in a private local directory. To refresh a case, append activity to that copy and generate a new ZIP. The follow-up log works even when a legal calculation is unavailable.

Record only actions already taken. Use ISO dates in chronological order, and enter same-day actions in the order they occurred.

| Activity type | When to record it |
|---|---|
| complaint_sent | You sent a complaint or a new follow-up to the business. |
| acknowledged | The business confirmed receipt. |
| response_received | You received a substantive decision or response. |
| escalated | You sent the dispute to an escalation channel. |
| resolved | You confirmed the case is resolved. |
| reopened | You reopened the case after recording a resolution. |

Each entry has a date and type. You can reference an existing evidence ID and record a reply date the business actually promised when you sent the complaint or received an acknowledgment. A new complaint entry starts a new waiting period. An acknowledgment without a new promise carries forward the prior reply date. A response, escalation or resolution clears the active reply target.

Open the private follow-up text file to review the suggested next action and any flags. The reply target describes a business commitment. Legal deadlines remain in the assessment and use the independent rule checks. Keep the follow-up file private when sharing a complaint package.

See the [synthetic subscription follow-up](../examples/ke-subscription-follow-up.json) and the [case schema](../schemas/case.schema.json).
