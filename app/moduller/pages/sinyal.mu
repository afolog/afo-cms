#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
import os, sys, json, subprocess
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
P = print
P("#!c=0")
afo.ana("Sinyal ölçer")
P(f"`F{afo.SOLUK}Node'un senden aldığı son paket`f")
P("")
r = s = q = n = None
try:
    o = subprocess.run([sys.executable, "-m", "RNS.Utilities.rnstatus", "-j"],
                       capture_output=True, text=True, timeout=20).stdout
    for i in json.loads(o)["interfaces"]:
        if i.get("rssi") is not None or "RNode" in i.get("name", ""):
            r, s, q, n = i.get("rssi"), i.get("snr"), i.get("signal_quality"), i.get("noise_floor")
            break
except Exception:
    pass
if s is None:
    P(f"`F{afo.KEHRIBAR}Ölçüm yok. Bir sayfa açıp yenile.`f")
else:
    if s >= 5:
        renk, durum, cubuk = "0f0", "Çok rahat", 4
    elif s >= -7:
        renk, durum, cubuk = "ff0", "İyi", 3
    elif s >= -12.5:
        renk, durum, cubuk = "f80", "Sınırda", 2
    else:
        renk, durum, cubuk = "f00", "Kopmak üzere", 1
    bar = "▂▄▆█"
    P(f"`c`F{renk}`!{bar[:cubuk]}`!`f`F444{bar[cubuk:]}`f")
    P(f"`c`F{renk}`!SNR {s:+.1f} dB · {durum}`!`f")
    P("`a")
    afo.satir("RSSI", f"{r} dBm", "📡")
    afo.satir("Kalite", f"%{q}", "✨")
    afo.satir("Gürültü", f"{n} dBm", "🔊")
    P("")
    afo.soluk("SNR: +5 üstü rahat, -7'ye kadar iyi, -12.5 civarı sınır (SF9).")
afo.yenile("sinyal")
afo.menu("sinyal")
