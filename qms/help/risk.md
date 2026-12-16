The risk register under **Risk** holds every hazard (HAZ-001 and so on) for each device, scored before and after risk controls. Score = severity × probability, each on a 1–5 scale.

| Score | Level | What it means |
| --- | --- | --- |
| 1–4 | Acceptable (green) | Can be accepted as it is |
| 5–9 | Reduce as far as possible (amber) | Add controls; accepting it needs a benefit-risk rationale |
| 10–25 | Unacceptable (red) | Must be reduced; accepting it needs a benefit-risk rationale |

| Severity |  | Probability |  |
| --- | --- | --- | --- |
| 1 | Negligible | 1 | Improbable |
| 2 | Minor | 2 | Remote |
| 3 | Serious | 3 | Occasional |
| 4 | Critical | 4 | Probable |
| 5 | Catastrophic | 5 | Frequent |

These are the default thresholds. Your administrator can change them to match your risk management plan; check they agree before relying on the colours.

## Add and control a hazard

1. **Risk → New hazard**. Choose the device, then describe the hazard, the sequence of events, the hazardous situation and the harm, choose the software item involved, then score severity and probability before controls.
2. **Add control** for each risk control. Choose its type (inherent safety by design, protective measure, or information for safety) and link the Change Request that implements it.
3. When a control is proven to work, add the verification evidence and tick **Verified**.
4. Score the residual severity and probability.

## Post-market reports to review

Open post-market reports that state harm, or a high or critical severity, are listed at the top of the risk register. Check each against the hazards: add or update a hazard if it reveals a new risk or a higher probability or severity. The outcome is recorded when the report is closed.

## Clinical safety review

Before QA can accept a hazard's residual risk, the device's Clinical Safety Officer reviews it and signs the **Clinical safety review** (DCB0129). It can be signed once the residual risk is scored, every control is verified and, where needed, the benefit-risk rationale is written. The review covers the hazard as it stands: any later change to the hazard or its controls needs a new review. The Clinical Safety Officer who signs the review can't also accept the risk.

## Accept the residual risk

QA accepts the residual risk with a signature. The **Next steps** panel lists anything that still blocks acceptance:

- residual risk not scored;
- no controls, when the initial risk wasn't acceptable;
- any control not yet verified;
- residual risk above acceptable without a benefit-risk rationale.

To change an accepted hazard, click **Edit**, make the change, and give the reason, for example a new complaint. Saving reopens the hazard, so QA must accept the changed risk again; the reason is kept in the audit trail. A hazard that no longer applies can be retired with a signed reason, after which it can't be changed.
