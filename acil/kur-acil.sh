#!/bin/bash
# Acil durum modunu kurar:  sudo ./acil/kur-acil.sh
# - /usr/local/bin/acil-mod
# - /etc/acil-mod.conf (modem, sunucu, T3 adresleri)
# - acil-hotspot: ev Wi-Fi'ının AYNI ad ve şifresiyle sunucunun kendi ağı (modem yokken telefonlar ve T3 kendiliğinden bağlanır)
# - acil-bekci servisi: elektrik gidince otomatik acil mod
set -e
cd "$(dirname "$(readlink -f "$0")")"
[ "$(id -u)" = 0 ] || { echo "sudo ile çalıştır"; exit 1; }
install -m 755 acil-mod /usr/local/bin/acil-mod

ROUTER=$(ip route | awk '/^default/{print $3; exit}'); ROUTER=${ROUTER:-192.168.1.1}
IFACE=$(ip route | awk '/^default/{print $5; exit}'); IFACE=${IFACE:-wlp6s0}
SUNUCU_IP=$(ip -4 -o addr show "$IFACE" | awk '{print $4}' | cut -d/ -f1 | head -1); SUNUCU_IP=${SUNUCU_IP:-192.168.1.40}
T3_IP=192.168.1.50
ping -c1 -W2 "$T3_IP" >/dev/null 2>&1 || true
T3_MAC=$(ip neigh show "$T3_IP" | awk '{for(i=1;i<=NF;i++) if($i=="lladdr") print $(i+1)}')
# T3 şu an görünmüyorsa eski adresi kalsın
[ -z "$T3_MAC" ] && [ -f /etc/acil-mod.conf ] && T3_MAC=$(. /etc/acil-mod.conf; echo "${T3_MAC:-}")
# elle değiştirilen konteyner listesi korunur
[ -f /etc/acil-mod.conf ] && KORU=$(. /etc/acil-mod.conf; echo "$KORU")
cat > /etc/acil-mod.conf <<CONF
# acil-mod ayarları
ROUTER=$ROUTER
SUNUCU_IP=$SUNUCU_IP
IFACE=$IFACE
T3_IP=$T3_IP
T3_MAC=$T3_MAC
# acil modda çalışmaya devam edecek konteynerler (gerisi durur)
KORU="${KORU:-rns-cms caddy}"
CONF
echo "== /etc/acil-mod.conf"; cat /etc/acil-mod.conf

echo "== Hotspot"
# Sunucu ağı netplan + systemd-networkd ile yönetiliyor (NetworkManager yok):
# hostapd ağı yayınlar, dnsmasq adres dağıtır ve *.afo'yu sunucuya çözer. Netplan ayarına dokunulmaz.
if ! command -v hostapd >/dev/null || ! command -v dnsmasq >/dev/null || ! command -v iw >/dev/null; then
  DEBIAN_FRONTEND=noninteractive apt-get install -y hostapd dnsmasq-base iw >/dev/null
fi
systemctl disable --now hostapd >/dev/null 2>&1 || true     # paketin kendi servisi kullanılmaz
if ! iw list | grep -A12 "Supported interface modes" | grep -qE '\* AP$'; then
  echo "Wi-Fi kartı ağ yayınlamayı desteklemiyor → hotspot kurulmadı"
elif ! python3 hotspot-ayar.py "$IFACE" "$SUNUCU_IP" "$T3_IP" "$T3_MAC"; then
  echo "→ hotspot kurulmadı"
else
  hostapd_yol=$(command -v hostapd); dns_yol=$(command -v dnsmasq); sc=$(command -v systemctl); ipy=$(command -v ip)
  cat > /etc/systemd/system/acil-hotspot.service <<SVC
[Unit]
Description=Acil hotspot (ev Wi-Fi adıyla sunucunun kendi ağı)
StartLimitIntervalSec=0

[Service]
Type=forking
PIDFile=/run/acil-hostapd.pid
ExecStartPre=-$sc stop netplan-wpa-$IFACE.service
ExecStart=$hostapd_yol -B -P /run/acil-hostapd.pid /etc/acil-hotspot/hostapd.conf
ExecStartPost=$ipy addr replace $SUNUCU_IP/24 dev $IFACE
ExecStartPost=-$sc --no-block restart acil-hotspot-dns.service
# nasıl biterse bitsin (durdurma, hata, çökme) ev Wi-Fi'ı geri açılır
ExecStopPost=-$sc --no-block stop acil-hotspot-dns.service
ExecStopPost=-$sc --no-block start netplan-wpa-$IFACE.service
SVC
  cat > /etc/systemd/system/acil-hotspot-dns.service <<SVC
[Unit]
Description=Acil hotspot DHCP ve DNS

[Service]
ExecStart=$dns_yol --keep-in-foreground --conf-file=/etc/acil-hotspot/dnsmasq.conf
Restart=on-failure
RestartSec=2
SVC
  if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
    ufw allow in on "$IFACE" to any port 67 proto udp >/dev/null
    ufw allow in on "$IFACE" to any port 53 >/dev/null
  fi
  [ -z "$T3_MAC" ] && echo "UYARI: T3'ün MAC adresi bulunamadı (T3 açıkken tekrar çalıştır)"
fi

echo "== Bekçi servisi"
cat > /etc/systemd/system/acil-bekci.service <<'SVC'
[Unit]
Description=Acil durum bekçisi (elektrik gidince acil mod)
After=network.target docker.service

[Service]
ExecStart=/usr/local/bin/acil-mod bekci
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
SVC
systemctl daemon-reload
systemctl enable --now acil-bekci >/dev/null 2>&1
systemctl restart acil-bekci
echo
acil-mod durum
