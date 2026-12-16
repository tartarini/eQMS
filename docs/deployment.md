# SAMD_QMS deployment guide

SAMD_QMS ships as one container image that runs the same way in development and production.
Everything needed to build, run, provision, deploy and back it up is code in this repository.

| Environment | How it runs | Defined in |
| --- | --- | --- |
| Development (your laptop) | Docker Compose: app with live reload, PostgreSQL 16, Mailpit mail catcher | `compose.yaml`, `deploy/env/dev.env` |
| Staging and production (one Linux server each) | Docker Compose: Apache (HTTPS), certbot (Let's Encrypt), app (gunicorn), scheduler, PostgreSQL 16 | `deploy/compose.prod.yaml`, `deploy/apache/` |
| Server set-up and releases | Ansible over SSH | `deploy/ansible/` |
| Site settings and secrets for each server | Inventory, `group_vars/`, `host_vars/` and the encrypted vault, in the site folder outside this repository | `../samd_shef_configuration` (template: `deploy/ansible/site.example/`) |
| Build, test, OQ evidence, image | GitHub Actions → GitHub Container Registry | `.github/workflows/ci.yml` |

Which guide to read: for a new server, [Deploying on a Linux VM](deploy-linux-vm.md). For everyday
development and releases, [Developing and releasing](developing-and-releasing.md). This page is the
reference for the running stack. The [documentation index](README.md) lists every guide.

```mermaid
flowchart LR
    Dev["Developer<br/>make dev"] -->|git push / tag v1.0.0| CI["GitHub Actions<br/>tests on PostgreSQL · run_oq · build · smoke test · scan"]
    CI -->|image :1.0.0| GHCR["ghcr.io/ORG/samd_qms"]
    CI -->|OQ evidence artifact| QA["QA review"]
    Ops["Operator<br/>make deploy ENV=production VERSION=1.0.0"] -->|Ansible over SSH| Server
    GHCR -->|docker compose pull| Server
    subgraph Server["Production server (Ubuntu 24.04)"]
      Apache["Apache :443<br/>Let's Encrypt via certbot"] --> App["app<br/>gunicorn"]
      Scheduler["scheduler<br/>daily jobs + backup"] --> DB
      App --> DB[("PostgreSQL 16<br/>internal network")]
      App --> Media[("media volume")]
      Scheduler --> Backups[("/var/backups/samd_qms")]
    end
    Backups -->|nightly, required on production| Offsite["Off-site: backup VM (rsync)<br/>or Google shared drive (rclone, encrypted)"]
```

## Development

Requirements: Docker with the Compose plugin, and `make`.

```bash
make dev            # build and start; app at http://localhost:8000, emails at http://localhost:8025
make demo           # load the three demo devices and users (password demo-pass-123)
make test           # run the test suite against the dev PostgreSQL (browser tests skipped: no browser in the image)
make oq NAME="You"  # OQ evidence on your machine against the dev PostgreSQL, browser tests included
make shell          # Django shell
make manage CMD="createsuperuser"
make jobs           # also run the scheduler
make dev-reset      # wipe the dev database, files and backups
```

The source folder is mounted into the container, so code changes reload immediately. After pulling
new code, run `make dev` again: it rebuilds the image, and migrations run when the app starts. To
refresh the demo data, run `make dev-reset`, `make dev`, then `make demo`
(see [Update an existing dev instance](developing-and-releasing.md#update-an-existing-dev-instance-after-code-changes)). The
container migrates the database on start (`QMS_MIGRATE_ON_START=1`). Every email the app sends
appears in Mailpit. To try single sign-on locally, register a test app with the provider (ORCID
has a sandbox), add its `SSO_*` values to `deploy/env/dev.env`, and use
`http://localhost:8000/accounts/<provider>/login/callback/` as the redirect URL (Google and
Microsoft accept `localhost` over HTTP for testing).

### Without Docker (virtualenv, e.g. in PyCharm)

`scripts/local.sh` runs the app in `.venv`, with PostgreSQL 16 from docker compose as its database
(the same engine as production; started automatically, so Docker must be running) and emails
printed to the console. It needs Python 3.12 or newer (3.13 matches production). For SQLite
instead, set `DATABASE_URL=sqlite:///db.sqlite3` in `.env.local`.

```bash
scripts/local.sh setup            # .venv, requirements, Chromium, .env.local, migrate, demo data
scripts/local.sh setup --clean    # ...or an empty QMS (seed_qms) and a superuser instead
scripts/local.sh run              # http://localhost:8000 (migrates first)
scripts/local.sh test             # python manage.py test qms
scripts/local.sh ui [--headed]    # browser interface tests (Playwright, Chromium)
scripts/local.sh oq "Your Name"   # OQ evidence in ./oq_evidence
scripts/local.sh jobs             # the daily jobs once: PMS activities, reminders, audit check
scripts/local.sh check            # system checks and missing migrations
scripts/local.sh manage createsuperuser
scripts/local.sh migrate          # apply pending migrations (backs up first; also runs after git pull)
scripts/local.sh backup           # back up the local database and uploads to backups/local/
scripts/local.sh restore DIR      # restore a backup folder, then migrate it (see developing-and-releasing.md)
scripts/local.sh reset            # empty the local database and delete ./media (backs up first)
```

Local settings live in `.env.local` (created by `setup`, not committed). `DATABASE_URL` there
selects the database. For emails in a mail catcher instead of the console, start it with
`docker compose up -d mail` and uncomment the `DJANGO_EMAIL_*` lines there.

In PyCharm, use `.venv/bin/python` as the project interpreter and a Django server (or
`manage.py runserver`) run configuration with the `.env.local` values as its environment.

Single sign-on locally: the sign-in page only shows providers that have credentials. Without
any, sign in with a demo user or a superuser. Invitations need single sign-on to register a new
person, so to try that flow configure a test app (Google, or the ORCID sandbox for sign-in) in
`.env.local`, or create the invited person's account in `/admin/` and accept while signed in.

## Releases and CI

1. Merge to `main`: CI runs the checks, the full suite on PostgreSQL 16, `run_oq` (evidence kept
   as a build artifact for 90 days), shellcheck, Compose and Ansible syntax checks, then builds the
   image, smoke-tests it as the unprivileged user, scans it with Trivy (report only) and pushes
   `:main` and `:sha-<commit>` for staging.
2. When ready to release, tag it: `git tag v1.0.0 && git push --tags`. CI pushes `:1.0.0`. This is
   the version you validate and deploy. Download the tag's OQ evidence artifact and file it as a
   controlled record.
3. Make the image private or public in GitHub's package settings. For a private image, give the
   server a read-only token (`vault_registry_user`, `vault_registry_token`).

## Production server

For a step-by-step guide to a new VM on Ubuntu or a Red Hat-family system, with Let's Encrypt
certificates, see [Deploying on a Linux VM](deploy-linux-vm.md). For the day-to-day loop of
developing locally and releasing to staging and production, see
[Developing and releasing](developing-and-releasing.md).

### What you need

- A server running Ubuntu 24.04 LTS (or 22.04, or Debian 12): 2 vCPU, 4 GB RAM and 40 GB disk
  is ample to start, in a UK data centre or as your data protection impact assessment requires.
- A DNS name pointing at it (e.g. `qms.example.org`), with ports 80 and 443 open to the
  internet so certbot can obtain the TLS certificate.
- An SMTP relay account for notifications.
- An off-site backup location (required for production): another VM or server reachable over
  SSH, or a Google shared drive (see [Off-site backups](#off-site-backups)).
- On your machine: `ansible-core` (`pip install ansible-core`) and SSH access with sudo.

### First-time set-up

```bash
# From the repository root. The site folder holds this server's settings and secrets and is not
# part of the repository: keep it in a private git repository or in a backup.
cp -r deploy/ansible/site.example ../samd_shef_configuration
cd ../samd_shef_configuration
$EDITOR inventory.ini            # set your server names
$EDITOR group_vars/qms/vars.yml                   # domain, emails, image, SSO client ids, admin_ssh_keys
cp vault.example.yml group_vars/qms/vault.yml     # secrets
$EDITOR group_vars/qms/vault.yml
echo 'a long random passphrase' > ~/.samd_qms_vault_pass && chmod 600 ~/.samd_qms_vault_pass
ansible-vault encrypt group_vars/qms/vault.yml    # commit only the encrypted file
cd -                                              # back to the repository root
make provision ENV=staging
make deploy ENV=staging VERSION=1.0.0
```

The site folder is `../samd_shef_configuration`, beside the repository by default, and every Ansible path in
this guide (`inventory.ini`, `group_vars/`, `host_vars/`) is relative to it. To keep it elsewhere,
set `QMS_SITE_DIR` for each `make` command, for example
`QMS_SITE_DIR=~/qms-site make deploy ENV=staging VERSION=1.0.0`.

`provision.yml` installs Docker from Docker's repository, configures log rotation, creates the
deploy user (SSH keys only) and directories, hardens SSH (no passwords, no root login), enables
the firewall (22, 80, 443 only; SSH may forward only to the admin tunnel port), fail2ban, automatic security updates and time sync, and
schedules the nightly off-site copy of backups when `backup_offsite_method` is set.

Then create the first administrator and set up roles and teams:

```bash
ssh qmsdeploy@qms.example.org
cd /opt/samd_qms && docker compose -f compose.prod.yaml exec app python manage.py createsuperuser
```

A QMS admin manages SAMD_QMS overall and is the only one who can appoint Device admins. Create
one with the command below. It asks for the password at a prompt (nothing is written to the
shell history), puts the account in the QMS admin group, and records the creation in the audit
trail. It does not give access to the Django admin; that still needs `createsuperuser`.

```bash
scripts/remote.sh -e production manage create_qms_admin <username> --email <address>
```

### The first device

Nobody can hold a working role until a device exists, and creating a device needs a role on one.
So create the first device once, after the first QMS admin, by either of two routes. Both leave the
same records and audit trail: the account that creates the device becomes its QA and Device admin,
and the device gets the standard PMS schedule.

**Web.** The QMS admin signs in and chooses **Devices → New device** (QA can do this too). Enter the
name and the short code, then save. The other particulars can follow.

**Command line.** Use this when the web form cannot be used. Run it from your workstation:

```bash
scripts/remote.sh -e production manage create_device --name "PredicTTE" --code PTTE \
  --actor <username> --note "First device, Change Request CR-001"
```

The command changes nothing if the name or code already exists, or if the account is unknown or
inactive. Check the name and code before you run it. To correct them later, edit the device in the
app, so the change is audited. Do not load demo data (`make demo`, `seed_qms --demo`) on production.

Then add the people who will work on the device from its team page, and give each one a working
role (Engineer, QA or Clinical Safety Officer) on it.

### Working on the server day to day

`scripts/remote.sh` wraps the routine SSH work. It finds the server in
`inventory.ini` in the site folder (first host under `[staging]` or `[production]`) and logs in as
the deploy user (`qmsdeploy`), so your SSH key must be in `admin_ssh_keys`. Staging is the
default; add `-e production` for production, which asks you to type the host name before any
command that can change data.

```bash
scripts/remote.sh status                     # containers, /healthz, disk, last deployments
scripts/remote.sh health                     # /healthz as seen from your machine
scripts/remote.sh logs app                   # follow logs (app, scheduler, web, certbot, db)
scripts/remote.sh ssh                        # shell in /opt/samd_qms
scripts/remote.sh verify-audit               # check the audit hash chain
scripts/remote.sh backup before-sso-change   # backup now, with a label
scripts/remote.sh backups                    # list backups on the server
scripts/remote.sh fetch-backup 20261109T023000Z-scheduled   # copy one to ./backups/staging/
scripts/remote.sh offsite-backup             # copy backups off-site now
scripts/remote.sh -e production tunnel       # Django admin at https://localhost:8443/admin/
scripts/remote.sh -e production createsuperuser
scripts/remote.sh -e production manage create_qms_admin <username> --email <address>
scripts/remote.sh -e production manage send_alert "IQ-04 test"
```

Or through make: `make remote ENV=production CMD="status"`.

Override the connection with `QMS_REMOTE_HOST`, `QMS_REMOTE_USER`, `QMS_REMOTE_PORT`,
`QMS_REMOTE_DIR` and `QMS_REMOTE_DOMAIN`. A fetched backup holds QMS records: keep it on an
encrypted disk and delete it when done (`backups/` is ignored by git). Changes made through
`manage` or `shell` bypass the application's workflows; record why under a Change Request or
deviation.

A typical cycle for a new release:

1. `scripts/local.sh test` (or `make test`) and open a pull request; CI runs the suite and OQ.
2. Merge, tag `vX.Y.Z`, wait for CI to publish the image and the OQ evidence.
3. `make deploy ENV=staging VERSION=X.Y.Z`, then `scripts/remote.sh status` and the PQ checks.
4. With the Change Request approved: `make deploy ENV=production VERSION=X.Y.Z`, then
   `scripts/remote.sh -e production status`.

### Deploying a release

```bash
make deploy ENV=production VERSION=1.0.0
```

`deploy.yml` refuses placeholder or weak secrets and unpinned versions, and on production also
refuses to run without off-site backups and the signer rule (below). It writes `.env` and
`app.env` (mode 0600), pulls the image, takes a `pre-deploy` backup if the app is running, applies
migrations, starts all services and waits for them to be healthy, checks
`https://<domain>/healthz` reports the new version, verifies the audit chain, and appends a line
to `/opt/samd_qms/DEPLOYMENTS.log`. Deploy to staging first; production deployments need an
approved Change Request in SAMD_QMS.

### What runs on the server

| Service | Role | Notes |
| --- | --- | --- |
| `web` (Apache) | HTTPS on 443, HTTP→HTTPS redirect, HSTS, security headers | Serves the app and the admin site on 8443; `/media/` and the public `/admin/` are never served |
| `certbot` | Issues the Let's Encrypt certificate and renews it twice a day | Apache reloads by itself when a renewed certificate appears |
| `app` | gunicorn, 3 workers × 2 threads | Read-only filesystem, no Linux capabilities, unprivileged user 10001; health check on `/healthz` |
| `scheduler` | Daily jobs (UTC): 02:30 backup, 03:00 audit verification, 05:30 PMS activities, 05:45 reminders, 05:55 document git sync (only if `QMS_DOCS_GIT_REPO` is set) | Each failure emails `QMS_ALERT_EMAILS` |
| `scheduler` (every minute) | Sends queued notifications and retries emails that failed (up to 5 attempts, then marked failed in the inbox) | Failures are logged |
| `db` | PostgreSQL 16 | On an internal network with no internet route and no published port |

Data lives in Docker volumes `samd_qms_pgdata`, `samd_qms_media`, `samd_qms_letsencrypt` and `samd_qms_tls`, and
backups in `/var/backups/samd_qms`. A server with several instances runs `app`, `scheduler` and
`db` once per instance (volumes `samd_qms_<instance>_*`), and `web` and `certbot` once, in the
shared proxy (see "Several instances on one server").

### Off-site backups

Production refuses to deploy without an off-site copy of its backups. Set backup_offsite_method
in group_vars to rsync (another VM or server reachable over SSH) or gdrive (a Google shared drive,
encrypted before upload with rclone crypt, through a service account that is a content manager of
the drive). Provisioning schedules the nightly copy after the local backup. To copy now, run
scripts/remote.sh offsite-backup. Keep a copy of the encryption passwords and the vault passphrase
outside the server: without them the off-site copies cannot be decrypted.

### Backups and restore

Every night `backup.sh` writes `/var/backups/samd_qms/<timestamp>-scheduled/` containing a
PostgreSQL dump, a tarball of uploaded files, and `manifest.json` with SHA-256 checksums and the
latest audit-trail hash. Backups older than `BACKUP_RETENTION_DAYS` (30) are pruned locally.

#### Off-site backups

A backup on the same VM is lost with the VM, so production must copy backups elsewhere
(finding F5; `deploy.yml` refuses production without it). At 04:15 UTC
`/opt/samd_qms/offsite-backup.sh` copies new backup folders off-site, never changes copies
already there, deletes off-site copies older than `backup_offsite_keep_days` (365), appends a
line to `/opt/samd_qms/OFFSITE.log`, and emails `QMS_ALERT_EMAILS` if it fails. Choose one
method in `group_vars/production/vars.yml`:

**Another VM or server** (`backup_offsite_method: rsync`)

1. On the backup host, create a user and directory, e.g. `backup@backup.example.org:/srv/samd_qms/`.
2. Add the deploy user's public key from the QMS server (`/home/qmsdeploy/.ssh/id_ed25519.pub`;
   create it with `ssh-keygen -t ed25519` as `qmsdeploy` if missing) to the backup user's
   `authorized_keys`, prefixed with `restrict` (no forwarding or terminal). Don't use a forced
   `rrsync` command: the script also runs `find` there to remove copies past the keep period.
3. Set `backup_offsite_target: backup@backup.example.org:/srv/samd_qms/` and run
   `make provision ENV=production`. Accept the host key once:
   `scripts/remote.sh -e production ssh`, then `ssh backup@backup.example.org exit`.

The backup host should be in a different data centre or account from the QMS server, with disk
encryption, and nobody who administers the QMS server should be able to delete its copies.

**Google shared drive** (`backup_offsite_method: gdrive`)

Backups are encrypted on the QMS server with an `rclone` crypt remote before upload, so Google
(and anyone with access to the drive) sees only encrypted names and contents.

1. In Google Cloud, create a project and a service account with no roles; create a JSON key for it.
   Enable the Google Drive API in that project.
2. Create a shared drive (e.g. "SAMD_QMS backups") and add the service account's email as a
   **Content manager**. Keep human members to the people responsible for recovery.
3. In `group_vars/production/vars.yml`: `backup_offsite_method: gdrive` and
   `backup_gdrive_shared_drive_id` (the id at the end of the shared drive's URL).
4. In the vault: `vault_backup_gdrive_service_account_json` (the key file's contents),
   `vault_backup_crypt_password` and `vault_backup_crypt_salt` (two different random values of
   24+ characters). **Store the two crypt values outside the server and the vault as well**
   (e.g. in the organisation's password manager): without them the off-site copies cannot be
   decrypted.
5. `make provision ENV=production`, then `scripts/remote.sh -e production offsite-backup` to
   run it once and check `OFFSITE.log`.

To restore from the drive on a rebuilt server (after `make provision`):

```bash
ssh qmsdeploy@qms.example.org
rclone lsf offsite:                                   # list backup folders (names decrypted)
rclone copy offsite:<timestamp>-scheduled /var/backups/samd_qms/<timestamp>-scheduled
```

then follow the disaster recovery steps below. From the rsync host, copy the folder back with
`rsync` the same way.

Check off-site copies weekly with `scripts/remote.sh -e production status` (last lines of
`OFFSITE.log`), and include restoring from the off-site copy in the quarterly restore test.

**Prove restores work** (validation IQ-08, then quarterly):

```bash
make restore-test ENV=production
```

This restores the newest backup into a throwaway PostgreSQL container on the server, checks the
checksums, verifies the audit chain and confirms the latest audit hash matches the manifest, then
removes everything it created.

**Disaster recovery** (production data lost or corrupted):

```bash
ssh qmsdeploy@qms.example.org && cd /opt/samd_qms
docker compose -f compose.prod.yaml stop app scheduler
docker compose -f compose.prod.yaml exec db dropdb -U qms qms
docker compose -f compose.prod.yaml exec db createdb -U qms qms
docker compose -f compose.prod.yaml run --rm --no-deps -e RESTORE_FORCE=1 \
  app /app/deploy/scripts/restore.sh /backups/<timestamp>-scheduled
docker compose -f compose.prod.yaml up -d
```

Record the recovery as an incident in SAMD_QMS, including the data-loss window (time of the
backup to time of failure).

### Rolling back a release

If the release did not change the database (`migrations=False` in `DEPLOYMENTS.log`), deploy the
previous version: `make deploy ENV=production VERSION=<previous>`. If it did, restore the
`pre-deploy` backup taken by that deployment (disaster-recovery steps above, using that folder),
then deploy the previous version.

### Publishing under a path, e.g. `https://vht.shef.ac.uk/qms`

For a host you run for SAMD_QMS alone, the site can sit under a path instead of the root of the
domain. Set the path for that server in a host variables file, named after the inventory entry:

```yaml
# ../samd_shef_configuration/host_vars/vht.shef.ac.uk.yml   (not secret; in the site folder, not the repository)
qms_url_prefix: "/qms"
```

Then deploy as usual (`make deploy ENV=production VERSION=X.Y.Z`). The server's Apache serves the
app at `https://<domain>/qms/`, redirects `https://<domain>/` there, and the Let's Encrypt
certificate is for `<domain>` as before. Then:

- Register the single sign-on callback at each provider as
  `https://<domain>/qms/accounts/<provider>/login/callback/` (the old root callbacks no longer work).
- The uptime check is `https://<domain>/qms/healthz`; `scripts/remote.sh health` and `status` read
  the prefix from the server's `.env`.
- Administration is `https://localhost:8443/qms/admin/` through `scripts/remote.sh tunnel` (the
  command prints the address).
- Leave `qms_url_prefix` empty for a server that has its own domain, such as the planned VM.

The prefix is also set in the app as `QMS_URL_PREFIX` (see the settings reference). Development
and tests leave it empty.

### Several instances on one server, e.g. one per device

One VM can run a separate SAMD_QMS for each device, such as `https://predictte.samd.shef.ac.uk`
next to `https://samd.shef.ac.uk/qms`. Each instance has its own database, uploaded files,
containers, backups, off-site copies, secret key and administration port. Nothing is shared
between them except the server and one Apache in front of them all (the shared proxy).

```
                    ┌─ shared proxy (/opt/samd_qms_edge): Apache on 80/443, certbot ──┐
  predictte.samd…  ─┤  network samd_qms_edge (internal)                                │
  samd…/qms        ─┘        │                               │
              samd_qms_predictte (app, scheduler, db)   samd_qms (app, scheduler, db)
              /opt/samd_qms_predictte                    /opt/samd_qms
              /var/backups/samd_qms_predictte            /var/backups/samd_qms
              admin: localhost:8444                      admin: localhost:8443
```

Each instance is one line in the inventory with the VM as `ansible_host`, and three settings in
its host variables file:

```ini
# ../samd_shef_configuration/inventory.ini
[production]
qms.samd.shef.ac.uk       ansible_host=samd.shef.ac.uk ansible_user=...
predictte.samd.shef.ac.uk ansible_host=samd.shef.ac.uk ansible_user=...
```

```yaml
# ../samd_shef_configuration/host_vars/predictte.samd.shef.ac.uk.yml
qms_instance: predictte      # folders, Compose project and volumes: samd_qms_predictte
qms_shared_proxy: true       # served by the shared proxy, not its own Apache
qms_admin_port: 8444         # admin tunnel port, unique on the server
# The domain is the inventory name unless qms_domain is set. Certificates as for any server:
qms_letsencrypt_dir: /etc/letsencrypt
qms_tls_name: samd.shef.ac.uk  # the university's *.samd.shef.ac.uk certificate covers it
```

The original instance keeps `qms_instance` empty, so it keeps `/opt/samd_qms`, its volumes,
backups, secret key and database password; add `qms_shared_proxy: true` to its host variables.
Every other instance gets its own secret key and database password, derived from the vault's.
Do not set `qms_dir` or `backup_host_dir` in `group_vars`: they follow from `qms_instance`. The
playbooks refuse instances that would share a name, folder, domain and path, or admin port.

Two instances can also share a domain under different paths (`qms_domain: samd.shef.ac.uk` with
`qms_url_prefix: "/predictte"`), which needs no new DNS record. Each then gets its own cookies.

To add an instance:

1. DNS: a record for the new name pointing at the VM (a wildcard `*.samd.shef.ac.uk` covers every
   device), and a certificate that covers it. A wildcard certificate covers one label only:
   `predictte.samd.shef.ac.uk`, not `qms.predictte.samd.shef.ac.uk`.
2. Add the inventory line and host variables above.
3. `make provision ENV=production`: creates the instance's folders, the shared proxy's folder, and
   allows the new admin port through SSH.
4. `make deploy ENV=predictte.samd.shef.ac.uk VERSION=X.Y.Z`: deploys that instance only and brings
   the shared proxy up to date. `make deploy ENV=production` deploys every instance in turn. The
   deploy checks the site from the server itself, so it succeeds before the DNS record exists.
5. Register the single sign-on callback for the new domain at each provider, and create its
   first administrator: `scripts/remote.sh -e production -i predictte createsuperuser`.

`scripts/remote.sh` takes `-i INSTANCE` for every command (`status`, `logs`, `backup`, `tunnel`
on the instance's admin port, ...); without it, it works on the original instance.

Moving a server from one instance to several: the first deploy with `qms_shared_proxy: true`
stops that instance's own Apache and certbot and starts the shared proxy in their place, so the
site is unavailable for a few seconds. Its data and volumes are not touched.

### Administration (`/admin/`) through an SSH tunnel

Django admin can change accounts, groups and settings outside the QMS workflows, so it is not
served on the public site: `https://<domain>/admin/` returns 404 (finding F7). Apache serves the
whole app, admin included, as a second site `https://localhost:8443` that Compose publishes on
the server's loopback interface only, and sshd allows the deploy user to forward to that port
and nothing else.

```bash
scripts/remote.sh -e production tunnel     # keep it open; Ctrl-C to close
# then browse to https://localhost:8443/admin/
```

The certificate is self-signed (made on the first start of the web container), so the browser warns once for `localhost`. Sign
in with an administrator's password (single sign-on users have none; give administrators a
password with `scripts/remote.sh -e production createsuperuser` or `manage changepassword`).
Admin logins appear in the audit trail like any other.

### Who may sign on production

Electronic signatures need a verified identity (finding F6). On production, two settings restrict
signing to accounts connected to one of the listed providers, with a verified email address at one
of the listed domains:

- `qms_signer_sso_providers`: set to `google` in the site folder's `group_vars/production/vars.yml`.
- `qms_signer_email_domains`: defaults to `qms_sso_allowed_domains`.

Everyone else, superusers included, is refused at the signature with a message to connect their
organisation account under **Connected accounts**. Staging and development leave both empty, so
demo and test accounts can sign. `deploy.yml` refuses production if either is empty, or if a listed
provider has no client ID or no secret. The steps for setting up the providers are in
[Single sign-on: step by step](single-sign-on.md).

### Monitoring

- Point an uptime monitor at `https://<domain>/healthz` (returns 200 with the version, 503 if the
  database or storage fails). It reveals no data.
- Alerts arrive by email when a scheduled job fails. Check them daily.
- Logs: `docker compose -f compose.prod.yaml logs -f app` (or `web`, `certbot`, `scheduler`, `db`).

## Settings reference

The paths below are in the site folder (`../samd_shef_configuration`), not in the repository.

| Where | Setting |
| --- | --- |
| `group_vars/qms/vars.yml` | `qms_image`, `qms_version`, `qms_domain`, `qms_url_prefix` (per host: `host_vars/<host>.yml`), `qms_product_name`, `acme_email`, SMTP, `alert_emails`, `qms_sso_allowed_domains`, SSO client ids, `admin_ssh_keys`, `backup_retention_days`, `backup_offsite_*`, `backup_gdrive_*`, `gunicorn_workers` |
| `group_vars/production/vars.yml` | Production only: `qms_signer_sso_providers`, `qms_signer_email_domains`, the off-site backup method and target |
| `group_vars/qms/vault.yml` (encrypted) | `vault_django_secret_key`, `vault_postgres_password`, `vault_smtp_password`, `vault_registry_*`, `vault_sso_*_secret`, `vault_backup_gdrive_service_account_json`, `vault_backup_crypt_*` |
| `/opt/samd_qms/.env` (rendered) | Values substituted into `compose.prod.yaml` |
| `/opt/samd_qms/app.env` (rendered) | Application environment; see `deploy/env/app.env.example` |

## Validation mapping

| Validation step | Performed by |
| --- | --- |
| IQ-01 Environment and versions | `provision.yml`; image labels and `/healthz` version; `DEPLOYMENTS.log` |
| IQ-02 Settings, `check --deploy` | `deploy.yml` templates; CI "Production settings check" |
| IQ-03 HTTPS, cookies, session time-out | Apache + Django security settings (active when `DJANGO_DEBUG=0`); verify in a browser; `https://<domain>/admin/` returns 404 and admin works only through `scripts/remote.sh tunnel` |
| IQ-04 Email | Send a test with `docker compose ... exec app python manage.py send_alert "IQ-04 test"` |
| IQ-05 Single sign-on | SSO client ids/secrets in Ansible vars and vault; on production, `app.env` has `QMS_SIGNER_SSO_PROVIDERS` and `QMS_SIGNER_EMAIL_DOMAINS`, and a password-only account is refused at a signature |
| IQ-06 Audit trail | `deploy.yml` runs migrations and `verify_audit` |
| IQ-07 Scheduled jobs and alerts | `scheduler` service; test with `exec scheduler python manage.py run_scheduler --once verify_audit` |
| IQ-08 Backup and restore | `backup.sh` nightly; `make restore-test`; `offsite-backup.sh` succeeds (`OFFSITE.log`) and a backup restored from the off-site copy verifies |
| OQ | CI `run_oq` artifact for the release tag, or `make oq` |
