# ISO 13485 implementation plan

This plan closes the gaps found by checking eQMS against BS EN ISO 13485:2016+A11:2021, clause by clause. The status of each clause is in [iso13485-compliance-matrix.md](iso13485-compliance-matrix.md).

Phases are ordered by regulatory risk first, then by dependencies. Sizes: **S** is about a day, **M** a few days, **L** a week or more.

Every phase finishes with:

- new user requirement IDs in `qms/validation.py`, each with tests;
- the compliance matrix updated for the clauses the phase covers;
- the OQ (`manage.py run_oq`) re-run, with signed evidence stored for the release.

## Decisions taken

| # | Question | Decision |
|---|---|---|
| 1 | How records that apply to the whole QMS, not one device, are scoped | Make `Record.device` optional and add a scope field (`device` or `qms`) |
| 2 | Markets for regulatory reporting | UK (MHRA), EU (competent authorities, EUDAMED) and US (FDA) |
| 3 | Clauses that don't apply to a software-only device | Justify the physical parts of 7.5 (cleanliness, sterile devices, sterilisation, preservation) as exclusions in the quality manual. Cover 7.6 through the register of software used in the QMS (Phase 5). |

## Phase 0: Quick fixes (S each)

| Item | Clause | Change |
|---|---|---|
| Duplicate requirement IDs | 4.1.6 | Give URS-126 to URS-132 unique IDs and add a test that fails on duplicates |
| Version of what was tested | 7.3.6, 7.3.7 | Require `software_version` on verification and validation records |
| Change significance | 7.3.9 | Require a significance decision and a "notify the approved body?" answer before a Change Request is approved |
| Management representative | 5.5.2 | A signed appointment record, built like the PRRC one |
| Compliance matrix | — | Fix the known errors: 4.1 numbering, stale line references, overstated 4.1.6, 8.2.2 and 8.2.3, missing `pms` app, re-scoped 6.3 |

## Phase 1: Link post-market reports to the QMS (M), clauses 8.2.1 and 8.2.2

- A **"Promote to Complaint / Incident"** action on a post-market `Report`. It creates a QMS `Record` linked back to the report and copies the details, harm and screenshots.
- **Closing rule:** a complaint or vigilance report can be closed only once its linked Complaint is closed, or with a QA-signed "not a complaint" justification. This replaces the free status change in `pms/views.py` `triage_update`.
- Reports that state harm or severity are flagged for hazard review in the risk register.
- Post-market reports come under `qms/retention.py`.

## Phase 2: Software release and deployment (L), clauses 7.5.1, 7.3.8, 8.2.6, 7.5.8 and 7.5.9

For a software-only device, this record covers production, design transfer and product release.

- **New record type `RELEASE`** per device. Steps: draft, verification complete, QA-signed release authorisation, deployed.
- **Fields:** version, build ID and checksum, the Change Requests and Problem Reports included, verification and validation evidence, known open problems each with a justification (IEC 62304 5.8), instructions-for-use version, and a UDI-DI for the version.
- **Deployment register:** which site runs which version, and since when. Field Safety Notices can target the affected sites.
- The technical file's release history comes from Release records rather than Change Request `fix_version`.

## Phase 3: Design traceability (M), clauses 7.3.4 and 7.3.6

- A `satisfies` link type (output to input), alongside the existing `verified_by`.
- An output can't be approved unless it is linked to an approved input. A verification can't be approved unless it is linked to the outputs it verifies.
- A **trace matrix** per device (input, output, verification, validation) with gaps highlighted, included in the technical file build.

## Phase 4: Records that apply to the whole QMS (L), clauses 5.6, 4.1.4 and 5.4.2

- **Prerequisite:** optional `Record.device` plus a scope field (decision 1).
- **QMS Change Request:** a variant with fields for impact on the QMS and impact on devices, linked to the document versions it changes. The software-item check doesn't apply.
- **Management review:** reviews scheduled at planned intervals, and an input pack compiled automatically and attached as a frozen snapshot. The pack covers complaints, CAPAs, audits, nonconformities, post-market activity, objectives and suppliers since the last review.
- Internal audits can also be scoped to the whole QMS.

## Phase 5: Registers (M each), clauses 6.3, 4.1.6, 7.5.6, 7.6, 4.1.2 and 4.1.3

All three follow the existing schedule-with-overdue-flags pattern (`PMSSchedule`, `AuditProgrammeItem`).

- **Infrastructure register:** hosting, CI/CD, backups and monitoring. Each item has a supplier, quality impact, maintenance activity and interval, with signed maintenance records and overdue flags.
- **Register of software used in the QMS:** GitHub, CI, e-signature tooling, test and monitoring tools, and eQMS itself. Each entry records intended use, risk, validation approach, validated version, revalidation trigger and a signed validation record.
- **Process register:** owner, inputs and outputs, linked SOPs, measures and risk level. The audit programme and management review draw on it.

## Phase 6: Data analysis (M–L), clauses 8.4 and 8.2.5

- A dashboard per device and for the whole QMS:
  - complaint and problem report rates by severity, software item and version;
  - CAPA ageing;
  - audit findings;
  - nonconformities by supplier;
  - objective results;
  - the measures from the process register.
- A threshold breach prompts a CAPA. This also feeds EU MDR Art. 88 trend reporting.

## Phase 7: Suppliers and competence (M), clauses 7.4, 4.1.5 and 6.2

- **Suppliers:** quality agreements linked to each supplier, with an expiry date. Nonconformities and CAPAs link to the supplier involved. The performance summary is shown at re-evaluation. Purchasing requirements become structured fields.
- **Competence:** the competence required for each role, and a general training record (external or on-the-job) with an effectiveness check.

## Phase 8: Reporting in the UK, EU and US (M), clauses 8.2.3 and 7.2.3, Annex ZA

- Regulatory submissions per market, as child records of Incidents and Field Safety Notices: authority, type, due date, submitted date and reference.
- Deadlines per jurisdiction: MHRA, EU MDR Art. 87 and FDA 21 CFR 803.
- An EU post-market report record (PMSR for class I, PSUR for class IIa and above) whose periodicity follows the device class.

## Status

All phases are implemented, one stacked pull request each (merge in order):

| Phase | Pull request |
|---|---|
| 0 Foundations | #27 |
| 1 Post-market reports into the QMS | #28 |
| 2 Software release and deployment | #29 |
| 3 Design traceability | #30 |
| 4 QMS-wide records, review programme, input pack | #31 |
| 5 Process, infrastructure and QMS software registers | #32 |
| 6 Analysis of data and trend thresholds | #33 |
| 7 Suppliers and competence | #34 |
| 8 Regulatory reporting in the UK, EU and US; PSURs | see the Phase 8 pull request |

The vigilance deadline rules (`QMS_SUBMISSION_RULES`) and PSUR intervals (`QMS_PERIODIC_REPORT_MONTHS`) are settings: check them against the current regulations and your procedures. The partial rows left in the compliance matrix are met by controlled documents (quality manual, quality policy, communication plan, customer requirements) rather than application features.
