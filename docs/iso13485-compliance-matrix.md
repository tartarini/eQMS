# ISO 13485:2016 clauses 4–8: application coverage matrix

Standard: BS EN ISO 13485:2016+A11:2021 (annotated copy supplied by the user).
Last reviewed in December 2026, against `main` plus the changes of Phases 0 to 8 of the
[implementation plan](iso13485-implementation-plan.md). Each remaining gap names the phase of that
plan that closes it.

## Scope and method

ISO 13485 governs the organisation, not the software. This matrix asks a narrower question for
each normative requirement in clauses 4 to 8: does the eQMS application provide the capability
that the organisation needs in order to meet it, and where is that capability missing?

- **Supported:** the application provides the capability, with code evidence.
- **Partial:** part of the requirement is provided. The gap is described.
- **Not covered:** no capability in the application yet.
- **Organisational:** a policy, governance or physical matter that software cannot satisfy.
  Listed for completeness.
- **Excluded:** does not apply to a software-only device. Each exclusion is justified in the
  quality manual (ISO 13485 4.2.2).

For a software-only device (the product category follows its dominant element, ISO 13485 3.15),
"production" means building and releasing software, "infrastructure" includes hosting, CI/CD and
monitoring, and "monitoring and measuring equipment" includes test and monitoring software.

Evidence comes from reading the code and tests. File references are relative to the repository
root and name the class or function rather than a line number, so they stay valid as code moves.

---

## Clause 4: Quality management system

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 4.1.1 | Document the QMS and maintain its effectiveness; document the roles the organisation undertakes (manufacturer, authorised representative, importer, distributor) | Supported | `qms/models/documents.py` (`Document`); `qms/models/organisation.py` (`OPERATOR_ROLES`); `qms/models/devices.py` (`Device.operator_roles`) | Roles recorded per device and on the organisation profile. |
| 4.1.2 | Determine the QMS processes and their application; risk-based approach to their control; their sequence and interaction | Supported | `qms/models/registers.py` (`QmsProcess`: owner, inputs, outputs, sequence and interaction, procedures, risk); Registers → QMS processes | |
| 4.1.3 | For each process: criteria and methods, resources, monitoring and measurement, actions to achieve planned results, records | Supported | `QmsProcess` (controls, measures, linked quality objectives, audit programme lines); process measures on the analysis page (`qms/analysis.py`) | |
| 4.1.4 | Changes to QMS processes: evaluate their impact on the QMS and on devices, control them | Supported | `CHANGE_REQUEST` with no device (`QMS_SCOPE_TYPES`); `_change_scope_complete` (impact on the QMS and on devices before approval); document revisions authorised by the change | |
| 4.1.5 | Outsourced processes: monitor, ensure control, retain responsibility, written quality agreements | Supported | `Supplier` (signed evaluations with a performance summary, re-evaluation dates); `SupplierAgreement` (quality agreements with expiry); supplier on nonconformities and CAPAs | |
| 4.1.6 | Document and validate software used in the QMS, proportionate to risk, before first use and after change | Supported | `QmsSoftware` (intended use, risk, validation approach, revalidation triggers; QA's signed validation per version; flagged when the version changes); `qms/validation.py` and `run_oq` for eQMS itself | |
| 4.2.1 | QMS documentation includes quality policy, objectives, quality manual, procedures, records | Supported | `qms/models/quality.py` (`QualityObjective`); `qms/models/documents.py` (`DOC_TYPES`: POL, SOP, …) | Objectives are a register with measure, target and signed reviews. The policy and manual are controlled documents. |
| 4.2.2 | Quality manual: scope and exclusions, procedures or references, process interaction, structure | Partial | As 4.2.1 | Stored as a document. The app does not enforce the required content. Exclusions to justify are listed under 7.5 below. |
| 4.2.3 | Medical device file per device type or family | Supported | `qms/models/devices.py` (`TechnicalFileBuild`); `qms/techfile.py` (`gather`, `completeness_checks`, `approve_technical_file`) | Technical file build assembles documents, registers and a checksummed manifest. The completeness check lists gaps. |
| 4.2.4 | Document control: review and approve before issue; re-approve; revision status; versions at point of use; legibility; external documents; prevent unintended use of obsolete documents | Supported | `qms/models/documents.py` (`DocumentVersion`, doc type `EXT`, `issuer`, `next_review_date`); `qms/services.py` (independent approval with checksum, effective and supersede, withdrawal) | Point-of-use availability is organisational (the effective version is the one served). |
| 4.2.4 (obsolete documents) | Retain at least one copy of obsolete documents for the defined period | Supported | `obsolete_on` set on withdrawal; `qms/retention.py`; `retention_report` command | Withdrawn documents are locked, never deleted, and their retention end date follows the device lifetime. Documents withdrawn before this was added have no date. |
| 4.2.5 | Records: identification, storage, security, integrity, retrieval, retention and disposition; confidential health information; changes identifiable; retain for device lifetime, at least two years | Supported | `qms/models/core.py` (`AuditEvent` hash chain, `AuditedModel`, `Record`); `verify_audit` command; `qms/retention.py`; `RetentionDecision` | Disposition is a signed, immutable decision; nothing is deleted. Closed post-market reports are included. |

---

## Clause 5: Management responsibility

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 5.1 | Top management commitment: communicate importance, quality policy, objectives, management review, resources | Organisational | — | Governance matter. |
| 5.2 | Customer focus: determine and meet customer and regulatory requirements | Partial | Complaint records; design inputs | No customer requirements register beyond design inputs. |
| 5.3 | Quality policy: established, communicated, reviewed | Partial | As 4.2.1 | Stored as a document; review is its periodic-review date. |
| 5.4.1 | Measurable quality objectives at relevant levels | Supported | `QualityObjective`; `services.review_objective` | QMS-wide or per device; reviews signed by QA or Top management; overdue reviews flagged. |
| 5.4.2 | QMS planning; integrity of the QMS during change | Supported | QMS Change Requests (as 4.1.4); quality objectives; audit and review programme | The QMS plan itself is a controlled document. |
| 5.5.1 | Responsibilities and authorities defined, documented, communicated | Supported | `qms/roles.py`; `qms/workflow.py` (roles); `DeviceMembership` | Roles are per device and enforced in pages, forms and business rules. |
| 5.5.2 | Management representative appointed, with documented responsibilities and authority | Supported | `qms/models/quality.py` (`Appointment`); `services.sign_appointment`; Registers → Appointments | Appointment with responsibilities and authority, signed by top management (not the appointee); a new appointment ends the earlier one. Also used for the PRRC and UK Responsible Person. |
| 5.5.3 | Internal communication processes | Partial | `qms/notifications.py` | Email and digest exist. No communication plan record. |
| 5.6.1 | Management review at planned intervals; documented procedure; records | Supported | `MANAGEMENT_REVIEW` for a device or the whole QMS; `AuditProgrammeItem` (kind management review) raises reviews as they fall due; Top management closes with a signature | |
| 5.6.2 | Review inputs (feedback, complaints, reporting, audits, process and product monitoring, CAPA, follow-up, changes, recommendations, regulatory changes) | Supported | `qms/review_inputs.py` (input pack compiled for the review's scope and period, frozen on the record when held); `review_inputs` for recommendations and regulatory changes | |
| 5.6.3 | Review outputs: decisions and actions, resource needs | Supported | `resolution`, `resource_needs`, `actions_raised`; `_review_actions_tracked` | Decided actions must be linked to the CAPA or Change Request that carries them before the review closes. |

---

## Clause 6: Resource management

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 6.1 | Determine and provide resources | Organisational | — | |
| 6.2 | Competence: determine necessary competence; training; evaluate effectiveness; awareness; records | Supported | `RoleCompetence` (competence required per role); `CompetenceRecord`, `services.assess_competence`; `TrainingAssignment`, `services.evaluate_training`; `TrainingRecord` (external, on-the-job and other training) and `services.evaluate_training_record`; training matrix | |
| 6.3 | Infrastructure: documented requirements; maintenance activities and intervals where they affect quality; records | Supported | `InfrastructureItem` (effect on quality, maintenance activity, interval, next due); `MaintenanceRecord` signed by the person who did it | |
| 6.4 | Work environment and contamination control | Organisational | — | Physical environment. |

---

## Clause 7: Product realisation

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 7.1 | Plan product realisation: objectives, verification and validation, traceability, acceptance criteria, records | Partial | Design plan records (`DESIGN_ELEMENTS` "plan"); `StageGate`; `PMSSchedule` | Planning is a signed design record; there is no separate realisation plan record. |
| 7.1 (risk) | Risk management in product realisation | Supported | `qms/models/risk.py` (`Hazard`, `RiskControl`); CSO review and QA acceptance in `qms/services.py` | |
| 7.2.1 | Determine product requirements: customer, intended use, regulatory, user training, own requirements | Partial | `Device` (intended purpose, users, population, classifications); design inputs | User training requirements are not a field. |
| 7.2.2 | Review of requirements before commitment to supply | Organisational | — | Contract review; usually not applicable to own-brand software. |
| 7.2.3 | Communication with customers and regulators; advisory notices | Supported | Complaint, Incident and Field Safety Notice records; `RegulatorySubmission` per market (UK, EU, US) with deadlines from `QMS_SUBMISSION_RULES`, signed when submitted; `_fsca_notified` before a notice is issued | |
| 7.3.1–7.3.2 | Design and development procedures and planning: stages, reviews, V&V, responsibilities, traceability, resources | Supported | `DESIGN_ELEMENTS` ("plan"); `qms/workflow.py` (`DESIGN_CONTROL`); `qms/doc_route.py` (stage gates) | The design and development plan is a signed design record. |
| 7.3.3 | Design inputs, reviewed and approved | Supported | `DESIGN_CONTROL`: submit requires acceptance criteria; independent QA approval | Completeness of the input set is a review judgement. |
| 7.3.4 | Design outputs: meet inputs; acceptance criteria; verifiable against inputs; approved before release | Supported | Acceptance criteria required before submit; signed approval; `_design_traced` (an output needs a `satisfies` link to an approved input); `qms/trace.py` | |
| 7.3.5 | Design reviews at suitable stages, with participants and date | Supported | `_design_review_complete` | Stages are set in the design plan record. |
| 7.3.6 | Design verification per plan; records of results, conclusions and actions | Supported | `design_element` = verification; `_design_vv_evidence` (results and software version); `_design_traced` (`verifies` an approved output); trace matrix in the technical file | |
| 7.3.7 | Design validation on representative product; records identifying the product | Supported | `design_element` = validation; `_design_vv_evidence` (results and software version); `_design_traced` (`verifies` an approved input); technical file section `clinical` | The clinical evaluation report is a controlled document in the technical file. |
| 7.3.8 | Design transfer | Supported | `qms/workflow.py` (`RELEASE`: verified build, contents, anomalies, QA's signed authorisation); `Deployment` register | For software, transfer is the authorised release and its deployment. |
| 7.3.9 | Design changes: significance, review, verification, validation, approval; records | Supported | `CHANGE_REQUEST` (impact analysis, significance and notification decision with rationale, risk file check, independent approval); hazards linked | |
| 7.3.10 | Design and development file | Supported | `qms/techfile.py` (`gather`) | The technical file build includes design records, changes and the release history. |
| 7.4.1 | Purchasing process; supplier selection, monitoring and re-evaluation; records | Supported | `Supplier` (signed evaluations, re-evaluation dates, overdue flags); `services.supplier_performance` (nonconformities, CAPAs and agreements since the last evaluation, added to the signed evaluation); NCs and CAPAs by supplier on the analysis page | |
| 7.4.2 | Purchasing information; agreement to notify changes | Supported | `Supplier` purchasing fields (product or service requirements, acceptance requirements, supplier QMS and personnel requirements, `notify_changes`); `SupplierAgreement` | |
| 7.4.3 | Verification of purchased product | Supported | `Supplier.verification_method`; `SoupItem.verification`, `verified_on`; technical file completeness check | For software, the purchased product is SOUP and services. |
| 7.5.1 | Control of production and service provision; record per batch; release | Supported | Software Release record (version, build, checksum, verification evidence, instructions for use version, authorisation) | For software, the Release record is the production record. |
| 7.5.2 | Cleanliness of product | Excluded | — | Physical product. Justify in the quality manual. |
| 7.5.3 | Installation activities | Excluded | — | Unless the device is installed at sites; deployments are recorded in the deployment register. |
| 7.5.4 | Servicing activities | Excluded | — | Software maintenance is covered by Problem Reports and Change Requests. |
| 7.5.5 | Particular requirements for sterile devices | Excluded | — | |
| 7.5.6 | Validation of production and service processes, including software used in them | Supported | `QmsSoftware` with use "production and service provision" (build and deployment tools), validated by QA per version | |
| 7.5.7 | Sterilisation and sterile barrier validation | Excluded | — | |
| 7.5.8 | Identification, including UDI | Supported | `Device.basic_udi_di`; `Record.udi_di` on each release (required when the device has a Basic UDI-DI); `software_version` on records | |
| 7.5.9 | Traceability | Supported | `RecordLink` (`includes` from a release to its CRs and PRs); `Deployment` (site, release, dates); sites running an affected version on Field Safety Notices | |
| 7.5.10 | Customer property | Organisational | — | Protecting customer data is handled under UK GDPR. |
| 7.5.11 | Preservation of product | Excluded | — | Physical packaging and storage. |
| 7.6 | Control of monitoring and measuring equipment, including validation of software used for it | Supported | `QmsSoftware` with use "monitoring and measurement" (test and monitoring tools), validated by QA per version | Physical measuring equipment is excluded for a software-only device. |

---

## Clause 8: Measurement, analysis and improvement

| Clause | Requirement (summary) | Status | Evidence | Notes / gap |
|---|---|---|---|---|
| 8.2.1 | Feedback: gather and monitor information from production and post-production; input to risk management | Supported | `pms` app (`pms.models.Report`); `pms/services.py` (`promote`, `close`); risk register panel of flagged reports (`qms/views_risk.py`, `hazard_list`); `PMSSchedule` activities | Reports become linked QMS records. Reports stating harm or high severity are listed on the risk register and can't close without the outcome of the review. Trends are on the Analysis page. |
| 8.2.2 | Complaint handling: receive, record, evaluate, investigate, reporting decision, correction, justification if not investigated | Supported | `pms/services.py` (`promote`, `close`); `qms/workflow.py` (`COMPLAINT`: signed justification when not investigated, reportability decision) | A post-market complaint either becomes a QMS Complaint (and closes when it does) or is closed with QA's signed justification. |
| 8.2.3 | Reporting to regulatory authorities | Supported | `INCIDENT` workflow; `RegulatorySubmission` and `services.plan_submissions` (initial report per market, due from the date aware: UK and EU MDR Art. 87 2/10/15 days, FDA 21 CFR 803 5 working or 30 days), follow-up, final and trend (Art. 88) reports; `_initial_reports_submitted`, `_submissions_done`; pending deadlines on the record and dashboard | Deadline rules are settings to check against current regulations. |
| 8.2.4 | Internal audit: programme, objectivity, records, follow-up | Supported | `AuditProgrammeItem` (device or whole QMS); `services.generate_planned_audits`; `_auditor_independent`; `_audit_findings_followed_up` | |
| 8.2.5 | Monitoring and measurement of processes | Supported | `qms/analysis.py` (trends, CAPA ageing, audit findings, objective results, process measures); `TrendThreshold` with a CAPA when results are not achieved; PMS schedules | |
| 8.2.6 | Monitoring and measurement of product; release only when complete; identity of the person authorising release | Supported | Release authorisation: contents verified, anomalies listed, QA signature independent of the author | |
| 8.3.1 | Control of nonconforming product | Supported | `NONCONFORMANCE` workflow; `nc_disposition` | Segregation of physical product is out of scope. |
| 8.3.2 | Actions before delivery, concessions | Supported | `_concession_justified`; QA signature on disposition | |
| 8.3.3 | Actions after delivery; advisory notices | Supported | `FIELD_SAFETY` workflow (approve, issue once each market is notified, close; signed); FSCA submissions per market (FDA 21 CFR 806 10 working days) | |
| 8.3.4 | Rework | Supported | `nc_disposition` = rework, then the verify step | |
| 8.4 | Analysis of data: feedback, conformity to requirements, trends of processes and product, opportunities for preventive action; suppliers; audits; service reports | Supported | `qms/analysis.py` and the Analysis page (per device and QMS-wide: post-market reports, complaints, problem reports by severity, software item and version, incidents, nonconformities, CAPA ageing, audit findings, objectives, processes); `TrendThreshold` and `services.check_thresholds` (daily; QA notified) and `raise_trend_capa`; breaches in the management review input pack | Includes nonconformities and CAPAs by supplier. Breach CAPAs prompt the EU MDR Art. 88 trend-reporting decision. |
| 8.5.1 | Improvement | Supported | CAPA and Change Request, driven by data analysis (8.4), management review and audits | |
| 8.5.2 | Corrective action | Supported | `qms/workflow.py` (`CAPA`: root cause, approved plan, effectiveness check before close, risk file) | |
| 8.5.3 | Preventive action | Supported | `Record.capa_type`, required before planning | The same workflow covers both. |

---

## Summary

- **Supported:** regulatory reporting in the UK, EU and US and periodic reports (7.2.3, 8.2.3, 8.3.3), supplier agreements, performance and purchasing information, competence profiles and training records (4.1.5, 6.2, 7.4), analysis of data with trend thresholds that prompt a CAPA (8.2.5, 8.4, 8.5.1), process register, infrastructure maintenance and validation of software used in the QMS, production and monitoring (4.1.2, 4.1.6, 6.3, 7.5.6, 7.6), QMS-wide changes, audits and management reviews with a compiled input pack (4.1.4, 5.4.2, 5.6, 8.2.4), design traceability (7.3.4, 7.3.6, 7.3.7), software release, transfer, identification and traceability (7.3.8, 7.5.1, 7.5.8, 7.5.9, 8.2.6), post-market feedback and complaint handling (8.2.1, 8.2.2), document control (4.2.4), records and retention (4.2.5), the technical file (4.2.3), quality objectives (5.4.1), responsibilities (5.5.1), the management representative appointment (5.5.2), management review outputs (5.6.3), design planning, inputs, review, changes and file (7.3), SOUP verification (7.4.3), risk management (7.1), internal audit (8.2.4), nonconforming product (8.3), corrective and preventive action (8.5.2, 8.5.3).
- **Partial or not covered:** none in the application after Phases 0 to 8 of the [implementation plan](iso13485-implementation-plan.md); see the rows marked Partial for the remaining notes.
- **Organisational:** 5.1, 6.1, 6.4, 7.2.2, 7.5.10.
- **Excluded for a software-only device**, to justify in the quality manual: 7.5.2, 7.5.3, 7.5.4, 7.5.5, 7.5.7, 7.5.11.

## Other standards and regulations

| Requirement | Status | Evidence |
|---|---|---|
| ISO 14971 4.2: top management defines the risk acceptability policy | Partial | The matrix thresholds are settings (`QMS_RISK_*`); the policy that sets them is a document for Top management to approve |
| ISO 14971 4.3: competence of people doing risk management | Supported | `CompetenceRecord` per role |
| DCB0129: Clinical Safety Officer approves the clinical risk of each hazard | Supported | `services.signoff_hazard` (*Clinical safety review*) required before `accept_hazard`; a different person accepts |
| IEC 62304 5.1–5.7, 6, 8, 9 | Supported | Design records, Change Requests, Problem Reports, SOUP list with verification, release history in the technical file |
| IEC 62304 5.8 software release (known anomalies, archive) | Supported | Software Release record; build reference and checksum identify the archived artifact |
| UK MDR 2002 Annex I (Essential Requirements) / EU MDR Annex I (GSPR) | Supported | `ConformityRequirement` checklist per device, technical file section 4, completeness checks |
| UK MDR 2002 vigilance and field safety corrective actions | Supported | Incident and Field Safety Notice records with UK submissions to the MHRA and their deadlines; Regulatory affairs role |
| EU MDR Art. 15 PRRC; UK Responsible Person | Supported | `Appointment` signed by top management; competence in `CompetenceRecord` |
| EU MDR vigilance (Art. 87), trend reporting (Art. 88), PMSR / PSUR (Art. 85, 86) | Supported | EU submissions with Art. 87 deadlines; trend submissions and trend thresholds (Phase 6); `PERIODIC_REPORT` (PMS Report / PSUR) raised by `generate_periodic_reports` every 12 months for class IIb and III and 24 for IIa, approved independently; class III PSUR submission to the notified body |
| FDA 21 CFR 803 medical device reporting; 21 CFR 806 corrections and removals | Supported | US submissions: 30-day and 5-working-day reports (803.50, 803.53); correction and removal reports within 10 working days (806.10) |
| EN ISO 13485 Annex ZA / ZB (relationship to EU MDR / IVDR) | Supported | GSPR checklist, PRRC appointment, Basic UDI-DI and UDI-DI per release, EU vigilance, trend reporting and PSURs |
| UK GDPR Art. 35 DPIA; Art. 37 DPO | Organisational | The DPIA is a controlled document; the DPO is appointed outside SAMD_QMS |
