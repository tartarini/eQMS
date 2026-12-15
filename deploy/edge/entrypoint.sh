#!/bin/sh
# Start the shared Apache proxy for several SAMD_QMS instances (deploy/edge/compose.edge.yaml).
#
#   entrypoint.sh           render the sites, then run Apache (the container's entrypoint)
#   entrypoint.sh reload    render the sites again and reload Apache gracefully (deploy.yml,
#                           after it changes sites.conf.template)
#
# sites.conf.template (written by deploy.yml) names each site's certificate as @CERT:name@ and
# @KEY:name@, where name is a folder under /etc/letsencrypt/live/. Until that certificate exists,
# a temporary self-signed one lets Apache start and answer the ACME challenge. Every hour, if a
# certificate has been renewed, the sites are rendered again and Apache reloads gracefully.
set -eu

TEMPLATE=/etc/apache2-templates/sites.conf.template
RENDERED=/usr/local/apache2/conf/extra/qms.conf
TLS=/usr/local/apache2/tls
mkdir -p "$TLS" "$(dirname "$RENDERED")"

# Certificate folder names used by the sites (also the self-signed one of the default site).
names() {
  grep -o '@CERT:[^@]*@' "$TEMPLATE" | sed -e 's/^@CERT://' -e 's/@$//' | sort -u
}

self_signed() {  # self_signed FILE-STEM COMMON-NAME DAYS
  if [ ! -s "$1.crt" ]; then
    openssl req -x509 -newkey rsa:2048 -nodes -days "$3" -subj "/CN=$2" \
      -addext "basicConstraints=critical,CA:FALSE" \
      -keyout "$1.key" -out "$1.crt" 2>/dev/null
  fi
}

render() {
  out="$RENDERED.new"
  cp "$TEMPLATE" "$out"
  for name in $(names); do
    case "$name" in
      *[!A-Za-z0-9._-]*) echo "certificate name '$name' may only contain letters, digits, . _ -" >&2; exit 1 ;;
    esac
    le=/etc/letsencrypt/live/$name
    if [ -s "$le/fullchain.pem" ]; then
      cert="$le/fullchain.pem"; key="$le/privkey.pem"
    else
      self_signed "$TLS/fallback-$name" "$name" 30
      cert="$TLS/fallback-$name.crt"; key="$TLS/fallback-$name.key"
    fi
    sed -i -e "s|@CERT:$name@|$cert|g" -e "s|@KEY:$name@|$key|g" "$out"
  done
  mv "$out" "$RENDERED"
}

fingerprint() {
  for name in $(names); do
    f=/etc/letsencrypt/live/$name/fullchain.pem
    if [ -s "$f" ]; then sha256sum "$f"; else echo "none $name"; fi
  done | sha256sum | cut -d' ' -f1
}

# Administration sites: one self-signed certificate for localhost, kept in the tls volume.
self_signed "$TLS/admin" localhost 3650

if [ "${1:-}" = "reload" ]; then
  render
  httpd -t
  httpd -k graceful
  echo "Reloaded Apache with the new sites."
  exit 0
fi

render
httpd -t
loaded=$(fingerprint)

(
  while sleep 3600; do
    now=$(fingerprint)
    if [ "$now" != "$loaded" ]; then
      if render && httpd -t >/dev/null 2>&1 && httpd -k graceful; then
        loaded=$now
        echo "Reloaded Apache with the renewed certificates."
      else
        echo "Reloading Apache with the renewed certificates failed; retrying in an hour." >&2
      fi
    fi
  done
) &

exec httpd-foreground
