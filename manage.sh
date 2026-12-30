#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077
mkdir -p hrone-trust
chmod 755 hrone-trust
command -v docker >/dev/null
docker compose version >/dev/null
compose(){ docker compose -p jspl-dining "$@"; }
require_env(){ [[ -f .env ]] || { echo "Run bash manage.sh install first"; exit 1; }; }
port(){ sed -n 's/^APP_PORT=//p' .env; }
health(){ require_env; for ((i=0;i<60;i++)); do if curl -fsS --max-time 3 "http://127.0.0.1:$(port)/health"; then echo; return; fi; sleep 2; done; compose logs --tail=50 app; return 1; }
admin_bootstrap(){
 if ! grep -q '^DINING_ADMIN_HASH_B64=' .env; then
  local secret digest
  read -rsp "Initial Dining admin password: " secret; echo
  [[ "$secret" =~ ^[A-Za-z0-9_-]{8,128}$ ]] || { echo "Use 8–128 letters, numbers, underscores or hyphens for bootstrap"; return 1; }
  compose build app
  digest="$(printf '%s' "$secret" | compose run --rm --no-deps -T app python -c 'import sys,base64; from argon2 import PasswordHasher; print(base64.b64encode(PasswordHasher().hash(sys.stdin.read()).encode()).decode())')"
  unset secret
  [[ "$digest" =~ ^[A-Za-z0-9+/=]+$ ]] || return 1
  printf '\nDINING_ADMIN_HASH_B64=%s\n' "$digest" >> .env
  chmod 600 .env
 fi
}
install(){
 if [[ ! -f .env ]]; then
  p=3006
  [[ "$p" =~ ^[0-9]{1,5}$ ]] && ((10#$p>=1 && 10#$p<=65535)) || { echo "Invalid port"; exit 1; }
  if ss -H -ltn "sport = :$p" | grep -q .; then echo "Port already in use"; exit 1; fi
  printf 'APP_PORT=%s\nPOSTGRES_PASSWORD=%s\n' "$p" "$(openssl rand -hex 32)" > .env
 fi
 admin_bootstrap
 compose config --quiet
 compose up -d --build
 health
 [[ "$(port)" == 3006 ]] || { echo 'Dining Mailcow integration requires port 3006'; return 1; }
 bash scripts/mailcow-proxy.sh
}
confirm(){ read -rp "Type $1 to confirm: " answer; [[ "$answer" == "$1" ]]; }
case "${1:-menu}" in
 menu) echo "install | update | reset | restart | stop | status | logs | health | proxy | hrone | backup | restore | uninstall"; read -rp "Action: " action; exec bash "$0" "$action";;
 install) install;;
 update) require_env; git diff --quiet && git diff --cached --quiet || { echo "Tracked local changes; aborting"; exit 1; }; git pull --ff-only origin main; exec bash "$0" apply-update;;
 apply-update) require_env; admin_bootstrap; compose config --quiet; compose up -d --build --remove-orphans; health; bash scripts/mailcow-proxy.sh;;
 reset) require_env; confirm RESET || exit 1; compose down -v --remove-orphans; install;;
 hrone|essl) require_env; python3 scripts/configure-hrone.py; compose up -d --no-deps --force-recreate app; health; echo "Verify attendance in the authenticated admin dashboard";;
 restart) require_env; compose restart; health;;
 stop) require_env; compose stop;;
 status) require_env; compose ps;;
 logs) require_env; compose logs --tail=100 -f;;
 health) health;;
 proxy) require_env; [[ "$(port)" == 3006 ]] || exit 1; bash scripts/mailcow-proxy.sh;;
 backup) require_env; mkdir -p backups; f="backups/dining-$(date -u +%Y%m%dT%H%M%SZ).dump"; compose exec -T db pg_dump -U dining -Fc dining > "$f.tmp"; mv "$f.tmp" "$f"; echo "$f";;
 restore) require_env; f="${2:-}"; [[ -f "$f" ]] || { echo "Usage: bash manage.sh restore FILE"; exit 1; }; confirm RESTORE || exit 1; compose stop app; compose exec -T db pg_restore -U dining -d dining --clean --if-exists --single-transaction --exit-on-error < "$f"; compose up -d app; health;;
 uninstall) require_env; confirm UNINSTALL || exit 1; compose down --remove-orphans; echo "Containers removed; database volume and .env retained.";;
 *) echo "Unknown action"; exit 2;;
esac
