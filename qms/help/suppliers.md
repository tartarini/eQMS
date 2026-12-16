## Suppliers

**Suppliers** lists every company whose product or service affects any of your devices, such as cloud hosting, AI model vendors, component suppliers and data partners. The list is shared by all devices; say in **Scope** which devices rely on each supplier.

New suppliers start as *Proposed* and can't be relied on until QA records a signed evaluation. Each supplier is due for re-evaluation after its interval (12 months by default) and appears on the dashboard when overdue.

Record the **purchasing information** for each supplier (ISO 13485 7.4.2): what is bought, the acceptance requirements, the certifications and qualifications the supplier must hold, whether they have agreed to notify changes before making them, and how what is received is verified (7.4.3).

## Supplier agreements

Under **Agreements**, QA records quality agreements, data processing agreements and contracts, with the date signed and the expiry date. Agreements expiring within 60 days are flagged amber; expired ones red. A high-criticality supplier with no quality agreement in date is flagged at evaluation.

## Supplier performance

When a nonconformity or CAPA is caused by a supplier's product or service, choose the supplier on the record. The supplier page shows a **Performance** summary since the last evaluation: nonconformities and CAPAs (and how many are open) and the state of its agreements. The analysis page shows nonconformities and CAPAs by supplier.

## Evaluate a supplier

QA only.

1. Open the supplier and review the evidence: certificates, audit reports, questionnaires, contracts and the performance summary. The summary is added to your signed evaluation.
2. Under **Evaluate**, choose the outcome: *Approved*, *Conditionally approved* (state the conditions) or *Disqualified*.
3. Summarise the evidence and your conclusion in the notes, enter your password or signing PIN, and save. The next evaluation date is set from the interval.

## The SOUP list

The **SOUP list** (software of unknown provenance) records every third-party library, model or component in your devices' software: name, exact version, which devices and software items use it, purpose, licence and safety class.

At least monthly, normally during the SOUP review PMS activity, check each item for published anomalies and vulnerabilities, update **Known anomalies**, and set **Last anomaly review** to today. Items not reviewed for 35 days are flagged.

Before a new version of an item is used, verify it (ISO 13485 7.4.3): run the tests, review its release notes and known anomalies, check its checksum or signature, and record how in **Verification of this version** with the **Verified on** date. The technical file lists items with no verification.
