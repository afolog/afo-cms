#!/bin/bash
# Afo CMS kurulum: sudo ./kur.sh
set -e
cd "$(dirname "$(readlink -f "$0")")"
[ "$(id -u)" = 0 ] || { echo "sudo ile çalıştır: sudo ./kur.sh"; exit 1; }
U=${SUDO_USER:-afo}
H=$(getent passwd "$U" | cut -d: -f6)
S=$H/.nomadnetwork/storage
C=$H/.nomadnetwork/config
[ -d "$S/pages" ] || { echo "NomadNet sayfa klasörü yok: $S/pages"; exit 1; }

if ! docker ps --format '{{.Names}}' | grep -qx rns-cms && ss -ltn | grep -q ':8111 '; then
  echo "8111 portu dolu, docker-compose.yml'de başka port seç"; exit 1
fi

echo "== Yedek"
T=$(date +%Y%m%d-%H%M%S)
sudo -u "$U" tar czf "$H/nomad-sayfa-yedek-$T.tgz" -C "$S" pages $(cd "$S" && ls defter.json sayac.txt 2>/dev/null) && echo "$H/nomad-sayfa-yedek-$T.tgz"

echo "== Eski menü okunuyor"
sudo -u "$U" mkdir -p "$S/cms"
if [ ! -f "$S/cms/site.json" ] && ! grep -q afocms-stub "$S/pages/index.mu" 2>/dev/null; then
  ( cd "$S/pages" && sudo -u "$U" env -i PATH="$PATH" HOME="$H" timeout 20 ./index.mu > "$S/cms/eski-index.txt" 2>/dev/null ) \
    || sudo -u "$U" cp "$S/pages/index.mu" "$S/cms/eski-index.txt"
  grep -o ':/page/[^]`]*' "$S/cms/eski-index.txt" | sort -u | tr '\n' ' '; echo
fi

echo "== .env"
if [ ! -f .env ]; then
  P=$(openssl rand -base64 18 | tr -dc 'A-Za-z0-9' | head -c 14)
  printf 'CMS_SIFRE=%s\nCMS_GIZLI=%s\nPUID=%s\nPGID=%s\nNOMAD_STORAGE=%s\n' \
    "$P" "$(openssl rand -hex 32)" "$(id -u "$U")" "$(id -g "$U")" "$S" > .env
  chmod 600 .env; chown "$U":"$(id -gn "$U")" .env
fi

echo "== NomadNet ayarı"
# NomadNet: yeni sayfa ve dosyaları (paketler) 1 dk'da tanısın
U=${SUDO_USER:-afo}; C=$(getent passwd "$U" | cut -d: -f6)/.nomadnetwork/config; NN=${NN:-0}
for K in page_refresh_interval file_refresh_interval; do
  if grep -qE "^\s*$K\s*=\s*1\s*$" "$C"; then :
  elif grep -qE "^\s*$K" "$C"; then sed -i -E "s/^\s*$K\s*=.*/$K = 1/" "$C"; NN=1
  else sed -i "/^\[node\]/a $K = 1" "$C"; NN=1; fi
done
grep -nE "(page|file)_refresh_interval" "$C"

echo "== Caddy"
CF=/opt/caddy/Caddyfile
if ! grep -q '^rns.afo' "$CF"; then
  printf '\n# Afo CMS - NomadNet sayfa paneli\nrns.afo {\n    tls internal\n    reverse_proxy 192.168.1.40:8111\n}\n' >> "$CF"
  ( cd /opt/caddy && docker compose restart caddy )
fi

echo "== Kurulum (ilk seferde birkaç dk)"
docker compose up -d --build
sleep 4
docker compose ps
[ "$NN" = 1 ] && systemctl restart nomadnet && echo "nomadnet yeniden başlatıldı"

echo
echo "Site  : https://rns.afo"
echo "Panel : https://rns.afo/admin"
echo "Şifre : $(grep ^CMS_SIFRE= .env | cut -d= -f2)"
