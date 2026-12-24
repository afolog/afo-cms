#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
import os, re, sys, json, time, textwrap
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
hid = os.environ.get("var_h", "")
try:
    veri = json.load(open(os.path.join(ST, "cache", "haber.json")))
except Exception:
    veri = {"l": []}
yuva = os.environ.get("AFO_HABER", "")
hepsi = veri.get("l", []) + veri.get("g", [])
if yuva:
    h = next((x for x in hepsi if str(x.get("n")) == yuva), None)
else:
    h = next((x for x in hepsi if x.get("id") == hid), None)


def ozet(d):
    out = ""
    for c in re.split(r"(?<=[.!?])\s+", d)[:4]:
        if len(out) + len(c) > 420:
            break
        out += c + " "
    return out.strip() or d[:420]


P = print
P("#!c=0")
if not h:
    afo.ana("Haber")
    P(f"`F{afo.KEHRIBAR}Haber bulunamadı, liste yenilenmiş olabilir.`f")
else:
    saat = time.strftime("%d.%m %H:%M", time.localtime(h["z"])) if h["z"] else ""
    afo.kutu("📰 " + afo.buyuk(h["k"]), saat)
    P("")
    for s_ in textwrap.wrap(h["b"], afo.W):
        P(f"`F{afo.KEHRIBAR}`!{s_}`!`f")
    P("")
    if h.get("d"):
        afo.metin(ozet(h["d"]))
    else:
        P(f"`F{afo.SOLUK}Bu haberin özeti yok.`f")
afo.menu("oku")
