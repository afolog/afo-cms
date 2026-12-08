#!/bin/bash
# Afo Grup botunu kurar / günceller:  sudo ./grup/kur-grup.sh
set -e
cd "$(dirname "$(readlink -f "$0")")"
[ "$(id -u)" = 0 ] || { echo "sudo ile çalıştır"; exit 1; }
U=${SUDO_USER:-afo}
install -m 755 afo_grup.py /usr/local/bin/afo-grup
cat > /etc/systemd/system/afo-grup.service <<SVC
[Unit]
Description=Afo Grup (LXMF grup sohbeti)
After=rnsd.service nomadnet.service
Wants=rnsd.service

[Service]
User=$U
ExecStart=/usr/bin/python3 /usr/local/bin/afo-grup
Restart=always
RestartSec=20

[Install]
WantedBy=multi-user.target
SVC
systemctl daemon-reload
systemctl enable afo-grup >/dev/null 2>&1
systemctl restart afo-grup
sleep 6
journalctl -u afo-grup -n 5 --no-pager -o cat
echo
echo "Afo Grup adresi: $(cat "$(getent passwd "$U" | cut -d: -f6)/.afo-grup/adres.txt" 2>/dev/null)"
