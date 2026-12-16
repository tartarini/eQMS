#!/usr/bin/env bash
# Day-to-day work on a remote SAMD_QMS server (staging or production VM) over SSH.
# Set-up and releases stay in Ansible (make provision / make deploy); this script is for
# looking at a running server and doing the routine jobs by hand.
#
#   scripts/remote.sh [-e ENV] [-i INSTANCE] COMMAND [ARGS...]
#
#   ENV: staging (default) or production. INSTANCE: on a server with several instances (one per
#   device), which one, e.g. -i predictte for /opt/samd_qms_predictte; default: the original
#   instance in /opt/samd_qms. Also QMS_INSTANCE.
#
#   status               containers, health, disk, last deployments
#   health               fetch https://DOMAIN/healthz from here (version, commit, status)
#   logs [SERVICE]       follow logs (app, scheduler, web, certbot, db; default all)
#   ssh                  interactive shell on the server in the app directory
#   manage ARGS...       run a manage.py command in the app container
#   shell                Django shell in the app container
#   createsuperuser      create an administrator account
#   verify-audit         check the audit trail hash chain
#   backup [LABEL]       take a backup now (default label: manual)
#   backups              list backups on the server
#   fetch-backup NAME    copy one backup folder here, to ./backups/ENV/NAME (contains QMS data)
#   deployments          show DEPLOYMENTS.log
#   tunnel               Django admin through SSH at https://localhost:PORT/admin/ (the
#                        instance's admin port: 8443, or its own on a shared server)
#   offsite-backup       copy backups off-site now (also runs nightly), then show the log
#
# The server is the first host under [ENV] in the site folder's inventory.ini (QMS_SITE_DIR,
# default ../samd_shef_configuration). Override with
# QMS_REMOTE_HOST, QMS_REMOTE_USER (default qmsdeploy), QMS_REMOTE_PORT (22),
# QMS_REMOTE_DIR (/opt/samd_qms[_INSTANCE]), QMS_REMOTE_DOMAIN (default: QMS_DOMAIN in the
# instance's .env on the server).
# On production, commands that can change data ask for confirmation (QMS_YES=1 skips it).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME=staging
INSTANCE="${QMS_INSTANCE:-}"
die() { printf 'remote.sh: %s\n' "$*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    -e|--env) ENV_NAME="${2:?--env needs a name}"; shift 2 ;;
    --env=*)  ENV_NAME="${1#*=}"; shift ;;
    -i|--instance) INSTANCE="${2:?--instance needs a name}"; shift 2 ;;
    --instance=*)  INSTANCE="${1#*=}"; shift ;;
    *) break ;;
  esac
done

usage() { awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; }

inventory_host() {
  local inv="${QMS_SITE_DIR:-$ROOT/../samd_shef_configuration}/inventory.ini"
  [[ -f "$inv" ]] || return 0
  # The address is ansible_host when the line sets one (as Ansible does), else the first column.
  awk -v env="[$ENV_NAME]" '
    /^\[/ { in_env = ($1 == env); next }
    in_env && NF && $1 !~ /^[#;]/ {
      host = $1
      for (i = 2; i <= NF; i++) if ($i ~ /^ansible_host=/) host = substr($i, 14)
      print host; exit
    }' "$inv"
}

[[ "$INSTANCE" =~ ^[a-z0-9]{0,20}$ ]] || die "instance: lower-case letters and digits only"
PROJECT="samd_qms${INSTANCE:+_$INSTANCE}"   # as deploy/ansible/tasks/instance.yml names it
HOST="${QMS_REMOTE_HOST:-$(inventory_host)}"
USER_="${QMS_REMOTE_USER:-qmsdeploy}"
PORT="${QMS_REMOTE_PORT:-22}"
DIR="${QMS_REMOTE_DIR:-/opt/$PROJECT}"
BACKUP_HOST_DIR="${QMS_REMOTE_BACKUPS:-/var/backups/$PROJECT}"
COMPOSE="docker compose --project-directory $DIR -f $DIR/compose.prod.yaml"

need_host() {
  [[ -n "$HOST" ]] || die "no host for '$ENV_NAME'. Copy deploy/ansible/site.example to \
../samd_shef_configuration (or QMS_SITE_DIR), set inventory.ini there, or set QMS_REMOTE_HOST."
}

# Run a command on the server. -t gives a terminal (for shells, logs and prompts).
on_server() {
  local tty=()
  if [[ "$1" == "-t" ]]; then tty=(-t); shift; fi
  need_host
  ssh ${tty[@]+"${tty[@]}"} -p "$PORT" "$USER_@$HOST" "$@"
}

confirm_production() {
  [[ "$ENV_NAME" == "production" && "${QMS_YES:-0}" != "1" ]] || return 0
  printf 'PRODUCTION (%s): %s\n' "$HOST" "$1"
  read -r -p "Type the host name to continue: " answer
  [[ "$answer" == "$HOST" ]] || die "cancelled"
}

# A value from the instance's .env on the server (QMS_DOMAIN, QMS_URL_PREFIX, QMS_ADMIN_PORT).
env_value() { on_server "sed -n 's/^$1=//p' $DIR/.env"; }

quote_args() { local out=() a; for a in "$@"; do out+=("$(printf '%q' "$a")"); done; echo "${out[*]}"; }

command="${1:-help}"
shift || true
case "$command" in
  status)
    on_server "set -e
      echo '== containers'; $COMPOSE ps
      prefix=\$(sed -n 's/^QMS_URL_PREFIX=//p' $DIR/.env)
      domain=\$(sed -n 's/^QMS_DOMAIN=//p' $DIR/.env)
      echo; echo '== health'
      curl -fsS --max-time 10 --resolve \$domain:443:127.0.0.1 https://\$domain\$prefix/healthz || echo 'healthz FAILED'
      echo; echo '== disk'; df -h / $BACKUP_HOST_DIR | sed 1d
      echo; echo '== last deployments'; tail -n 5 $DIR/DEPLOYMENTS.log 2>/dev/null || echo 'none yet'
      echo; echo '== off-site backups'; tail -n 3 $DIR/OFFSITE.log 2>/dev/null || echo 'never run'"
    ;;
  health)
    need_host
    # The public path prefix (QMS_URL_PREFIX, e.g. /qms) is read from the server's .env.
    domain="${QMS_REMOTE_DOMAIN:-$(env_value QMS_DOMAIN)}"
    curl -fsS --max-time 10 "https://$domain$(env_value QMS_URL_PREFIX)/healthz"; echo
    ;;
  logs)
    on_server -t "$COMPOSE logs -f --tail=200 $(quote_args "$@")"
    ;;
  ssh)
    on_server -t "cd $DIR && exec \$SHELL -l"
    ;;
  manage)
    (( $# )) || die "usage: remote.sh manage COMMAND [ARGS...]"
    confirm_production "manage.py $*"
    on_server -t "$COMPOSE exec app python manage.py $(quote_args "$@")"
    ;;
  shell)
    confirm_production "Django shell (full database access, changes are not audited)"
    on_server -t "$COMPOSE exec app python manage.py shell"
    ;;
  createsuperuser)
    confirm_production "create a superuser"
    on_server -t "$COMPOSE exec app python manage.py createsuperuser"
    ;;
  verify-audit)
    on_server "$COMPOSE exec -T app python manage.py verify_audit"
    ;;
  backup)
    label="${1:-manual}"
    [[ "$label" =~ ^[a-z0-9-]+$ ]] || die "label: lower-case letters, digits and - only"
    on_server "$COMPOSE exec -T app /app/deploy/scripts/backup.sh $label"
    ;;
  backups)
    on_server "ls -1t $BACKUP_HOST_DIR | head -n 30; du -sh $BACKUP_HOST_DIR"
    ;;
  fetch-backup)
    name="${1:?usage: remote.sh fetch-backup NAME (see: remote.sh backups)}"
    [[ "$name" =~ ^[0-9TZ]+-[a-z0-9-]+$ ]] || die "not a backup folder name: $name"
    need_host
    dest="$ROOT/backups/$ENV_NAME/$name"
    mkdir -p "$dest"
    chmod 700 "$ROOT/backups" "$ROOT/backups/$ENV_NAME"
    echo "Copying $name to $dest. It holds QMS records: keep it encrypted and delete it when done."
    rsync -a -e "ssh -p $PORT" "$USER_@$HOST:$BACKUP_HOST_DIR/$name/" "$dest/"
    ;;
  deployments)
    on_server "cat $DIR/DEPLOYMENTS.log 2>/dev/null || echo 'none yet'"
    ;;
  tunnel)
    # /admin/ is not served publicly (finding F7). The server's Apache serves the whole app,
    # admin included, as https://localhost:PORT on its loopback interface only (8443, or one
    # port per instance on a shared server), and sshd allows forwarding to those ports only.
    # The same local port must be free: the app checks the host and port it is reached on.
    need_host
    prefix="$(env_value QMS_URL_PREFIX)"
    admin_port="$(env_value QMS_ADMIN_PORT)"; admin_port="${admin_port:-8443}"
    echo "Admin for $ENV_NAME${INSTANCE:+ ($INSTANCE)}: https://localhost:$admin_port$prefix/admin/  (Ctrl-C closes the tunnel)"
    echo "The certificate is self-signed: accept the browser warning for localhost."
    ssh -N -o ExitOnForwardFailure=yes -p "$PORT" \
      -L "127.0.0.1:$admin_port:127.0.0.1:$admin_port" "$USER_@$HOST"
    ;;
  offsite-backup)
    on_server "$DIR/offsite-backup.sh && tail -n 5 $DIR/OFFSITE.log"
    ;;
  help|-h|--help) usage ;;
  *) usage; exit 2 ;;
esac
