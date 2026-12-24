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
# z_doviz / z_altin: son BAŞARILI çekim. Olmazsa 5 dk sonra yeniden denenir, eskidiği sayfada yazar.
simdi = time.time()
for k in ("z_doviz", "z_altin"):
    veri.setdefault(k, veri.get("zaman", 0))
bayat = [(k, f) for k, f in (("z_doviz", tcmb), ("z_altin", altin)) if simdi - veri[k] > 1800]
if bayat and simdi - veri.get("deneme", 0) > 300 and afo.acik("piyasa"):
    for k, f in bayat:
        try:
            yeni = f()
            if not any(x in yeni for x in ("USD", "gram")):
                raise ValueError("boş")
            veri.update(yeni)
            veri[k] = simdi
        except Exception:
            pass
    veri["deneme"] = simdi
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(veri, open(CACHE, "w"))
    except Exception:
        pass

P = print
P("#!c=0")
net = afo.acik("piyasa")
if not net:
    afo.uyari("piyasa", z=min(veri["z_doviz"], veri["z_altin"]))


def eskiyse(k):
    if net and simdi - veri[k] > 1800:
        P(f"`F{afo.KEHRIBAR}📴 Şu an alınamadı · son veri {afo.ne_zaman(veri[k]) or 'yok'}`f")


afo.ana("Piyasa", "piyasa")
afo.baslik("Döviz · TCMB satış", "💱")
for k, ik in (("USD", "💵"), ("EUR", "💶"), ("GBP", "💷")):
    afo.satir(k, tl(veri.get(k), 4) if veri.get(k) else "—", ik, w=5)
eskiyse("z_doviz")
P("")
afo.baslik("Altın", "🥇")
afo.satir("Gram", tl(veri.get("gram")), "🟨", w=8)
afo.satir("Çeyrek", tl(veri.get("ceyrek")), "🪙", w=8)
eskiyse("z_altin")
P("")
P(f"`F{afo.SOLUK}🏦 TCMB {veri.get('tarih', '?')}`f")
P(f"`F{afo.SOLUK}Altın: Truncgil (resmi değil)`f")
afo.yenile("piyasa")
afo.menu("piyasa")
