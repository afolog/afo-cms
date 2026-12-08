#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
import sys, os, json, time, urllib.request
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
CACHE = os.path.join(ST, "cache", "piyasa.json")
UA = {"User-Agent": "Mozilla/5.0 AfoNode"}


def oku(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=6).read()


def tcmb():
    root = ET.fromstring(oku("https://www.tcmb.gov.tr/kurlar/today.xml"))
    out = {"tarih": root.get("Tarih", "")}
    for c in root.findall("Currency"):
        k = c.get("CurrencyCode")
        if k in ("USD", "EUR", "GBP"):
            out[k] = float(c.findtext("ForexSelling"))
    return out


def altin():
    d = json.loads(oku("https://finans.truncgil.com/today.json"))
    out = {}
    for anahtar, ad in (("gram-altin", "gram"), ("ceyrek-altin", "ceyrek")):
        v = d.get(anahtar) or {}
        s = v.get("Satış") or v.get("Selling") or v.get("satis")
        if s:
            out[ad] = str(s)
    return out


def tl(v, ondalik=2):
    try:
        s = f"{float(v):,.{ondalik}f}"
        return s.replace(",", "X").replace(".", ",").replace("X", ".") + " TL"
    except Exception:
        return f"{v} TL" if v else "—"


try:
    veri = json.load(open(CACHE))
except Exception:
    veri = {}
eski = False
if time.time() - veri.get("zaman", 0) > 1800 and afo.acik("piyasa"):
    for f in (tcmb, altin):
        try:
            veri.update(f())
        except Exception:
            eski = True
    veri["zaman"] = time.time()
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(veri, open(CACHE, "w"))
    except Exception:
        pass

P = print
P("#!c=0")
afo.uyari("piyasa")
afo.ana("Piyasa", "piyasa")
afo.baslik("Döviz · TCMB satış", "💱")
for k, ik in (("USD", "💵"), ("EUR", "💶"), ("GBP", "💷")):
    afo.satir(k, tl(veri.get(k), 4) if veri.get(k) else "—", ik, w=5)
P("")
afo.baslik("Altın", "🥇")
afo.satir("Gram", tl(veri.get("gram")), "🟨", w=8)
afo.satir("Çeyrek", tl(veri.get("ceyrek")), "🪙", w=8)
P("")
P(f"`F{afo.SOLUK}🏦 TCMB {veri.get('tarih', '?')}`f")
P(f"`F{afo.SOLUK}Altın: Truncgil (resmi değil)`f")
if eski:
    P(f"`F{afo.KEHRIBAR}Bazı veriler alınamadı`f")
afo.yenile("piyasa")
afo.menu("piyasa")
