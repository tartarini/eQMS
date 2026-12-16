## QMS registers

**Registers** in the top bar holds the registers ISO 13485 asks for alongside the quality records. Each entry is audited and never deleted, and each decision is signed.

| Register | Standard | Who signs |
| --- | --- | --- |
| Quality objectives | ISO 13485 5.4.1 | QA or Top management |
| Audit and review programme | ISO 13485 8.2.4, 5.6.1 | QA plans it; audits and reviews run as Internal Audit and Management Review records |
| Competence and training effectiveness | ISO 13485 6.2 | QA, never for themselves |
| QMS processes | ISO 13485 4.1.2, 4.1.3 | Maintained by QA or Top management |
| Infrastructure | ISO 13485 6.3 | Maintenance signed by whoever did it (Engineer or QA) |
| Software used in the QMS | ISO 13485 4.1.6, 7.5.6, 7.6 | QA validates |
| Appointments | ISO 13485 5.5.2; EU MDR Art. 15 | Top management, never their own |
| Retention decisions | ISO 13485 4.2.4, 4.2.5 | QA |
| Conformity checklists | UK MDR 2002 Annex I (Essential Requirements); EU MDR Annex I (GSPRs) | Edited by the device team; approved with the technical file |

## Quality objectives

Objectives must be measurable and consistent with the quality policy. QA or Top management add them, saying which policy commitment each supports, how it is measured and the target.

1. Open the objective at each review (usually at management review).
2. Under **Review progress**, record the measured result, choose the status (*Active*, *Met*, *Not met* or *Retired*) and sign.
3. The next review date is set from the review period. Objectives overdue for review are flagged.

Retiring an objective locks it.

## Internal audit programme

Each line of the programme is a process audited at a planned interval: for example *Design and development* every 12 months, *Complaint handling* every 6. A line can also be a **management review** held at planned intervals (ISO 13485 5.6.1). Each line is for one device or the **whole QMS**. QA adds and edits the lines.

A management review line raises a Management Review record in the same way, 30 days before it is due.

An Internal Audit record is raised automatically 30 days before each audit is due, with the scope and planned date filled in, and the next due date moves on by the interval. No second audit is raised while one is still open. Run the audit from its record: the lead auditor may not be the auditee, the report records the **Audit findings**, and an audit with nonconformities can only be closed once it is linked to a CAPA.

## Competence

A competence record holds the education, training, skills and experience a person has for one role, and where the evidence is kept. For a Clinical Safety Officer include their professional registration.

QA assesses the record with a signature: *Competent* or *Not yet competent*. Nobody assesses their own competence. An assessed record is locked; to reassess, add a new record for the same person and role.

Under **Competence required per role**, QA or top management say what each role needs: education, training, skills and experience (ISO 13485 6.2 a). Each competence record shows the profile for its role, so the assessment is made against it.

## Training records

Training other than reading a controlled document goes here: external courses and qualifications, conferences, on-the-job training, internal sessions and self-study. Record your own; QA can record anyone's. QA then checks each record for effectiveness with a signature, and nobody evaluates their own training. A person's training records appear on their competence records.

## Training effectiveness

Signing *read and understood* shows training happened, not that it worked. Completed training appears under **Training effectiveness to evaluate** on the Competence page. QA checks it (an observed task, a short quiz, a review of records the person produced since), records how, chooses *Effective* or *Not effective* and signs. Trainees never evaluate their own training. Arrange retraining for anything not effective.

## QMS processes

The process register lists the QMS processes: for each, its owner, purpose, inputs and outputs, the processes before and after it (sequence and interaction), the procedures that describe it, how it is controlled, how it is measured (and the quality objectives that measure it), and its **risk**: how much harm a failure of the process could do, which sets how closely it is controlled and audited (ISO 13485 4.1.2, 4.1.3).

Link each audit programme line to the process it audits. The register flags processes that are not in the audit programme, and management review inputs list each process with its measures.

## Infrastructure

Record the infrastructure whose maintenance affects quality: hosting, the build and deployment pipeline, backups, monitoring, the information systems that hold QMS records (ISO 13485 6.3). For each, say how it affects quality, what maintenance it needs (for example security updates, a restore test, certificate renewal) and how often.

When maintenance is done, open the item and **Record maintenance**: the date, the outcome and what was done with the evidence, signed by the person who did it. The next due date moves on by the interval. Overdue items are flagged here and in the management review inputs.

## Software used in the QMS

List the software the QMS relies on (ISO 13485 4.1.6): for example the issue tracker, the code hosting and CI service, the e-signature tool, SAMD_QMS itself. Include software used to build and deploy the device (7.5.6) and to test or monitor it (7.6).

For each, record its intended use, the version in use, the risk if it fails, how it is validated (proportionate to risk: a vendor assessment, a configuration check, test scripts) and what changes need revalidation. QA then records the validation with a signature: *Validated for its intended use* or *Not fit for use*. Changing the version in use flags the software for revalidation.

## Appointments

Top management appoints a **management representative** and documents their responsibilities and authority (ISO 13485 5.5.2). The **PRRC** (EU MDR Art. 15) and the **UK Responsible Person** are appointed the same way.

1. QA or Top management adds the appointment: the role, the person, their responsibilities and authority, and the date it takes effect.
2. A member of Top management who isn't the person appointed opens it and signs. Only then does it take effect.
3. Signing ends any earlier appointment to the same role, with today's date.

A signed appointment is locked. To change who holds a role or what they are responsible for, make a new appointment. The Appointments page shows who holds each role now, and flags roles nobody holds.

## Retention decisions

When the retention period of a closed record or an obsolete document ends (the longer of the device's expected lifetime and the minimum period), it appears here. QA decides, with a signature:

- **Retain for longer**, with a date to decide again, for example because of a legal hold or an open investigation.
- **Disposal approved**, when there is no further need.

SAMD_QMS never deletes anything. Approving disposal records that copies held elsewhere may be destroyed and that the item may be archived.

## Conformity checklists

Each device has a checklist for its technical file (section 4): the UK MDR 2002 Essential Requirements, the EU MDR General Safety and Performance Requirements, or both, depending on the markets in its classification. Open it from the device page (**Conformity checklist**) and add the checklist the device needs.

For every row decide whether it applies. If it doesn't, give the justification; if it does, give the method of compliance (the standard and edition, a common specification or your own method) and the controlled evidence. The summaries are prompts, not the legal text, so check them against the regulation.

Incomplete rows are listed in the technical file's completeness checks. They are warnings while the device is in development, and errors that block approval once it is on the market.
