# ISO 13485:2016 clauses 4–8: application coverage matrix

Standard: BS EN ISO 13485:2016+A11:2021 (annotated copy supplied by the user).
Reviewed at commit `af25ec8` on branch `claude/classification-per-framework`; updated for the
standards-compliance changes (roles, registers, conformity checklist) on `feature/standards-compliance`.

## Scope and method

ISO 13485 governs the organisation, not the software. This matrix asks a narrower question for
each normative requirement in clauses 4 to 8: does the eQMS application provide the capability
that the organisation needs in order to meet it, and where is that capability missing?

- **Supported:** the application provides the capability, with code evidence.
- **Partial:** part of the requirement is provided. The gap is described.
- **Not covered:** no capability in the application. The organisation must use a procedure or
  another tool.
- **Organisational:** a policy, governance or physical matter that software cannot satisfy.
  Listed for completeness.

Evidence comes from reading the code, models, README and help pages. The test suite was not run
for this review. Items marked **To verify** need a check before the matrix is relied on.

File references are relative to the repository root.

---

## Clause 4: Quality management system

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 4.1.1 | Document the QMS and maintain its effectiveness; determine processes, sequence and interaction; monitor them; keep records | Partial | `README.md` (module table); `qms/models/documents.py` (Document); `qms/services.py` (process services) | Process map and interaction description are organisational documents. The app stores them as documents but does not model the processes. |
| 4.1.2 | Document the roles the organisation undertakes (manufacturer, authorised representative, importer, distributor) | Supported | `qms/models/organisation.py` (`OPERATOR_ROLES`, `join_operator_roles`); `qms/models/devices.py` (per-device operator roles) | Recorded per device and per organisation profile. |
| 4.1.3 | Outsourced processes: monitor, ensure control, retain responsibility, written quality agreements | Partial | `qms/models/suppliers.py` (Supplier, SoupItem); supplier evaluation and re-evaluation fields | Quality agreements are not modelled as records. Outsourced-process monitoring is a supplier record, not a process monitor. |
| 4.1.6 | Document and validate software used in the QMS, before first use and after change | Supported | `README.md` (Validation support, Release identification); `qms/validation.py` (`automated_test_ids`); `run_oq` management command; `qms/test_release.py` | The application is itself to be validated by the user (stated in `README.md`). It supplies the OQ evidence mechanism. |
| 4.2.1 | QMS documentation includes quality policy, objectives, quality manual, procedures, records | Supported | `qms/models/quality.py` (`QualityObjective`); `qms/models/documents.py` (`DOC_TYPES`: POL, SOP, …) | Objectives are a register with measure, target and signed reviews. The policy and manual are controlled documents (type POL). |
| 4.2.2 | Quality manual: scope and exclusions, procedures or references, process interaction, structure | Partial | As 4.2.1 | Stored as a document. The app does not enforce the required content. |
| 4.2.3 | Medical device file per device type or family | Supported | `qms/models/devices.py` (Device, `TechnicalFileBuild`); `qms/techfile.py` (`_effective_docs`, `_version_approvals`) | Technical file build assembles documents, registers and a checksummed manifest. Completeness check lists gaps. |
| 4.2.4 | Document control: review and approve before issue; re-approve; revision status; versions at point of use; legibility; external documents; prevent unintended use of obsolete documents | Supported | `qms/models/documents.py` (`DocumentVersion`, status, `obsolete`, `next_review_date`, doc type `EXT`, `issuer`); `qms/services.py` (independent approval); `qms/help/documents.md` | External documents are their own type with issuer; their version is the edition in use and the periodic review is the check for a newer one. Point-of-use availability is organisational (the effective version is the one served). |
| 4.2.4 (retention of obsolete documents) | Retain at least one copy of obsolete documents for the defined period | Partial | `obsolete_on` set on withdrawal (`qms/services.py` obsolete_document); `qms/retention.py`; `retention_report` command | Withdrawn documents are locked, never deleted, and their retention end date is computed from the device lifetime (or the longest active lifetime for QMS-wide documents). Documents withdrawn before this change have no date. |
| 4.2.5 | Records: controls for identification, storage, security, integrity, retrieval, retention time and disposition; protect confidential health information; legible and changes identifiable; retain for device lifetime, at least two years | Supported | `qms/models/core.py` (`verify_audit_chain`, `AuditedModel`, `Record`, no-patient-data confirmation); `qms/retention.py`; `qms/models/quality.py` (`RetentionDecision`); `services.decide_retention` | Retention per record (longer of device lifetime and two years); disposition is a signed, immutable decision (retain with a new date, or disposal approved). Nothing is deleted. |

---

## Clause 5: Management responsibility

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 5.1 | Top management commitment: communicate importance, quality policy, objectives, management review, resources | Organisational | — | Governance matter. Not a software function. |
| 5.2 | Customer focus: determine and meet customer and regulatory requirements | Partial | `qms/models/core.py` (Complaint, feedback sources) | Requirements capture is in documents and Change Requests. No customer requirements register. |
| 5.3 | Quality policy: established, communicated, reviewed | Partial | As 4.2.1 | Stored as a document. Review is a periodic-review date only. |
| 5.4.1 | Measurable quality objectives at relevant levels | Supported | `qms/models/quality.py` (`QualityObjective`); `services.review_objective` | QMS-wide or per device; policy commitment, measure and target; reviews signed by QA or Top management; overdue reviews flagged. |
| 5.4.2 | QMS planning and maintaining integrity during change | Not covered | — | No QMS plan record. Change Requests cover individual changes. |
| 5.5.1 | Responsibilities and authorities defined, documented, communicated; interrelation of personnel | Supported | `qms/roles.py`; `qms/workflow.py:18-27` (roles); `qms/models/devices.py` (`DeviceMembership`); `README.md` (Device teams and roles) | Roles are per device and enforced in pages, forms, business rules and emails. |
| 5.5.2 | Management representative appointed | Partial | Role `QA` and `All-device access` in `qms/workflow.py` | The appointment is not recorded as a distinct record. |
| 5.5.3 | Internal communication processes | Partial | `qms/notifications.py`; `README.md` (Notifications) | Email and digest exist. No communication plan record. |
| 5.6.1 | Management review: documented procedure, planned intervals, records | Supported | `qms/workflow.py` (`MANAGEMENT_REVIEW`: QA records it held; Top management closes it with a *Management review approval* signature) | One record per device. The procedure and planned interval are a document. |
| 5.6.2 | Review inputs: feedback, complaint handling, reporting, audits, monitoring, corrective and preventive action, changes, recommendations, regulatory changes | Partial | `review_inputs` field (Management Review); `qms/workflow.py` (`MANAGEMENT_REVIEW` hold step requires it) | Inputs are recorded as text, checked for presence but not for completeness. The inputs themselves are the other records. |
| 5.6.3 | Review outputs: decisions and actions, resource needs | Supported | `resolution`, `resource_needs`, `actions_raised` fields; `_review_actions_tracked` check | Decided actions must be linked to the CAPA or Change Request that carries them before the review closes. |

---

## Clause 6: Resource management

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 6.1 | Determine and provide resources | Organisational | — | Resource planning is outside the software. |
| 6.2 | Competence: determine necessary competence; training; evaluate effectiveness; awareness; records | Supported | `qms/models/quality.py` (`CompetenceRecord`); `services.assess_competence`; `TrainingAssignment.effectiveness`, `services.evaluate_training`; training matrix | Competence per role (education, training, skills, experience) assessed by QA, never for themselves; training effectiveness evaluated by QA, never by the trainee. |
| 6.3 | Infrastructure: documented requirements, maintenance intervals and records | Not covered | — | No infrastructure or maintenance record. Likely out of scope for software-only devices. |
| 6.4 | Work environment and contamination control | Organisational | — | Physical environment. Out of scope for software. |

---

## Clause 7: Product realisation

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 7.1 | Plan product realisation: quality objectives, verification and validation, traceability, acceptance criteria, records | Partial | `qms/services.py:176` (`DEFAULT_PMS_SCHEDULES`); `qms/models/core.py` (PMSSchedule) | PMS schedule exists. No product realisation plan record. |
| 7.1 (risk) | Process for risk management in product realisation | Supported | `qms/models/risk.py` (Hazard, RiskControl); `README.md` (Risk management, ISO 14971) | Hazard register with before and after control scoring, acceptance and benefit-risk rationale. |
| 7.2.1 | Determine product requirements: customer, intended use, regulatory, user training, own requirements | Partial | `qms/models/devices.py` (regulatory particulars, intended purpose, intended users) | Intended use is recorded. User training requirements are not a record type. |
| 7.2.2 | Review of requirements before commitment to supply; records | Not covered | — | No contract or order review. Likely out of scope for software-only or own-brand devices. |
| 7.2.3 | Communication with customers, regulators, feedback, advisory notices | Supported | `qms/models/core.py` (Complaint); Field Safety Notice records; Incident reports to the MHRA | |
| 7.3.1–7.3.2 | Design and development procedure and planning: stages, reviews, verification and validation, responsibilities, traceability, resources | Supported | `wf.DESIGN_ELEMENTS` (`plan`); `qms/workflow.py` (`DESIGN_CONTROL`); `qms/validation.py`; `qms/doc_route.py` (stage gates) | The design and development plan is a signed design record; stage gates on the documentation route. |
| 7.3.3 | Design inputs: functional, performance, usability and safety requirements; regulatory requirements; risk output; reviewed and approved | Supported | `qms/workflow.py` (`DESIGN_CONTROL`, `design_element` = input; submit requires acceptance criteria; QA approval with independent signature) | Inputs are records with a signed approval. Completeness of the requirement set is a review judgement. |
| 7.3.4 | Design outputs: meet inputs; acceptance criteria; essential characteristics; approved before release | Supported | `acceptance_criteria` required before submit (Design Control, output); signed approval before closure | Outputs must reference the input records in the text. The link is not enforced. |
| 7.3.5 | Design review at suitable stages, with participants and date | Supported | `attendees` and `planned_date` required for design reviews (`_design_review_complete` check) | Review date and participants are enforced. Stage planning is in the design plan, which is not modelled. |
| 7.3.6 | Design verification: plan, methods, acceptance criteria; records | Supported | `design_element` = `verification`; `_design_vv_evidence` check; `qms/validation.py` | Acceptance criteria before submission; results required before approval. |
| 7.3.7 | Design validation: plan, representative product, clinical or performance evaluation, records | Supported | `design_element` = `validation`; `_design_vv_evidence`; technical file section `clinical` | Validation records need their results. The clinical evaluation report is a controlled document in the technical file. |
| 7.3.8 | Design transfer to manufacturing | Not covered | — | No transfer record. Likely out of scope for software. |
| 7.3.9 | Design and development changes: significance, review, verification, validation, approval; records | Supported | `qms/models/core.py` (Change Request workflow); `qms/workflow.py` (`CHANGE_REQUEST`); `qms/models/risk.py` (risk controls linked to Change Requests) | Strong: change workflow with review and approval, linked to risk. |
| 7.3.10 | Design and development file per device type or family | Partial | `qms/models/devices.py` (Device, technical file); `qms/techfile.py` | Technical file build covers the documentation. No design file index separate from the technical file. |
| 7.4.1 | Purchasing process: procedures; supplier selection criteria; monitoring and re-evaluation; records | Supported | `qms/models/suppliers.py:10` (Supplier, signed evaluations, re-evaluation dates); `README.md` (Suppliers and SOUP) | Criteria are recorded as evaluations. Monitoring performance inputs are not structured. |
| 7.4.2 | Purchasing information: specifications, requirements, supplier notification of changes; traceability | Partial | `qms/models/suppliers.py` | Free-text supplier information. No structured purchasing information record. |
| 7.4.3 | Verification of purchased product | Supported | `SoupItem.verification`, `verified_on`; technical file completeness check | For a software-only device the purchased product is SOUP and services: each SOUP version records how it was verified before use. Physical goods inspection is out of scope. |
| 7.5.1 | Production control: procedures, qualification of infrastructure, process monitoring, labelling, release; record per device or batch with amount manufactured and approved | Not covered | — | No production record or batch record. Likely out of scope for software-only devices. |
| 7.5.2 | Cleanliness of product | Organisational | — | Physical product. Out of scope. |
| 7.5.3–7.5.5 | Installation, servicing, sterile device requirements; sterilisation parameters per batch | Not covered | `qms/models/devices.py` (sterile classification, `Is`) | Classification recorded for sterile devices. No sterilisation or installation records. Out of scope for software-only devices. |
| 7.5.6 | Validation of production and service processes; software used in production validated | Partial | `qms/validation.py`; `README.md` (Validation support) | Software validation is covered. Process validation records are not. |
| 7.5.7 | Sterilisation and sterile barrier validation | Not covered | — | Out of scope for software-only devices. |
| 7.5.8 | Identification of product, status, UDI where required, returned product | Partial | `qms/models/core.py:228` (`software_version`, `software_item`) | Software identity is recorded. No UDI or device identifier field. No returned-product identification. |
| 7.5.9 | Traceability procedures and records | Partial | `qms/models/core.py:409` (`RecordLink`); `qms/models/devices.py` (software items) | Links between records and software items are traceable. No batch, lot or serial traceability. |
| 7.5.10 | Customer property | Organisational | — | Out of scope for software. |
| 7.5.11 | Preservation of product | Organisational | — | Physical packaging and storage. Out of scope for software. |
| 7.6 | Calibration and control of monitoring and measuring equipment; validation of measurement software; records | Not covered | — | No equipment register or calibration records. Measurement software validation is covered by 4.1.6. |

---

## Clause 8: Measurement, analysis and improvement

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 8.2.1 | Feedback: gather and monitor customer information; documented procedure; post-production data; input to risk management | Partial | `qms/services.py:181-190` (complaint trend review, clinical feedback round); `qms/models/core.py:240` (source field, incl. user feedback) | Feedback is captured through Complaints and PMS activities. The feedback procedure is a document. No feedback data register. |
| 8.2.2 | Complaint handling: receive and record; evaluate; investigate; reporting decision; handling of product; corrective action; justification if not investigated | Supported | `qms/workflow.py` (`COMPLAINT`, `skip_investigation` with `no_investigation_reason`, QA signature, independent); reportable field; vigilance deadlines | A complaint not investigated needs a written reason signed by QA. |
| 8.2.3 | Reporting to regulatory authorities: procedure for notification; records | Supported | `qms/models/core.py:280-285`; `qms/settings.py:183-187` (`QMS_VIGILANCE_DEADLINES`) | Reportable decision and deadlines per category. The submission itself is made outside the application. |
| 8.2.4 | Internal audit: programme at planned intervals; procedure; objectivity; auditors do not audit their own work; records; follow-up | Supported | `qms/models/quality.py` (`AuditProgrammeItem`); `services.generate_planned_audits`; `qms/workflow.py` (`INTERNAL_AUDIT`, `_auditor_independent`, `audit_findings`, `_audit_findings_followed_up`) | Programme per device raises audits as they fall due; nonconformities must be linked to a CAPA before the audit closes. |
| 8.2.5 | Monitoring and measurement of QMS processes; corrective action when planned results are not met | Partial | `qms/services.py:176-190` (PMS schedules and reviews) | Process monitoring is by scheduled activities only. No process performance measures. |
| 8.2.6 | Monitoring and measurement of product; release not proceeding until complete; identity of releasing person | Partial | `qms/workflow.py` (release steps with signatures); `qms/models/core.py` (`Signature`) | Signed release steps exist for records. No product inspection or test plan record. |
| 8.3.1 | Nonconforming product: identify, control, document, evaluate, dispose; procedure; records | Supported | `qms/workflow.py` (`NONCONFORMANCE`: open → evaluation → disposition → verification → closed); `nc_disposition` field | Identification of product status and segregation are physical processes outside the software. |
| 8.3.2 | Actions before delivery: correction, preclusion, concession with justification, approval, regulatory check | Supported | `nc_disposition` (rework, use as is under concession, scrap, return to supplier); `_concession_justified` check (justification and risk file checked); QA signature on disposition | The regulatory check is confirmed through the risk file. Whether a notification to the regulator is needed is still a judgement recorded in the text. |
| 8.3.3 | Actions after delivery, advisory notices, procedure capable of immediate effect | Supported | `qms/workflow.py` (`FIELD_SAFETY`: approve, issue with MHRA reference, close; signed); Incident, Complaint | Advisory notices are Field Safety Notice records approved by Regulatory affairs or QA. |
| 8.3.4 | Rework procedure, verification after rework, records | Supported | `nc_disposition` = rework, followed by the Verify disposition step (verification evidence required) | Rework procedure document is the user's. |
| 8.4 | Analysis of data: procedure; statistical methods; inputs from feedback, conformity, trends, suppliers, audits, service reports | Partial | `qms/services.py:181-182` (trend review by severity, software item and site); `qms/models/suppliers.py` | Trend review exists as a scheduled activity. No statistical analysis and no supplier or audit data feed. |
| 8.5.1 | Improvement: changes to ensure suitability, adequacy and effectiveness | Partial | `qms/workflow.py` (CAPA, Change Request); `qms/models/core.py` | Improvement is driven by CAPA and Change Request records. No improvement plan. |
| 8.5.2 | Corrective action: eliminate causes; procedure covering review, root cause, evaluation, action, verification, effectiveness | Supported | `qms/workflow.py:175-190` (CAPA states: open, root cause, action plan, implementing, effectiveness check, closed; effectiveness-check transition) | Strong. The effectiveness check must pass before close (`workflow.py:184-190`). |
| 8.5.3 | Preventive action: determine potential nonconformities, evaluate, plan, verify, review effectiveness | Supported | `Record.capa_type` (corrective / preventive), required before planning | The same CAPA workflow, with its effectiveness check, covers both. |

---

## Summary

- **Supported:** document control including external documents (4.2.4), records, retention and disposition (4.2.5), the device technical file with an Essential Requirements / GSPR checklist (4.2.3), quality objectives (5.4.1), roles including top management and the management representative's QA role (5.5.1), management review closed by top management with tracked actions (5.6), competence and training effectiveness (6.2), design planning, inputs, outputs, review, verification, validation and changes (7.3), supplier control and SOUP verification (7.4.1, 7.4.3), risk management with the Clinical Safety Officer's review (7.1, ISO 14971, DCB0129), complaints with justified non-investigation (8.2.2), vigilance reporting (8.2.3), the internal audit programme and audit follow-up (8.2.4), nonconforming product (8.3.1, 8.3.2, 8.3.4), advisory notices (8.3.3), and corrective and preventive action (8.5.2, 8.5.3).
- **Remaining partial, by design:** the completeness of management review inputs (5.6.2, recorded as text), the management representative's appointment (5.5.2) and internal communication (5.5.3) are organisational decisions recorded in the quality manual; QMS planning (5.4.2) is a plan document; process monitoring and data analysis (8.2.5, 8.4) use the scheduled trend reviews and quality objectives but no statistical engine; purchasing information (7.4.2) is free text.
- **Organisational, not software:** top management commitment (5.1), resources (6.1), work environment (6.4), customer property (7.5.10).
- **Out of scope for a software-only device:** infrastructure (6.3), production and batch records (7.5.1), sterilisation (7.5.5, 7.5.7), installation and servicing (7.5.3, 7.5.4), preservation (7.5.11), calibration (7.6). Confirm against the device's actual scope and justify each exclusion in the quality manual.

## Other standards and regulations

| Requirement | Status | Evidence |
|---|---|---|
| ISO 14971 4.2: top management defines the risk acceptability policy | Partial | The matrix thresholds are settings (`QMS_RISK_*`); the policy that sets them is a document for Top management to approve |
| ISO 14971 4.3: competence of people doing risk management | Supported | `CompetenceRecord` per role |
| DCB0129: Clinical Safety Officer approves the clinical risk of each hazard | Supported | `services.signoff_hazard` (*Clinical safety review*) required before `accept_hazard`; a different person accepts |
| IEC 62304 5.1–5.8, 6, 8, 9 | Supported | Design records (plan, inputs, outputs, verification, validation), Change Requests, Problem Reports, SOUP list with verification, release history in the technical file |
| UK MDR 2002 Annex I (Essential Requirements) / EU MDR Annex I (GSPR) | Supported | `ConformityRequirement` checklist per device, technical file section 4, completeness checks |
| UK MDR 2002 vigilance and field safety corrective actions | Supported | Incident (MHRA reference and deadlines) and Field Safety Notice records; Regulatory affairs role |
| EU MDR Art. 15 PRRC | Supported | Regulatory affairs role; appointment recorded with a competence record |
| UK GDPR Art. 35 DPIA; Art. 37 DPO | Organisational | The DPIA is a controlled document (technical file section `design` or `risk`); the DPO is appointed outside SAMD_QMS |
