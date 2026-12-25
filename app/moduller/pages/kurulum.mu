#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
# Linux kurulum rehberi (içerik: lib/kurulum_rehber.py)
import os, sys, json, textwrap
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
from kurulum_rehber import REHBER
P = print
NB = " "

try:
    d = json.load(open(os.path.join(ST, "cms", "paketler.json"), encoding="utf-8")).get("k", {})
except Exception:
    d = {}


def boyut(n):
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, n // 1024)} KB"


def sure(n):
    s = n / 300
    return f"~{int(s)} sn" if s < 90 else f"~{round(s / 60)} dk" if s < 5400 else f"~{s / 3600:.0f} sa"


P("#!c=0")
try:
    import paket_izin
    izinli = bool(os.environ.get("AFO_WEB")) or bool(paket_izin.oku().get(os.environ.get("remote_identity", "")))
except Exception:
    izinli = False
afo.ana("Linux kurulum", "kurulum")
afo.soluk("Uzun komutlar sağa kayabilir; kopyalarken tamamını seç.")
for tur, x in REHBER:
    if tur == "h":
        P("")
        P(f"`F{afo.KEHRIBAR}`!🐧 {afo.buyuk(x)}`!`f")
    elif tur == "p":
        afo.metin(x)
    elif tur == "k":
        P(f"`F{afo.SOLUK}${NB}`f`F{afo.YESIL}{x}`f")
    elif tur == "blok":
        for s in x:
            n = len(s) - len(s.lstrip(" "))
            P(f"`F{afo.YAZI}{NB * n}{s.lstrip(' ')}`f")
    elif tur == "dosya":
        st = d.get(x, {})
        fs = [f for f in st.get("dosyalar", []) if x != "meshchat" or f["ad"].lower().endswith(".appimage")]
        if not fs:
            P(f"`F{afo.SOLUK}(dosya henüz inmedi)`f")
        for f in fs:
            if izinli:
                P(f"`F{afo.YESIL}`[⬇ {f['ad'][:afo.W - 2]}`:/file/paketler/{x}/{f['ad']}]`f")
            else:
                P(f"`F{afo.SOLUK}📄 {f['ad'][:afo.W - 2].replace('.', chr(0x2024))}`f")
            P(f"`F{afo.SOLUK}{NB * 3}{boyut(f['boyut'])}`f")
        if fs and not izinli:
            afo.soluk("İndirmek için Paketler sayfasını Wi-Fi'den kimliğinle aç.")
P("")
P(f"📦 `F{afo.YESIL}`[Tüm paketler`:/page/paket.mu]`f")
afo.menu("kurulum")
