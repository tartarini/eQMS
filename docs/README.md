# SAMD_QMS documentation

Start here. This page lists every guide in the repository and says which one to read for a task.
The project overview, module list and quick start are in the [README](../README.md).

## Find the right guide

| I want to… | Read |
| --- | --- |
| Try SAMD_QMS on my own machine | [README: quick start](../README.md#quick-start) (with Docker, or without it) |
| Change the code and get it released | [Developing and releasing](developing-and-releasing.md) |
| Set up a new server from nothing (Ubuntu, Debian or Red Hat) | [Deploying on a Linux VM](deploy-linux-vm.md), starting at section 1 |
| Look up a deployment setting, backup, restore or rollback | [Deployment guide](deployment.md) |
| Set up sign-in with Google, Microsoft, ORCID and others | [Single sign-on: step by step](single-sign-on.md) |
| Understand the architecture, rules and data model before changing code | [Developer guide](developer-guide.md) |
| Validate SAMD_QMS for regulated use | [Developer guide: validation](developer-guide.md#validation) and [deployment guide: validation mapping](deployment.md#validation-mapping) |
| Document a software medical device in SAMD_QMS | [Documenting a SaMD](samd-documentation-guide.md) |
| Check how ISO 13485 clauses 4 to 8 are covered | [ISO 13485 coverage matrix](iso13485-compliance-matrix.md) |
| Review the post-market surveillance design | [Post-market surveillance](post-market-surveillance.md) and [reporting requirements](pms-reporting-requirements.md) |
| Learn how to use the app | In-app help at `/help/` (every page has a **Help** link) |

## All guides

| Guide | For | What it covers | Status |
| --- | --- | --- | --- |
| [README](../README.md) | Everyone | Overview, modules, quick start, single sign-on, running it for real | Current |
| [Developer guide](developer-guide.md) | Developers, validators | Architecture, core invariants, data model, workflow engine, audit trail, signatures, access control, settings reference, testing, common changes, validation | Current |
| [Developing and releasing](developing-and-releasing.md) | Developers, release managers | The everyday loop, pull requests, release candidates to staging, releases to production, recovering from a bad release | Current |
| [Deploying on a Linux VM](deploy-linux-vm.md) | Server administrators | Step by step: a new virtual machine with a Let's Encrypt certificate, on Ubuntu, Debian, Red Hat or by hand on other rebuilds | Current |
| [Single sign-on: step by step](single-sign-on.md) | Server administrators | Register the app with Google (or Microsoft), set the values in the configuration repository, check the result, troubleshoot | Current |
| [Deployment guide](deployment.md) | Server administrators | Reference for the production stack: day-to-day work, releases, backups and restore, rollback, settings, signing rules, validation mapping | Current |
| [Documenting a SaMD](samd-documentation-guide.md) | Quality and regulatory staff | How to document a software medical device from the start, or retrofit an existing one, mapped to SAMD_QMS records | Practical guide, not legal advice |
| [ISO 13485 coverage matrix](iso13485-compliance-matrix.md) | Quality staff, auditors | Which ISO 13485 clauses 4 to 8 the application supports, and where it does not | Point-in-time review (commit `af25ec8`); check it again after changes |
| [Post-market surveillance](post-market-surveillance.md) | Developers, quality staff | The `pms` app: who can report, the report types, links to external issue trackers | Current; see its "Still to do" section |
| [PMS reporting requirements](pms-reporting-requirements.md) | Quality staff, developers | Research note: competitor features, regulatory requirements, form field lists | Research input, not a regulatory opinion; each claim is tagged [P], [S] or [V] |
| In-app help (`qms/help/`) | End users | Help for every page and form field, shipped with each release | Current for the release in use |

## Which guide to update

| When you change… | Update |
| --- | --- |
| A setting read by the application | The settings reference in the [developer guide](developer-guide.md#settings-reference) |
| An Ansible variable or the site folder | The settings tables in the [deployment guide](deployment.md#settings-reference) and the steps in the [VM guide](deploy-linux-vm.md) |
| A sign-in provider, its callback address or the signing rule | [Single sign-on: step by step](single-sign-on.md) |
| The release or CI procedure | [Developing and releasing](developing-and-releasing.md) |
| A requirement or a test | The [developer guide's validation section](developer-guide.md#validation) and `qms/validation.py` |
| Anything a user sees | The in-app help in `qms/help/`, not these guides |

## Terms used in these guides

- **Site folder:** the directory, outside this repository, that holds one installation's
  inventory, settings, per-host overrides and encrypted secrets. It defaults to
  `../samd_shef_configuration` (beside the repository). Start it from `deploy/ansible/site.example`.
  `QMS_SITE_DIR` points the `make` commands at a different folder.
- **Environment:** *development* is your own machine (`make dev`). *Staging* and *production* are
  servers managed by Ansible; `ENV=` picks one from the site inventory.
- **Release:** an image that CI builds from a tag `vX.Y.Z`. Deploy it with `VERSION=X.Y.Z`.
  Production refuses `latest`, `main` and unpinned versions.
- **Pre-deploy backup:** the backup taken before each release changes the database. A rollback
  across a migration needs it.
- **OQ evidence:** the report from `make oq` (or `manage.py run_oq`). It shows the test results
  traced to each user requirement, for one release.
- **Device and role:** people belong to a device's team with a role on that device. See
  [access control](developer-guide.md#access-control-and-single-sign-on).

## Conventions

- Commands run from the repository root unless a block says otherwise.
- `qms.example.org` stands for your server name. Replace it everywhere.
- Each guide should say what it is for at the top. If a guide disagrees with the code, the code
  is right, and the guide should be fixed in the same change.
