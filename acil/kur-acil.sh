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
if ! command -v nmcli >/dev/null; then
  echo "NetworkManager yok → hotspot kurulmadı (acil mod yine çalışır)"
else
  C=$(nmcli -t -f NAME,DEVICE con show --active | grep ":$IFACE$" | cut -d: -f1 | grep -vx acil-hotspot | head -1)
  if [ -z "$C" ]; then
    echo "Aktif Wi-Fi bağlantısı bulunamadı → hotspot kurulmadı (ev Wi-Fi'ına bağlıyken tekrar çalıştır)"
  else
    SSID=$(nmcli -g 802-11-wireless.ssid con show "$C")
    PSK=$(nmcli -s -g 802-11-wireless-security.psk con show "$C")
    nmcli con delete acil-hotspot >/dev/null 2>&1 || true
    nmcli con add type wifi ifname "$IFACE" con-name acil-hotspot autoconnect no ssid "$SSID" \
      802-11-wireless.mode ap 802-11-wireless.band bg \
      ipv4.method shared ipv4.addresses "$SUNUCU_IP/24" ipv6.method disabled \
      wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PSK" >/dev/null
    mkdir -p /etc/NetworkManager/dnsmasq-shared.d
    {
      echo "# acil-mod: T3 hep aynı adresi alsın, *.afo sunucuya gitsin"
      [ -n "$T3_MAC" ] && echo "dhcp-host=$T3_MAC,$T3_IP"
      echo "address=/afo/$SUNUCU_IP"
    } > /etc/NetworkManager/dnsmasq-shared.d/acil-mod.conf
    echo "Hotspot hazır: ad \"$SSID\" (ev Wi-Fi'ı ile aynı), 2.4 GHz, sunucu $SUNUCU_IP"
    [ -z "$T3_MAC" ] && echo "UYARI: T3'ün MAC adresi bulunamadı (T3 açıkken tekrar çalıştır)"
  fi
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
