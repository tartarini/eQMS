# Roles and approvals

Who does what in SAMD_QMS, which signatures each role applies, and how approvals follow each
other from a reported problem to a released, documented change. Each signature listed here is
enforced in code (`qms/workflow.py`, `qms/services.py`, `qms/tasks.py`, `qms/techfile.py`), so this
page describes what the application does, not a policy. Your SOPs should say who holds each role.

Every signature requires the password or signing PIN to be re-entered. It records the signer, its
meaning, the time and a hash of the exact state that was signed (see
[Electronic signatures](developer-guide.md#electronic-signatures)). Roles are held **per device**.
Where a step says **independent**, the signer may not be the record's author (or, for documents,
the version's author).

## The approval workflow

How a problem found in the field becomes a released, documented fix. The colour shows who signs
each step.

```mermaid
flowchart TD
    classDef eng fill:#f1efe8,stroke:#5f5e5a,color:#2c2c2a
    classDef qa fill:#eeedfe,stroke:#534ab7,color:#26215c
    classDef cso fill:#e1f5ee,stroke:#0f6e56,color:#04342c
    classDef reg fill:#e6f1fb,stroke:#185fa5,color:#042c53
    classDef top fill:#faeeda,stroke:#854f0b,color:#412402

    PR["Problem Report or Complaint<br/>anyone raises · Engineer triages"]:::eng
    REP{"Reportable to the MHRA?<br/>signed: QA, CSO or Regulatory affairs"}:::reg
    INC["Incident: MHRA report recorded<br/>signed: QA, CSO or Regulatory affairs"]:::reg
    FSN["Field Safety Notice<br/>approve + issue: Regulatory affairs or QA (independent)<br/>close: QA (independent)"]:::reg
    CAPA["CAPA, if systemic<br/>plan approval + effective close: QA (independent)"]:::qa
    CR["Change Request approval<br/>QA (independent)"]:::qa
    RISK1["Clinical safety review of each affected hazard<br/>Clinical Safety Officer"]:::cso
    RISK2["Residual risk acceptance<br/>QA, not the CSO who reviewed"]:::qa
    DOC["Document version approval<br/>QA, not the author · then made effective"]:::qa
    TRN["Read and understood<br/>each trainee · effectiveness: QA, not the trainee"]:::eng
    REL["Verify, release, close Change Request and Problem Report<br/>QA (independent for the PR)"]:::qa
    TF["Technical file build approval<br/>QA, not who generated it · no errors"]:::qa
    MR["Management review<br/>held: QA · closed: Top management"]:::top

    PR --> REP
    REP -- yes --> INC --> FSN
    REP -- no --> CAPA
    PR --> CAPA
    INC --> CAPA
    CAPA --> CR
    PR -- fixed by --> CR
    CR --> RISK1 --> RISK2
    RISK2 --> DOC --> TRN
    DOC --> REL --> TF
    TF -. results feed .-> MR
    MR -. decided actions .-> CAPA
```

A Problem Report can go straight to a Change Request ("fixed by"); a CAPA is opened when the
cause is systemic, recurring, safety-relevant, or comes from an audit, complaint or incident.

The QMS-level approvals run alongside:

```mermaid
flowchart LR
    classDef qa fill:#eeedfe,stroke:#534ab7,color:#26215c
    classDef cso fill:#e1f5ee,stroke:#0f6e56,color:#04342c
    classDef top fill:#faeeda,stroke:#854f0b,color:#412402

    AP["Audit programme<br/>QA plans"]:::qa --> IA["Internal audit<br/>lead auditor ≠ auditee<br/>close: QA (independent)"]:::qa
    IA -- nonconformities --> CAPA2["CAPA"]:::qa
    QO["Quality objectives<br/>reviewed: QA or Top management"]:::top --> MR2["Management review<br/>closed: Top management"]:::top
    IA --> MR2
    COMP["Competence<br/>assessed: QA, not self"]:::qa
    GATES["Documentation route gates<br/>QA or Clinical Safety Officer by stage"]:::cso
```

## Roles at a glance

| Role | Standard it answers | Main responsibility |
| --- | --- | --- |
| Engineer | IEC 62304 (development, maintenance, problem resolution) | Does the work: raises and progresses records, writes documents, adds hazards, controls and SOUP |
| QA | ISO 13485 5.5.2 (management representative), 4.2, 7.3, 8 | Approves: records, changes, documents, risk acceptance, technical files, suppliers, competence |
| Clinical Safety Officer | DCB0129 / DCB0160 (registered clinician) | Signs the clinical safety review of each hazard; vigilance decisions |
| Regulatory affairs | EU MDR Art. 15 (PRRC); UK MDR 2002 vigilance | Reportability, MHRA reports, field safety notices |
| Top management | ISO 13485 5.1, 5.6; ISO 14971 4.2 | Management review, quality objectives, the risk acceptability policy |
| Device admin | — | Manages the device's team and invitations; signs nothing |
| SaMD owner (not a role) | — | Accountable for the device; a device can have several, each with any of the roles above |

Working roles (all but Device admin) can do everything an Engineer can; the sections below list
what each adds. **All-device access** and **QMS admin** are not working roles: they give
visibility and application administration, and sign nothing.

## Engineer

**Responsibilities:** raise Problem Reports, Complaints, Incidents, CAPAs, Change Requests,
Nonconformances, Field Safety Notices and design records; triage, investigate and move records
through everyday steps; write documents and submit them for review; add hazards, risk controls
(with verification evidence) and SOUP items; fill in the device's conformity checklist; lead
internal audits (when independent of the area audited).

**Signs off:** only their own training (*Read and understood*).

## QA

**Responsibilities:** owns the QMS, approves the work of others, and keeps the registers.

**Signs off:**

| What | Signature meaning | Rule |
| --- | --- | --- |
| Problem Report close or rejection | *Approval* | Close: independent |
| Complaint closed without investigation | *Decision not to investigate* | Independent; reason required |
| Complaint reportability decision | *Reportability decision* | Shared with CSO and Regulatory affairs |
| MHRA incident report recorded | *Regulatory submission* | Shared with CSO and Regulatory affairs |
| Incident close | *Approval* | Independent |
| CAPA action plan, and close once effective | *Approval* | Independent |
| Change Request approval, close, rejection | *Approval* | Approval: independent |
| PMS activity completion | *Review* | Independent |
| Internal audit close | *Approval* | Independent; nonconformities linked to a CAPA |
| Nonconforming product disposition and close | *Disposition approval*, *Approval* | Independent |
| Design plan, input, output, review, verification, validation | *Design approval* | Independent; V&V need results |
| Field safety notice approve, issue, close | *Field safety notice approval*, *Regulatory submission*, *Approval* | Approve and close: independent |
| Document version approval | *Document approval* | Not the version's author; file checksum verified |
| Document periodic review, withdrawal | *Periodic review: no change needed*, *Document withdrawal* | |
| Residual risk acceptance, hazard retirement | *Risk acceptance*, *Hazard retirement* | After the CSO's review; not the CSO who signed it |
| Technical file build | *Approval* | Not the person who generated it; no errors |
| Documentation route gates (QA stages) | *Approved stage gate* | In stage order; gate checks must pass |
| Supplier evaluation | *Supplier evaluation* | |
| Competence assessment | *Competence assessment* | Never their own |
| Training effectiveness | *Training effectiveness* | Never their own training |
| Retention decision | *Retention decision* | Only once the retention period has ended |
| Quality objective review | *Quality objective review* | Shared with Top management |

QA also records management reviews as held, plans the audit programme, sets training
requirements, and sends records back (CAPA not effective, PMS rework, document returned) with a
comment.

## Clinical Safety Officer

**Responsibilities:** the clinical risk of the device (DCB0129): reviews each hazard, its
controls and residual risk before the risk is accepted; takes part in vigilance decisions;
approves the clinical stages of the documentation route.

**Signs off:**

| What | Signature meaning | Rule |
| --- | --- | --- |
| Clinical safety review of a hazard | *Clinical safety review* | Hazard must be ready (residual risk scored, controls verified, rationale if needed). Any later change to the hazard or its controls voids it |
| Complaint reportability decision | *Reportability decision* | Shared with QA and Regulatory affairs |
| MHRA incident report recorded | *Regulatory submission* | Shared with QA and Regulatory affairs |
| Documentation route gates: greenfield 4 and 5, retrofit E | *Approved stage gate* | |

The CSO who signs a hazard's review cannot also accept its risk: acceptance needs a second person.
The review can be switched off with `QMS_RISK_CSO_SIGNOFF=false` for devices outside NHS
clinical risk management, which your risk management procedure must justify.

## Regulatory affairs

**Responsibilities:** regulatory compliance of the device (the PRRC under EU MDR; the regulatory
lead under UK MDR 2002): vigilance reporting, field safety corrective actions, contact with the
MHRA.

**Signs off:**

| What | Signature meaning | Rule |
| --- | --- | --- |
| Complaint reportability decision | *Reportability decision* | Shared with QA and the CSO |
| MHRA incident report recorded | *Regulatory submission* | Shared with QA and the CSO |
| Field safety notice approval | *Field safety notice approval* | Independent; shared with QA |
| Field safety notice issue and MHRA notification | *Regulatory submission* | Shared with QA |
| Field safety notice rejection | *Approval* | Comment required; shared with QA |

## Top management

**Responsibilities:** the quality policy and objectives, resources, the risk acceptability
policy (ISO 14971 4.2), and management review (ISO 13485 5.6).

**Signs off:**

| What | Signature meaning | Rule |
| --- | --- | --- |
| Management review close | *Management review approval* | Decisions and resource needs recorded; decided actions linked to a CAPA or Change Request |
| Quality objective review | *Quality objective review* | Shared with QA |

## SaMD owners

A device can have several SaMD owners: the people accountable for it, for example a clinical
lead and a technical lead. Ownership is a flag on a person's team membership, not a role, so an
owner keeps every role they hold: one owner might be QA and Top management, another an Engineer
and Clinical Safety Officer. **Signs off:** nothing because of ownership; what an owner signs
comes from their roles. Device admins and QA on the team set owners (never their own), the change
is audited, and owners are listed on the device page and in technical file section 1. The person
who creates a device is its first owner.

## Device admin

**Responsibilities:** invites people to the device's team and manages their roles. Nobody changes
their own roles. **Signs off:** nothing.

## Independence rules

| Rule | Where it is enforced |
| --- | --- |
| The author of a record cannot sign its *independent* steps | `Transition.independent`, `services._independent` |
| The author of a document version cannot approve it | `services.approve_version` |
| The lead auditor cannot be the auditee | `workflow._auditor_independent` |
| The CSO who reviewed a hazard cannot accept its risk | `services.accept_hazard` |
| Nobody assesses their own competence or evaluates their own training | `services.assess_competence`, `services.evaluate_training` |
| The person who generated a technical file build cannot approve it | `techfile.approve_technical_file` |
| Nobody completes another person's training | `services.complete_training` |

Superusers pass role checks and are exempt from the record-author rule, but must still sign. Keep
superuser accounts for administrators who take no part in approvals.
