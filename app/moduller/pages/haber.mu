#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
import sys, os, re, json, time, html, hashlib, textwrap, urllib.request, email.utils, datetime
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
KAYNAK = [
    ("BBC Türkçe", "https://feeds.bbci.co.uk/turkce/rss.xml"),
    ("DW Türkçe", "https://rss.dw.com/rdf/rss-tur-all"),
    ("AA", "https://www.aa.com.tr/tr/rss/default?cat=guncel"),
    ("NTV", "https://www.ntv.com.tr/gundem.rss"),
]
HER, TOPLAM = 3, 10
CACHE = os.path.join(ST, "cache", "haber.json")
UA = {"User-Agent": "Mozilla/5.0 AfoNode"}


def temiz(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return " ".join(s.replace("`", "'").split())


def zaman(s):
    try:
        return email.utils.parsedate_to_datetime(s).timestamp()
    except Exception:
        try:
            return datetime.datetime.fromisoformat(s.strip().replace("Z", "+00:00")).timestamp()
        except Exception:
            return 0


def cek(ad, url):
    raw = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=8).read()
    out = []
    for el in ET.fromstring(raw).iter():
        if el.tag.split("}")[-1] not in ("item", "entry"):
            continue
        b, z, u, d = "", 0, "", ""
        for ch in el:
            t = ch.tag.split("}")[-1]
            if t == "title":
                b = temiz(ch.text)
            elif t == "link" and not u:
                u = (ch.text or ch.attrib.get("href", "")).strip()
            elif t in ("description", "summary") and not d:
                d = temiz(ch.text)[:700]
            elif t in ("pubDate", "date", "published", "updated") and not z:
                z = zaman(ch.text or "")
        if "`" in u or " " in u:
            u = ""
        if b:
            out.append({"id": hashlib.md5((u or b).encode()).hexdigest()[:8],
                        "b": b, "k": ad, "z": z, "u": u, "d": d if d != b else ""})
        if len(out) >= HER:
            break
    return out


veri = None
try:
    if time.time() - os.path.getmtime(CACHE) < 600 or not afo.acik("haber"):
        veri = json.load(open(CACHE))
except Exception:
    pass
if not isinstance(veri, dict):
    lst, hata = [], []
    for ad, url in KAYNAK:
        try:
            lst += cek(ad, url)
        except Exception:
            hata.append(ad)
    lst.sort(key=lambda x: x["z"], reverse=True)
    veri = {"l": lst[:TOPLAM], "h": hata, "s": time.strftime("%H:%M")}
    if not lst:
        try:
            veri = json.load(open(CACHE))
            veri["eski"] = True
        except Exception:
            pass
    elif lst:
        try:
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            json.dump(veri, open(CACHE, "w"), ensure_ascii=False)
        except Exception:
            pass

P = print
P("#!c=0")
afo.uyari("haber")
afo.ana("Haberler", "haber")
if veri.get("eski"):
    P(f"`F{afo.KEHRIBAR}📴 Şu an çekilemedi, son kayıt gösteriliyor`f")
P(f"`F{afo.SOLUK}🕒 Son başlıklar · {veri['s']}`f")
P("")
if not veri["l"]:
    P(f"`F{afo.KEHRIBAR}Haberler alınamadı`f")
for h in veri["l"]:
    saat = time.strftime("%H:%M", time.localtime(h["z"])) if h["z"] else ""
    sat = textwrap.wrap(h["b"], afo.W - 3)
    P(f"📰 `!{sat[0]}`!")
    for x in sat[1:]:
        P(f"   `!{x}`!")
    P(f"   `F{afo.SOLUK}{h['k']} · {saat}`f  `F{afo.YESIL}`[Oku »`:/page/oku.mu`h={h['id']}]`f")
    P("")
if veri.get("h") and not veri.get("eski"):
    afo.metin("Alınamayan: " + ", ".join(veri["h"]), c=afo.KEHRIBAR)
afo.yenile("haber")
afo.menu("haber")
