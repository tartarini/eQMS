There are several kinds of quality record. Each belongs to one device (or, for some, to the whole QMS), moves through fixed statuses, and the next step only becomes available once the information it needs is filled in.

| Record | Use it for | Statuses |
| --- | --- | --- |
| Problem Report (PR) | Any software defect, wherever it was found | Open → Triage → Risk assessment → In fix → Verification → Released → Closed (or Rejected) |
| Complaint (CMP) | Feedback alleging a failure in safety, performance or usability | Received → Investigating → Reportability decision → Closed |
| Incident (INC) | A complaint or event that may be reportable to the MHRA | Assessing → Reported → Follow-up → Final report → Closed |
| CAPA | Root-cause fixes for systemic or repeated problems | Open → Root cause → Action plan → Implementing → Effectiveness check → Closed |
| Change Request (CR) | Any change to released software, including fixes | Proposed → Impact analysis → Approved → Implemented → Verified → Closed (or Rejected) |
| PMS Activity (PMS) | Scheduled post-market surveillance tasks, created automatically | To do → In progress → Review → Done |
| Internal Audit (IA) | Planned audits of QMS processes and documents, with the auditee and lead auditor kept separate (ISO 13485 8.2.4) | Planned → In progress → Report issued → Closed |
| Management Review (MR) | The top-management review of the QMS: inputs considered, decisions and resource needs (ISO 13485 5.6) | Planned → Held → Closed |
| Nonconforming Product (NC) | Product or software output that does not meet requirements, with its disposition and verification (ISO 13485 8.3) | Open → Evaluation → Disposition → Verification → Closed (or Rejected) |
| Design Control (DES) | A design input, design output or design review, approved before use (ISO 13485 7.3) | Draft → In review → Closed (approved) or Rejected |
| Field Safety Notice (FSN) | An advisory notice or field safety corrective action (ISO 13485 7.2.3, 8.3.3) | Draft → Approved → Issued → Closed (or Rejected) |
| Software Release (REL) | A released version: build, contents, verification, known anomalies and QA's release authorisation (ISO 13485 7.3.8, 7.5.1, 8.2.6; IEC 62304 5.8) | Draft → Verified → Closed (released) or Rejected (withdrawn) |

## Records about the whole QMS

Change Requests, CAPAs, internal audits and management reviews can be about the QMS itself rather than one device: choose **Whole QMS (no device)** as the device. Every QMS member can see them, and the roles they need can be held on any device.

- A **Change Request** for the QMS itself (a new or changed process or procedure) needs **Impact on the QMS** and **Impact on devices** instead of a software item before QA approves it (ISO 13485 4.1.4, 5.4.2).
- A **management review** for the whole QMS covers the records of every device.

## Working on a record

- **Create:** on the Dashboard, click **+ New** under the record type, and check the **Device** is right.
- **Edit:** open the record and click **Edit**. Every change is logged with your name.
- **Next steps:** the right-hand panel lists the steps available now. If a step is blocked, it lists why in red, such as a field to fill in, a role you need, or a link that's missing.
- **Owner:** set an owner to assign the record; they're emailed.
- **Locked:** once Closed, Rejected or Done, a record can't be changed.

## Linking records

Use **Traceability** on a record to link it to another by reference (for example CR-0003). Link types: *relates to*, *is fixed by*, *is caused by*, *escalated to*, *triggered*, *is verified by*, *includes*, *satisfies*, *verifies*. Some steps require a link:

- A Problem Report can't go to verification until it **is fixed by** a Change Request.
- A complaint judged reportable can't close until it is **escalated to** an Incident.
- A design output, verification or validation can't be approved until it is linked to what it traces to (see *Trace the design*).
- A Software Release lists what it **includes**.

Use the **Hazards** field to link a record to entries in the device's risk register.

## Attachments

Add evidence such as logs, test reports and screenshots under **Attachments**. You must tick the box confirming the file has no patient or participant data. Files can't be changed or deleted after upload, and each download is checked against the file's original fingerprint.

## Report a software problem

1. Dashboard → **Problem Report** → **+ New**. Describe what happened, where (anonymised site ID) and the software version.
2. **Start triage**.
3. Fill in severity, patient-safety impact, software item and version, link any hazards, then **Move to risk assessment**.
4. Set **Risk file updated** to *Yes* or *Not needed* (not *Pending*), then **Start fix**.
5. Create a Change Request for the fix and link the Problem Report to it as **is fixed by**, then **Send to verification**.
6. Add the verification evidence (test run, pull request or report), then **Mark released**.
7. QA closes it with a signature. If it isn't a real defect, QA can **Reject** it from Open, Triage or Risk assessment, with a reason.

## Handle a complaint

1. Log it straight away as a **Complaint** and set **Date aware** to the day the organisation first heard of it. Record the reporter's role, never patient identifiers.
2. Set the source, then **Start investigation**.
3. Write the investigation summary, set patient-safety impact, then **Ready for reportability decision**.
4. QA, the Clinical Safety Officer or Regulatory affairs sets **Reportable to MHRA** (*Yes* or *No*) with a rationale.
5. If *Yes*, create an Incident and link the complaint to it as **escalated to**. Then **Record decision and close** with a signature.
6. Link any Problem Report or CAPA the complaint triggered.

If a complaint needs no investigation, for example a duplicate of one already investigated, write the **Reason for not investigating** and QA chooses **Do not investigate (with justification)**, signed by someone other than the author. The complaint goes straight to the reportability decision (ISO 13485 8.2.2).

## Handle a post-market report

Feedback, complaints and suspected incidents sent through the surveillance pages appear under **Triage**. Open a report to work on it.

1. If it needs investigating, choose **Complaint**, **Incident** or **Problem Report** under *Raise a QMS record*. The new record starts with the report's details and links back to it. Work the record as usual.
2. The report closes with **Close report** once its QMS record is closed.
3. A complaint or suspected incident that doesn't need a QMS record (for example a duplicate) can only be closed by QA with a written justification and a signature. Feedback closes with a written reason.
4. A report that states harm or a high or critical severity is also listed on the risk register. When closing it, record the outcome of the risk register review.

## Report an incident to the MHRA

1. Creating an Incident immediately emails QA and the Clinical Safety Officers on the device's team.
2. Set **Date aware** and the **Deadline category**. The record shows the **Report due** date, and the dashboard flags it in red once overdue.
3. Submit the report to the MHRA outside SAMD_QMS, then enter the **MHRA reference** and click **Record MHRA report** (QA, Clinical Safety Officer or Regulatory affairs, signed).
4. **Start follow-up**, then **Final report submitted** once the investigation summary is complete.
5. QA closes it with a resolution and a signature.

Reporting deadlines in the system are a reminder only. Always check the current MHRA guidance for the timescale that applies.

## Run a CAPA

1. Create a CAPA and link the records that triggered it.
2. **Start root-cause analysis**, record the root cause and the **CAPA type** (corrective for a nonconformity that happened, preventive for one that could), then **Plan actions**.
3. QA approves the plan with a signature (not the author).
4. Implement the actions. Add verification evidence and an **Effectiveness check due** date, then **Start effectiveness check**.
5. On the due date, QA either closes it as effective (signed, with the outcome and risk-file status) or sends it back to Implementing with a comment.

## Change released software

1. Create a Change Request describing the change and why, then **Start impact analysis**.
2. Fill in the software item, impact analysis (risk, requirements, tests, regression scope), affected hazards and risk-file status.
3. Decide the **Change significance** (does it affect safety, performance, intended purpose or the conformity assessment?), whether the approved body or a regulator must be notified before release, and write the rationale for both (ISO 13485 7.3.9).
4. QA approves it with a signature. The author can't approve their own change. Don't start work before approval.
5. Put the reference (for example CR-0007) in your branch name and commit messages. **Mark implemented**, add verification evidence, then **Mark verified**.
6. QA closes it once the fix version is set.

## Complete a PMS activity

Post-market surveillance tasks are created automatically 30 days before they're due, from each device's PMS schedule. The standard schedule has monthly safety-notice and SOUP reviews; quarterly trend, real-world performance and subgroup reviews; six-monthly feedback and literature reviews; and the annual PMS report and plan review.

1. Open the activity and click **Start**.
2. Record what you reviewed and found under **Investigation summary / findings**. Raise and link any Problem Report, CAPA or Change Request.
3. **Submit for review**. QA either approves it with a signature or sends it back with a comment.

## Regulatory submissions

Incidents, Field Safety Notices and periodic reports show **Regulatory submissions**: the reports to the authority of each market the device is on, which come from its classification (UK, EU, US) on the device page.

- **Plan for UK, EU, US** creates the reports the record needs, with deadlines: for an Incident, an initial report per market, due from the date aware by the deadline category (UK and EU MDR Art. 87: 2, 10 or 15 days; FDA 21 CFR 803: 5 working days or 30 days); for a Field Safety Notice, an FSCA notification per market (UK and EU before the action; FDA 21 CFR 806: 10 working days); for a class III PSUR, the EU submission to the notified body.
- **Add submission** adds a follow-up, final, trend (EU MDR Art. 88) or other report.
- **Record submission** records the date and the authority's reference, signed by Regulatory affairs, QA or the Clinical Safety Officer. The reference of a UK submission fills in the MHRA reference.

An Incident can't be recorded as reported, nor a Field Safety Notice as issued, until each market has a submitted report (for the UK the MHRA reference is enough). Neither closes while a submission is pending. The earliest pending deadline shows as the record's deadline and on the dashboard when overdue. The deadlines are settings (`QMS_SUBMISSION_RULES`): check them against the current regulations and your procedures.

## PMS reports and PSURs

A **PMS Report / PSUR** is the periodic post-market report of EU MDR: a PSUR at least every year for class IIb and III and every two years for class IIa (Art. 86), a PMS report for class I updated when necessary (Art. 85). For each device on the market the daily job raises the next PSUR 30 days before its period ends. Fill in the summary of PMS data, the sales volume and population, and the conclusion of the benefit-risk determination, then submit it; QA or Regulatory affairs approve it with an independent signature. A class III PSUR must have its EU submission to the notified body recorded first.

## Management review inputs

A management review shows its **Review input pack**: the inputs ISO 13485 5.6.2 lists, compiled from the QMS since the last closed review of the same scope (or the last 12 months). They cover post-market reports, complaints, incidents and field safety notices, audits, quality objectives, problem reports and releases, CAPAs, follow-up of the previous review's actions, changes and supplier evaluations.

Before the review is held the pack is a live preview. When QA records the review as held, the pack is frozen on the record and never changes. Write recommendations for improvement and new or revised regulatory requirements under **Review inputs**.

## Internal audits, management reviews and nonconforming product

- **Internal audit:** start only when the lead auditor (the record's owner) is different from the auditee. The audit report records the **Audit findings**; if nonconformities were found, link the audit to a CAPA ("escalated to" or "triggered") before it can close. QA closes the audit with a signature from someone other than the person who created the record. Audits are planned in the [internal audit programme](/help/registers/#internal-audit-programme), which raises them automatically.
- **Management review:** QA records the review as held once the inputs are written down. The decisions and resource needs are recorded and **Top management** closes it with a signature (ISO 13485 5.6). If the review decided on actions, set **Actions decided** to Yes and link the CAPA or Change Request that carries them first. The review is recorded against one device; for a multi-device organisation, record a review on each device or keep the QMS-wide minutes as a document.
- **Nonconforming product:** QA records the disposition with a signature from someone other than the person who created the record. A **use as is under concession** disposition needs a written justification and the risk file checked first. The disposition is then verified before the record closes.
- **Design control:** a design and development plan, input, output, verification or validation is submitted for review with its acceptance criteria, and QA approves it with a signature from someone other than the person who created it. A design review also needs its participants and date. Design verification and validation also need their results under **Verification evidence**, and the **Software version** they were done on. Approved design records are locked; a change to them goes through a Change Request.

## Trace the design

Design Control records form a chain from what the device must do to the evidence that it does it (ISO 13485 7.3.4, 7.3.6, 7.3.7):

1. A **design input** (a requirement, user need or intended use) is approved first.
2. A **design output** **satisfies** one or more approved inputs. It can't be approved until the link is there.
3. A **design verification** **verifies** one or more approved outputs, with its results and the software version tested.
4. A **design validation** **verifies** one or more approved inputs: it shows the device meets the user needs and intended use.

Add each link from the later record (output, verification, validation), on its Traceability panel, before it is submitted for approval. Approved records are locked.

**Design trace matrix** on the device page shows every input with its outputs, their verification and its validation, and flags inputs with no output, outputs with no verification, and outputs not linked to an input. The matrix and its gaps are also in the technical file (section 3).

## Release software

1. Create a **Software Release** for the device with the version, the build (CI run, commit, image tag) and the checksum or image digest of what is released.
2. Link the Change Requests and Problem Reports it contains with **includes**. Each must be verified first: a Change Request *Verified* or *Closed*, a Problem Report in *Verification* or later.
3. Add the verification evidence (the OQ or test run for this build), then **Mark verified**.
4. Fill in the instructions for use version and the **Known residual anomalies**: every open Problem Report the release doesn't fix, each with why it is acceptable, or *None*. If the device has a Basic UDI-DI, give the release its UDI-DI.
5. QA, other than the author, **Authorises release** with a signature. The record is then locked; its status shows *Closed*, meaning released.
6. Record where it runs under the device's **Releases and deployments**.

## Field safety notices

A Field Safety Notice (FSN) records an advisory notice or field safety corrective action: telling users to stop using a version, update, or check past results (ISO 13485 7.2.3, 8.3.3).

1. Create the notice, link the Incident, Complaint or CAPA behind it, and record the reason, the **Action users must take** and the **Recipients**.
2. Regulatory affairs or QA approves the notice with a signature (not the author).
3. Send it and notify the MHRA outside SAMD_QMS, then record the **Date issued** and **MHRA reference** with **Record issue and MHRA notification** (signed).
4. When recipients have acted, record the evidence (acknowledgements, update rates) and the outcome; QA closes it with a signature.

## Retention

Nothing is deleted. Closed records and withdrawn documents must be kept for the device's expected lifetime (set on the device page) and never less than two years. The retention report lists when each item's retention period ends:

    python manage.py retention_report --within-days 90

If a device has no expected lifetime, the report marks its items so you can set it.

