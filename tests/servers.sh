#!/usr/bin/env bash
# Syntax-validate every generated server snippet with the real servers.
# Missing tools are skipped (CI installs them all); a present tool that
# rejects a snippet fails the script.
set -eu
cd "$(dirname "$0")/.."
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/www"
echo ok > "$TMP/www/index.html"

PROFILES="crawlers all crawlers/combined all/combined user-agents"

if command -v nginx >/dev/null; then
  for profile in $PROFILES; do
    cat > "$TMP/nginx.conf" <<EOF
pid $TMP/nginx.pid;
error_log $TMP/nginx-error.log;
events {}
http {
    access_log off;
    server {
        listen 127.0.0.1:18080;
        include $PWD/$profile/nginx.conf;
        location / { return 200 "ok"; }
    }
}
EOF
    nginx -t -q -p "$TMP" -c "$TMP/nginx.conf"
    echo "nginx ok: $profile/nginx.conf"
  done
else
  echo "skip nginx (not installed)"
fi

if command -v apache2 >/dev/null; then
  MODDIR="$(apache2 -V 2>/dev/null | sed -n 's/.*-D HTTPD_ROOT="\(.*\)".*/\1/p')"
  [ -d /usr/lib/apache2/modules ] && MODDIR=/usr/lib/apache2/modules
  for profile in $PROFILES; do
    cat > "$TMP/apache.conf" <<EOF
ServerRoot "$TMP"
ServerName localhost
PidFile $TMP/apache.pid
ErrorLog $TMP/apache-error.log
Listen 127.0.0.1:18081
LoadModule mpm_event_module $MODDIR/mod_mpm_event.so
LoadModule authn_core_module $MODDIR/mod_authn_core.so
LoadModule authz_core_module $MODDIR/mod_authz_core.so
LoadModule authz_host_module $MODDIR/mod_authz_host.so
DocumentRoot "$TMP/www"
<Directory "$TMP/www">
    Include $PWD/$profile/apache.conf
</Directory>
EOF
    apache2 -t -f "$TMP/apache.conf" >/dev/null
    echo "apache ok: $profile/apache.conf"
  done
else
  echo "skip apache2 (not installed)"
fi

if command -v caddy >/dev/null; then
  for profile in $PROFILES; do
    cat > "$TMP/Caddyfile" <<EOF
{
    admin off
    auto_https off
}
http://127.0.0.1:18082 {
    import $PWD/$profile/Caddyfile
    respond "ok"
}
EOF
    caddy validate --config "$TMP/Caddyfile" --adapter caddyfile >/dev/null 2>&1
    echo "caddy ok: $profile/Caddyfile"
  done
else
  echo "skip caddy (not installed)"
fi

if command -v haproxy >/dev/null; then
  for profile in $PROFILES; do
    {
      echo "global"
      echo "defaults"
      echo "    mode http"
      echo "frontend fe"
      echo "    bind 127.0.0.1:18083"
      cat "$profile/haproxy.cfg"
      echo "    default_backend be"
      echo "backend be"
      echo "    http-request return status 200 content-type text/plain string ok"
    } > "$TMP/haproxy.cfg"
    haproxy -c -q -f "$TMP/haproxy.cfg"
    echo "haproxy ok: $profile/haproxy.cfg"
  done
else
  echo "skip haproxy (not installed)"
fi

if command -v nft >/dev/null; then
  for file in anthropic.nft crawlers/anthropic.nft all/anthropic.nft; do
    if err="$(nft --check --file "$file" 2>&1)"; then
      echo "nft ok: $file"
    elif echo "$err" | grep -qi "operation not permitted"; then
      echo "skip nft check for $file (netlink not permitted in this environment)"
    else
      echo "$err" >&2
      exit 1
    fi
  done
else
  echo "skip nft (not installed)"
fi

echo "All available server validations passed"
