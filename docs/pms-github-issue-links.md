# Linking PMS reports to GitHub issues (design)

Status: **design, not built.** This describes how a post-market surveillance report (feedback,
complaint or suspected incident, in the `pms` app) is linked to a GitHub issue that records the
engineering fault, so that the QMS and the bug tracker can be traced to each other. It extends the
existing `ExternalIssue` link table, which stores a pasted URL and makes no GitHub calls today
(see [post-market-surveillance.md](post-market-surveillance.md#links-to-external-issues) and
requirement URS-124).

## Decisions

| Topic | Decision |
| --- | --- |
| Repository | One private GitHub repository per device, recorded on `Device`. A report's issues go only to its device's repository. |
| Credential | One GitHub App, installed on each device repository and on no other. Tokens are minted per request from the App's installation. |
| Who acts | QMS staff with triage rights: link, change, unlink, open. |
| Who sees links | Anyone with an active `DeviceMembership` on the report's device, any role: sees the reference, title, state and link. Read only. |
| End users | No active membership on the device: see no GitHub links or GitHub text. Enforced in the query and the view, not only the template. |
| Scope of visibility | Per report. Membership on device A does not reveal links on device B's reports. |

## Two ways to report an issue

**Open:** create a new GitHub issue from the report.

1. Triage staff choose *Open GitHub issue*. The repository is the device's; there is no choice to make.
2. Save a `pending` link row, then search the repository for the marker `[PMS-00012]`. If an issue
   with the marker exists (an earlier attempt that timed out), reuse it.
3. Otherwise create the issue. Title: `[PMS-00012] <report title>`. Labels: `pms` plus any that
   exist. Body: the reference, kind, device code, software version, environment, and a link back to
   the QMS record. No description, reporter identity, patient or harm details.
4. Store the issue number, title and state, and mark the link `linked`.

Data sent to GitHub: the minimised body above. This is a transfer of health-related information to
a third party and needs the information-governance and DPIA sign-off before use.

**Select:** link an existing GitHub issue.

1. Triage staff enter an issue number or URL. A number is taken against the device's repository; a
   URL must name that repository, or it is refused.
2. Read the issue (`GET /repos/{repo}/issues/{n}`). Refuse it if it is a pull request. Store the
   number, title and state.
3. Nothing about the report is sent to GitHub.

Data flow: inbound only. The issue's title and state come into the QMS, so engineers should not put
sensitive detail in issue titles.

**Change** unlinks one issue and links another in one transaction, with a required reason.
**Unlink** marks the link removed with a required reason. Neither closes or edits the GitHub issue.

## Data model

Extend `pms.ExternalIssue` (one migration):

- `number` (integer), `title`, `state` (open or closed), `synced_at`, `link_status`
  (`pending`, `linked`, `failed`).
- `link_reason`, `removed_at`, `removed_by`, `removed_reason`. Unlinked rows are kept.
- Replace `unique_together(report, url)` with a conditional unique constraint on
  `(report, repo, number)` where `removed_at` is null, so an unlinked issue can be linked again.

Extend `qms.Device`:

- `github_repo` (`owner/repo`, blank means no GitHub links for this device).
- `github_installation_id` (the App installation for that repository).

No GitHub token, private key or installation token is stored in the database. The App private key
is read from the environment or the vault (`QMS_GITHUB_APP_ID`, `QMS_GITHUB_APP_KEY_PATH`).

## GitHub App

- Permissions: **Issues: read and write**. Nothing else. No contents, no pull requests, no
  webhooks.
- Installed only on device repositories, selected individually. Not on the whole organisation.
- Installation tokens last one hour and are requested for each operation.
- One private key covers every installation. If it is compromised, every device repository is
  exposed, so rotate it if anyone who held it leaves, and review the installation list when a
  device is added or retired.

## Sync

- `manage.py sync_github_issues` runs hourly from a systemd timer. It refreshes `title` and `state`
  for linked issues on active devices with a repository.
- The report page has a *Refresh* button that does the same for one report.
- No inbound webhook endpoint on the production server.
- A closed GitHub issue shows a badge on the report. The report's status does not change; closing it
  remains a staff decision.

## Failure handling

- **Open:** a timeout leaves a `pending` row. The retry searches for the marker before creating, so
  no duplicate is made. A failed attempt shows an error and the row can be retried or removed.
- **Select:** nothing is written, so a failure leaves nothing to clean up.
- All GitHub calls use a 10-second timeout. Rate-limit responses are shown to the user and not
  retried in a loop.

## Audit

Every link, change, unlink, open and refresh is recorded with `_actor` and `_comment`:
"Linked GitHub issue #N in <repo>", "Opened GitHub issue #N in <repo>", "Unlinked GitHub issue #N:
<reason>".

## Validation

- Replace URS-124 wording. Its text currently says the app does not call the tracker's API, and that
  reporters link issues. Both change.
- New requirements, each traced to tests in `pms/test_pms.py`, using mocked HTTP because CI has no
  GitHub access:
  - Staff can open, select, change and unlink an issue on their device's repository.
  - An issue on another repository is refused.
  - A pull request is refused.
  - Open sends only the minimised body (test the body contents, not just that a call was made).
  - A retried open reuses the issue with the marker.
  - A user with an active membership on the device sees the links; a user with no membership sees
    none, and the page contains no GitHub text.
  - A member of device A does not see links on a device B report.
  - A device without `github_repo` has no GitHub actions.
- Update the in-app help (`make test` checks help coverage) and
  [post-market-surveillance.md](post-market-surveillance.md).

## Rollout

1. Migration, device repository fields, read-only cached state, and the visibility rules.
2. Select, change and unlink.
3. Open, with the pending-row retry.
4. Hourly sync and the reverse view (GitHub issue to reports).
5. Validation sign-off and the information-governance review before any production use.

## Open items

- Whether device members should see the issue title, or only the reference and state. The title is
  the most useful part and the most likely to carry engineering detail.
- Whether one report can have several linked issues. The table already allows it; the design keeps
  it, with one marked as primary.
- Where the App private key is kept in production: the Ansible vault is the default.
