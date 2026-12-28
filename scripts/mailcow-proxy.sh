#!/usr/bin/env bash
set -Eeuo pipefail
domain=dining.jayalakshmi.in
port=3006
root="${MAILCOW_DIR:-}"
if [[ -z "$root" ]]; then
 mapfile -t ids < <(docker ps --filter label=com.docker.compose.service=nginx-mailcow --format '{{.ID}}')
 if (( ${#ids[@]} == 1 )); then
  root="$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' "${ids[0]}")"
 elif (( ${#ids[@]} > 1 )); then
  echo "Multiple Mailcow installations detected; specify MAILCOW_DIR"; exit 1
 fi
 if [[ ! -f "$root/mailcow.conf" ]]; then
  mapfile -t configs < <(find /mnt/storage/appdata /opt /srv -maxdepth 5 -type f -name mailcow.conf 2>/dev/null || true)
  if (( ${#configs[@]} == 1 )); then root="$(dirname "${configs[0]}")"; else echo "Cannot uniquely locate Mailcow; specify MAILCOW_DIR"; exit 1; fi
 fi
fi
[[ -f "$root/mailcow.conf" ]] || { echo "Mailcow configuration not found: $root"; exit 1; }
echo "Mailcow installation: $root"
cd "$root"
command -v python3 >/dev/null
getent ahostsv4 "$domain" >/dev/null || { echo "DNS A record missing for $domain"; exit 1; }
curl -fsS --max-time 5 "http://127.0.0.1:$port/health" >/dev/null
gateway="$(docker compose exec -T nginx-mailcow sh -c "ip route | awk '/^default / {print \$3; exit}'" | tr -d '\r')"
[[ "$gateway" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Cannot discover Mailcow gateway"; exit 1; }
docker compose exec -T nginx-mailcow curl -fsS --max-time 5 "http://$gateway:$port/health" >/dev/null
conf=data/conf/nginx/dining.conf
[[ -d data/conf/nginx ]] || exit 1
# Refuse to overwrite a separately managed virtual host.
if [[ -f "$conf" ]] && ! grep -q '^# Managed by JSPL Dining$' "$conf"; then echo "Existing unmanaged $conf"; exit 1; fi
tmp="$(mktemp -d)"
cp mailcow.conf "$tmp/mailcow.conf"
if [[ -f "$conf" ]]; then cp "$conf" "$tmp/dining.conf"; fi
rollback(){ cp "$tmp/mailcow.conf" mailcow.conf; if [[ -f "$tmp/dining.conf" ]]; then cp "$tmp/dining.conf" "$conf"; else rm -f "$conf"; fi; rm -rf "$tmp"; }
trap rollback ERR
python3 - "$domain" <<'PY'
import pathlib,sys
p=pathlib.Path('mailcow.conf')
lines=p.read_text().splitlines()
domain=sys.argv[1]
indices=[i for i,l in enumerate(lines) if l.startswith('ADDITIONAL_SAN=')]
if len(indices)>1: raise SystemExit('Duplicate ADDITIONAL_SAN')
if indices:
 i=indices[0]; values=lines[i].split('=',1)[1].strip().strip('"').strip("'").split(',')
 values=[v.strip() for v in values if v.strip()]
 if domain not in values: values.append(domain)
 lines[i]='ADDITIONAL_SAN='+','.join(values)
else: lines.append('ADDITIONAL_SAN='+domain)
p.write_text('\n'.join(lines)+'\n')
PY
cat > "$conf" <<EOF
# Managed by JSPL Dining
server {
    listen 80;
    server_name $domain;
    location ^~ /.well-known/acme-challenge/ { root /web; }
    location / { return 301 https://\$host\$request_uri; }
}
server {
    listen 443 ssl;
    server_name $domain;
    ssl_certificate /etc/ssl/mail/cert.pem;
    ssl_certificate_key /etc/ssl/mail/key.pem;
    location / {
        proxy_pass http://$gateway:$port;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_buffering off;
        proxy_read_timeout 120s;
    }
}
EOF
docker compose exec -T nginx-mailcow nginx -t
docker compose exec -T nginx-mailcow nginx -s reload
trap - ERR
rm -rf "$tmp"
# Recreate only ACME to load the updated environment.
docker compose up -d --no-deps acme-mailcow
echo "Proxy configured. Waiting for valid HTTPS certificate..."
for ((i=0;i<30;i++)); do
 if curl -fsS --max-time 5 "https://$domain/health" >/dev/null; then echo "HTTPS health verified"; exit 0; fi
 sleep 10
done
echo "Proxy configured but HTTPS verification pending. Check DNS, AAAA and Mailcow ACME logs."
exit 1
