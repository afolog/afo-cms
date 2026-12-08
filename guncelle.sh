#!/bin/bash
# Afo CMS güncelleme: sudo ./guncelle.sh
set -e
cd "$(dirname "$(readlink -f "$0")")"
git pull --ff-only
docker compose up -d --build

# NomadNet: yeni sayfa ve dosyaları (paketler) 1 dk'da tanısın
U=${SUDO_USER:-afo}; C=$(getent passwd "$U" | cut -d: -f6)/.nomadnetwork/config; NN=${NN:-0}
for K in page_refresh_interval file_refresh_interval; do
  if grep -qE "^\s*$K\s*=\s*1\s*$" "$C"; then :
  elif grep -qE "^\s*$K" "$C"; then sed -i -E "s/^\s*$K\s*=.*/$K = 1/" "$C"; NN=1
  else sed -i "/^\[node\]/a $K = 1" "$C"; NN=1; fi
done
grep -nE "(page|file)_refresh_interval" "$C"
[ "$NN" = 1 ] && systemctl restart nomadnet && echo "nomadnet yeniden başlatıldı"
docker compose ps
