#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077
command -v docker >/dev/null
docker compose version >/dev/null
compose(){ docker compose -p jspl-dining "$@"; }
require_env(){ [[ -f .env ]] || { echo "Run bash manage.sh install first"; exit 1; }; }
ensure_admin(){ require_env; if ! grep -q '^DINING_ADMIN_PASSWORD=.' .env; then
  printf '\nDINING_ADMIN_PASSWORD=%s\n' "$(openssl rand -hex 24)" >> .env
  echo 'Admin password generated. Retrieve securely from .env on the server.'
 fi; }
port(){ sed -n 's/^APP_PORT=//p' .env; }
health(){ require_env; for ((i=0;i<60;i++)); do if curl -fsS --max-time 3 "http://127.0.0.1:$(port)/health"; then echo; return; fi; sleep 2; done; compose logs --tail=50 app; return 1; }
install(){
 if [[ ! -f .env ]]; then
  p=3006
  [[ "$p" =~ ^[0-9]{1,5}$ ]] && ((10#$p>=1 && 10#$p<=65535)) || { echo "Invalid port"; exit 1; }
  if ss -H -ltn "sport = :$p" | grep -q .; then echo "Port already in use"; exit 1; fi
  printf 'APP_PORT=%s\nPOSTGRES_PASSWORD=%s\n' "$p" "$(openssl rand -hex 32)" > .env
 fi
 ensure_admin
 compose config --quiet
 compose up -d --build
 health
 [[ "$(port)" == 3006 ]] || { echo 'Dining Mailcow integration requires port 3006'; return 1; }
 bash scripts/mailcow-proxy.sh
}
confirm(){ read -rp "Type $1 to confirm: " answer; [[ "$answer" == "$1" ]]; }
case "${1:-menu}" in
 menu) echo "install | update | reset | restart | stop | status | logs | health | proxy | backup | restore | uninstall"; read -rp "Action: " action; exec bash "$0" "$action";;
 install) install;;
 update) require_env; git diff --quiet && git diff --cached --quiet || { echo "Tracked local changes; aborting"; exit 1; }; git pull --ff-only origin main; exec bash "$0" apply-update;;
 apply-update) require_env; ensure_admin; compose config --quiet; compose up -d --build --remove-orphans; health; bash scripts/mailcow-proxy.sh;;
 reset) require_env; confirm RESET || exit 1; compose down -v --remove-orphans; install;;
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
