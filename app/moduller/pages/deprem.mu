#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
import sys, os, json, time, math, textwrap, urllib.request, datetime as dt
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
MERKEZ, MLAT, MLON = "Uşak", 38.68, 29.41
CACHE = os.path.join(ST, "cache", "deprem.json")
UA = {"User-Agent": "Mozilla/5.0 AfoNode"}


def oku(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=8).read()


def afad():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    f = "%Y-%m-%dT%H:%M:%S"
    u = ("https://deprem.afad.gov.tr/apiv2/event/filter?start="
         + (now - dt.timedelta(days=2)).strftime(f) + "&end=" + now.strftime(f)
         + "&orderby=timedesc&limit=15&minmag=2")
    out = []
    for e in json.loads(oku(u)):
        t = dt.datetime.fromisoformat(e["date"][:19]) + dt.timedelta(hours=3)
        out.append({"t": t.strftime("%d.%m %H:%M"), "m": float(e["magnitude"]),
                    "lat": float(e["latitude"]), "lon": float(e["longitude"]),
                    "y": e.get("location") or e.get("province") or "?"})
    return out, "AFAD"


def kandilli():
    txt = oku("http://www.koeri.boun.edu.tr/scripts/lst0.asp").decode("windows-1254", "replace")
    out = []
    for l in txt.splitlines():
        p = l.split()
        if len(p) < 9 or p[0].count(".") != 2 or not p[0][:4].isdigit():
            continue
        try:
            m = float(p[6]) if p[6] != "-.-" else float(p[5])
        except ValueError:
            continue
        if m < 2:
            continue
        yer = []
        for w in p[8:]:
            if w.startswith("İlksel") or w.startswith("REVIZE"):
                break
            yer.append(w)
        out.append({"t": f"{p[0][8:10]}.{p[0][5:7]} {p[1][:5]}", "m": m,
                    "lat": float(p[2]), "lon": float(p[3]), "y": " ".join(yer).title()})
        if len(out) >= 15:
            break
    return out, "Kandilli"


def km(a, b):
    r = math.radians
    x = math.sin(r(a - MLAT) / 2) ** 2 + math.cos(r(MLAT)) * math.cos(r(a)) * math.sin(r(b - MLON) / 2) ** 2
    return int(6371 * 2 * math.asin(math.sqrt(x)))


def sade(y):
    if "]" in y:
        return y.split("]", 1)[1].strip() + " açıkları"
    return y


veri, eski, son = None, False, 0
try:
    son = os.path.getmtime(CACHE)       # yalnız başarılı çekimde yazılır
    if time.time() - son < 300 or not afo.acik("deprem"):
        veri = json.load(open(CACHE))
except Exception:
    pass
if not veri:
    for f in (afad, kandilli):
        try:
            lst, kaynak = f()
            veri = {"l": lst, "k": kaynak, "z": time.strftime("%H:%M")}
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            json.dump(veri, open(CACHE, "w"))
            son = time.time()
            break
        except Exception:
            continue
if not veri:
    try:
        veri = json.load(open(CACHE))
        eski = True
    except Exception:
        veri = None

P = print
P("#!c=0")
if veri:
    afo.uyari("deprem", z=son, eski=eski)
afo.ana("Son Depremler", "deprem")
P(f"`F{afo.SOLUK}Son 2 gün · büyüklük 2+`f")
P(f"`F{afo.SOLUK}📍 Uzaklık {MERKEZ}'a göre`f")
P("")
if not veri:
    P(f"`F{afo.KEHRIBAR}Veri alınamadı`f")
elif not veri["l"]:
    P("Bu sürede 2 ve üstü deprem kaydı yok.")
    P("")
    P(f"`F{afo.SOLUK}🛰️ Kaynak {veri['k']} · {afo.ne_zaman(son) or veri['z']}`f")
else:
    for e in veri["l"]:
        m = e["m"]
        ik, c = ("🔴", "f44") if m >= 4 else (("🟠", "fa0") if m >= 3 else ("🟡", afo.YAZI))
        uz = km(e["lat"], e["lon"])
        yakin = uz <= 150
        satir = textwrap.wrap(sade(e["y"]), afo.W - 9) or ["?"]
        P(f"{ik} `F{c}`!{m:.1f}`!`f `!{satir[0]}`!")
        for s in satir[1:]:
            P(f"      `!{s}`!")
        P(f"      `F{afo.SOLUK}{e['t']}`f · " + (f"`F{afo.KEHRIBAR}⚠️ {uz} km`f" if yakin else f"`F888{uz} km`f"))
        P("")
    P(f"`F{afo.SOLUK}🛰️ Kaynak {veri['k']} · {afo.ne_zaman(son) or veri['z']}`f")
    P(f"`F{afo.SOLUK}🟡 2+  🟠 3+  🔴 4+`f")
afo.yenile("deprem")
afo.menu("deprem")
