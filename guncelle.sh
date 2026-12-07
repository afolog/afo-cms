#!/bin/bash
# Afo CMS güncelleme: sudo ./guncelle.sh
set -e
cd "$(dirname "$(readlink -f "$0")")"
git pull --ff-only
docker compose up -d --build
docker compose ps
