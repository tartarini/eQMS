# Post-market surveillance (the `pms` app)

The `pms` app takes feedback, complaints and suspected incidents about a device from the people
who use it: QMS staff, clinicians, patients and carers. Each report gets a reference number
(`PMS-00001`) and is kept as a QMS record.

## Who can report, and how

- **Anyone who reports must be signed in.** Two ways in:
  - **Single sign-on** with the providers the QMS already uses (Google, Microsoft, LinkedIn, ORCID,
    GitHub), where the provider is configured.
  - **A local account.** New end users register at `/pms/register/` with a name, email, username,
    password and the kind of user they are (clinician, patient, carer or other). The account is
    inactive until they open the activation link sent to their email. The link expires after
    `QMS_PMS_ACTIVATION_DAYS` (2) and works once.
- **Two-factor sign-in is mandatory** on every `/pms/` page, and on every SAMD_QMS page in
  production (`QMS_TWO_FACTOR=1`, set by the production Ansible group; development, staging and
  the tests leave it off). The first time, the person sets up an
  authenticator app (any TOTP app) and enters a code. After that, each session needs a code,
  whether the person signed in with a password or with single sign-on. This is enforced by
  `pms.middleware.TwoFactorMiddleware`. Recovery codes are offered by allauth as a fallback.
- QMS staff use their existing accounts. Anyone with a QMS role can see and triage reports;
  raising a QMS record or closing a report needs a role on the report's device.

## Reports

| Kind | For | Required beyond the summary and description |
| --- | --- | --- |
| Feedback | Opinions and suggestions | Device |
| Complaint | Dissatisfaction with the device, its labelling or service | Device, what happened to the patient (harm) |
| Suspected incident or malfunction | Something that may be a vigilance matter | Device, date and time it happened, date the manufacturer became aware, harm, type of problem, severity, role in using the device |

For a suspected incident, the reporting clock runs from the date of awareness. The report shows the
latest dates for each period in `QMS_VIGILANCE_DEADLINES` (2, 10 and 15 days). Verify these periods
against current guidance before relying on them (see the research note).

### Details the reporter gives

Complaints and suspected incidents also take these (optional unless marked required above):

- **When:** the date and time it happened.
- **Device in use:** operating system, browser, the other features of the device in use (model,
  settings, the screen or feature, connected accessories), and the network used, if it may matter.
- **The problem:** the type (stopped, wrong output, error, slow, hard to use, labelling, data lost,
  security, other), its severity (low, medium, high, critical), a description and the steps taken.
- **Screenshots:** up to five pictures (PNG, JPEG, GIF or WebP), each under 10 MB. Each is checked
  to be a picture of its type and kept with a SHA-256 checksum. Only the reporter and QMS staff can
  open them.
- **Their role in using the device:** user or patient, carer, clinical staff, support team, or
  quality assurance staff. Clinicians, patients and carers are offered their usual role.
- **Who may contact them:** technical support, the device's reference contact person, and/or named
  device staff. Naming someone is possible only for people on that device's team, and needs the
  manufacturer-contact permission to be ticked. Staff are listed by name when the report is sent,
  and that list is kept with the report.

Feedback keeps the short form.

Reporters see only their own reports. QMS staff see all reports and set the status
(new, triaged, under investigation, closed).

## Into the QMS (ISO 13485 8.2.1, 8.2.2)

A report is the intake. The QMS record raised from it carries the investigation, the
reportability decision and the signatures.

- **Raise a QMS record.** On the report, under Triage, QMS staff on the device's team choose
  **Complaint**, **Incident** or **Problem Report** (the default follows the kind of report) and
  select **Raise QMS record**. The record starts with the report's details: title, description,
  steps, software version, severity, whether the patient was harmed, the date of awareness and the
  source. It links back to the report, which keeps the reporter's details and screenshots. The
  report moves to *Under investigation*. A report links to at most one QMS record.
- **Closing.** Status can be set by hand to New, Triaged or Under investigation, but not to
  Closed. **Close report** applies these rules (`pms/services.py`):
  - With a QMS record: the report closes once that record is closed or rejected.
  - A complaint or suspected incident with no QMS record: only with a written justification of
    why it is not handled as a complaint or incident, signed by QA on the device. The reporter
    can't sign the closure of their own report.
  - Feedback with no QMS record: with a written reason.
- **Risk management.** A report that states harm (minor, serious or death) or a high or critical
  severity is an input to risk management. Open ones are listed at the top of the risk register,
  and they can't close without the outcome of the review: risk register updated, already covered
  by an existing hazard, or not related to a hazard.
- **Retention.** Closed reports are kept for the same period as other QMS records (the longer of
  the device lifetime and the minimum) and appear on the retention page when it ends.
- **Audit trail.** Every change to a report, including its QMS link and closure, is in the audit
  trail; a signed closure also appears under Signatures.

## Links to external issues

A reporter can link a report to an issue already raised in a bug tracker, by pasting its address
(`https://` only). GitHub, GitLab, Bitbucket and Jira links get a readable reference, such as
`acme/app#12`. Other https links are kept as given. The app does not call the tracker's API.

Linking reports to a device's GitHub repository through a GitHub App (open, select, change and
unlink, with visibility limited to people on the device) is designed in
[pms-github-issue-links.md](pms-github-issue-links.md). It is not built yet.

## Where the design comes from

[pms-reporting-requirements.md](pms-reporting-requirements.md) is the research note: the
competitor comparison, the regulatory matrix, and the field lists the forms are built from.

## Still to do

- Verify the EU Art. 87 and UK vigilance periods against primary sources, and the SaMD
  classification of each release (not yet researched).
- Attachments other than screenshots (for example logs) on reports.
- A phone-width and browser check of the surveillance pages.
