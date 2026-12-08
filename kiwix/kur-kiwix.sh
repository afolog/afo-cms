#!/bin/bash
# Çevrimdışı Vikipedi (Kiwix) kurar:  sudo ./kiwix/kur-kiwix.sh
# Tarayıcıdan: https://wiki.afo   (ev Wi-Fi'ı / acil hotspot)
set -e
cd "$(dirname "$(readlink -f "$0")")"
[ "$(id -u)" = 0 ] || { echo "sudo ile çalıştır"; exit 1; }
mkdir -p /opt/kiwix/zim
[ -f /opt/kiwix/liste.txt ] || cp liste.txt /opt/kiwix/liste.txt
cat > /opt/kiwix/docker-compose.yml <<'YML'
services:
  kiwix:
    image: ghcr.io/kiwix/kiwix-serve:latest
    container_name: kiwix
    command: '*.zim'
    volumes:
      - ./zim:/data
    ports:
      - "8112:8080"
    restart: unless-stopped
YML
install -m 755 kiwix-guncelle /usr/local/bin/kiwix-guncelle
echo "17 11 * * 0 root /usr/local/bin/kiwix-guncelle >> /var/log/kiwix-guncelle.log 2>&1" > /etc/cron.d/kiwix-guncelle
CF=/opt/caddy/Caddyfile
if ! grep -q '^wiki.afo' "$CF"; then
  printf '\n# Kiwix - çevrimdışı Vikipedi\nwiki.afo {\n    tls internal\n    reverse_proxy 192.168.1.40:8112\n}\n' >> "$CF"
  ( cd /opt/caddy && docker compose restart caddy )
fi
# acil modda da çalışsın
if [ -f /etc/acil-mod.conf ] && ! grep -q 'KORU=.*kiwix' /etc/acil-mod.conf; then
  sed -i -E 's/^KORU="([^"]*)"/KORU="\1 kiwix"/' /etc/acil-mod.conf
fi
setsid -f bash -c 'kiwix-guncelle >> /var/log/kiwix-guncelle.log 2>&1'
echo "İndirme arka planda başladı (birkaç GB, saatler sürebilir; SSH kapansa da devam eder)."
echo "İzlemek için:  tail -f /var/log/kiwix-guncelle.log"
echo "Bitince:       https://wiki.afo"
