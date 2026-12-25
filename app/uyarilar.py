"""Uyarılar sayfasının verisi: arka planda toplar, storage/cache/uyari.json yazar (sayfa yalnız bunu okur).
MGM hava uyarısı · NASA FIRMS uydu ısı noktaları · Valilik/Kaymakamlık · Sağlık Bakanlığı/HSGM · DSÖ salgın bildirimleri (çevrilir)
Rapor:  docker exec rns-cms python uyarilar.py"""
import csv, datetime as dt, hashlib, html, io, json, math, os, re, sys, threading, time, urllib.parse, urllib.request
from html.parser import HTMLParser

import ceviri

F = os.path.join(os.environ.get("CMS_DATA", "/data"), "cache", "uyari.json")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AfoNode"}
GUN = 86400
ILCE, LAT, LON, MGM_ID = "Karahallı", 38.3242, 29.5425, 96404
USAK = {96401: "Merkez", 96402: "Banaz", 96403: "Eşme", 96404: "Karahallı", 96405: "Sivaslı", 96406: "Ulubey"}
YER = {"Uşak": (38.671, 29.404), "Banaz": (38.753, 29.744), "Eşme": (38.396, 28.991), "Karahallı": (LAT, LON),
       "Sivaslı": (38.499, 29.695), "Ulubey": (38.42, 29.29), "Çivril": (38.30, 29.74), "Bekilli": (38.23, 29.42),
       "Çal": (38.08, 29.40), "Baklan": (37.98, 29.61), "Güney": (38.15, 29.07), "Buldan": (38.05, 28.83),
       "Alaşehir": (38.35, 28.52), "Kula": (38.55, 28.65), "Dinar": (38.07, 30.17), "Sandıklı": (38.46, 30.27),
       "Hocalar": (38.58, 29.97), "Kızılören": (38.25, 30.15), "Çardak": (37.83, 29.67)}
KM = 50                     # yangın için yarıçap
HADISE = {"cold": "Soğuk", "hot": "Sıcak", "fog": "Sis", "agricultural": "Zirai Don", "ice": "Buzlanma ve Don",
          "dust": "Toz Taşınımı", "snowmelt": "Kar Erimesi", "avalanche": "Çığ", "snow": "Kar",
          "thunderstorm": "Gök Gürültülü Sağanak", "wind": "Rüzgar", "rain": "Yağmur"}
FIRMS = ["noaa-20-viirs-c2/csv/J1_VIIRS_C2", "suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2", "noaa-21-viirs-c2/csv/J2_VIIRS_C2"]
DSO = ("https://www.who.int/api/news/diseaseoutbreaknews?$orderby=PublicationDateAndTime%20desc&$top=6"
       "&$select=Title,OverrideTitle,UseOverrideTitle,DonId,PublicationDateAndTime,Summary,Overview")
YEREL = [("Karahallı Kaymakamlığı", "https://www.karahalli.gov.tr/duyurular"),
         ("Uşak Valiliği", "https://www.usak.gov.tr/duyurular")]
SAGLIK = [("Halk Sağlığı", "https://hsgm.saglik.gov.tr"), ("Sağlık Bakanlığı", "https://www.saglik.gov.tr")]
ELE = re.compile(r"ihale|satın al|alımı|alım ilan|personel|atama|kura|sınav|mülakat|sözleşmeli|münhal|kadro|sicil|tayin|"
                 r"teklif|zeyilname|mali tablo|faaliyet raporu|bilgi güvenliği|kiralama|kiraya|satış|tebrik|staj|başvuru sonuç|"
                 r"hizmet standart|kamu hizmet|stratejik plan|performans prog|ziyaret|bir araya geldi|işçi|"
                 r"\bçed\b|parsel|imar plan|ıpard|ipard|çağrı ilan|başvuru çağrı|heyeti|temsilci seçim|hibe", re.I)
SEC = re.compile(r"salgın|hastalı|virüs|virus|grip|influenza|covid|koronavir|kızamık|kuduz|kene|kırım|aşı|bulaş|zehirlen|sıcak hava|"
                 r"soğuk hava|hantavir|sıtma|kolera|tifo|menenjit|mpox|çiçeği|botulizm|vibrio|su kalite|halk sağlığı uyarı|"
                 r"uyarı|toplatıl|geri çek", re.I)
SURE = {"mgm": 900, "ates": 1800, "yerel": 3600, "saglik": 7200, "dso": 7200}
HATA_SURE = 600
SURUM = "3"                 # çeviri kuralı değişince artır: eldekiler yeniden çevrilir
KILIT = threading.Lock()
ACILIS = F + ".acilis"


def al(url, **bas):
    with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **bas}), timeout=25) as y:
        return y.read()


def duz(s):
    s = re.sub(r"</(p|div|li|h\d)>|<br\s*/?>", ". ", s or "", flags=re.I)
    s = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\u200b", "").split())
    s = re.sub(r"^\W*(Situation at a glance|Overview|Summary)\W+", "", s, flags=re.I)
    return re.sub(r"\s+([.,;:])", r"\1", re.sub(r"([.!?:;])(\s*\.)+", r"\1", s)).replace("`", "'").strip(" .") + "."


def utc(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def kisalt(t, n):
    if len(t) <= n:
        return t
    out = ""
    for c in ceviri.cumleler(t):
        if len(out) + len(c) > n:
            break
        out += c + " "
    return out.strip() or t[:n].rsplit(" ", 1)[0] + "…"


# ---------------- MGM ----------------

def mgm_ayikla(gunler):
    out, gor = [], set()
    for ham in gunler:
        for a in ham or []:
            for sv in ("red", "orange", "yellow"):
                ilce = [USAK[x] for x in (a.get("towns") or {}).get(sv) or [] if x in USAK]
                k = (a.get("alertNo"), a.get("begin"), sv)
                if not ilce or k in gor:
                    continue
                gor.add(k)
                out.append({"s": sv, "h": [HADISE.get(x, x) for x in (a.get("weather") or {}).get(sv) or []],
                            "m": " ".join(((a.get("text") or {}).get(sv) or "").replace("`", "'").split()),
                            "b": utc(a["begin"]), "e": utc(a["end"]), "ilce": ilce, "biz": ILCE in ilce})
    out.sort(key=lambda x: (not x["biz"], ("red", "orange", "yellow").index(x["s"]), x["b"]))
    return out


def mgm(_):
    b = {"Origin": "https://www.mgm.gov.tr", "Referer": "https://www.mgm.gov.tr/"}
    return mgm_ayikla([json.loads(al("https://servis.mgm.gov.tr/web/meteoalarm/" + g, **b)) for g in ("today", "tomorrow")])


# ---------------- yangın (uydu) ----------------

def km(a, b, c=LAT, d=LON):
    r = math.radians
    x = math.sin(r(a - c) / 2) ** 2 + math.cos(r(c)) * math.cos(r(a)) * math.sin(r(b - d) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(x))


def yon(a, b):
    y = math.degrees(math.atan2((b - LON) * math.cos(math.radians(LAT)), a - LAT)) % 360
    return ["kuzey", "kuzeydoğu", "doğu", "güneydoğu", "güney", "güneybatı", "batı", "kuzeybatı"][int((y + 22.5) // 45) % 8]


def ates_ayikla(metinler):
    nok = []
    for m in metinler:
        for s in csv.DictReader(io.StringIO(m)):
            a, b = float(s["latitude"]), float(s["longitude"])
            if abs(a - LAT) > 1 or abs(b - LON) > 1 or km(a, b) > KM or s.get("confidence", "") in ("low", "l"):
                continue
            z = dt.datetime.strptime(s["acq_date"] + s["acq_time"].zfill(4), "%Y-%m-%d%H%M").replace(tzinfo=dt.timezone.utc)
            nok.append((a, b, z.timestamp(), float(s.get("frp") or 0)))
    kume = []
    for a, b, z, g in sorted(nok, key=lambda x: -x[2]):       # 3 km içindekiler tek yer
        for k in kume:
            if km(a, b, k["a"], k["b"]) <= 3:
                k["n"] += 1
                k["g"] = max(k["g"], g)
                break
        else:
            kume.append({"a": a, "b": b, "z": z, "g": g, "n": 1})
    out = []
    for k in kume:
        u, yer = min((km(k["a"], k["b"], *YER[y]), y) for y in YER)
        out.append({"km": round(km(k["a"], k["b"])), "yon": yon(k["a"], k["b"]), "yer": yer, "ykm": round(u),
                    "z": k["z"], "n": k["n"], "g": round(k["g"]), "a": round(k["a"], 4), "b": round(k["b"], 4)})
    return sorted(out, key=lambda x: x["km"])


def ates(_):
    met, hata = [], None
    for f in FIRMS:
        try:
            m = al(f"https://firms.modaps.eosdis.nasa.gov/data/active_fire/{f}_Europe_24h.csv").decode()
            if not m.startswith("latitude"):
                raise ValueError("FIRMS biçimi değişmiş")
            met.append(m)
        except Exception as e:
            hata = e
    if not met:
        raise hata
    return ates_ayikla(met)


# ---------------- Türkçe siteler ----------------

AY = {"oca": 1, "şub": 2, "mar": 3, "nis": 4, "may": 5, "haz": 6, "tem": 7, "ağu": 8, "eyl": 9, "eki": 10, "kas": 11, "ara": 12}
TARIH = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d\d)\b|\b(\d{1,2})\s+(Oca|Şub|Mar|Nis|May|Haz|Tem|Ağu|Eyl|Eki|Kas|Ara)[a-zışğçöü]*\.?(?:\s+(20\d\d))?\b", re.I)


def tarih(t):
    m = TARIH.search(t)
    if not m:
        return 0
    try:
        if m.group(3):
            return dt.datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)), 12).timestamp()
        n = dt.datetime.now()
        ay = AY[m.group(5).replace("I", "ı").replace("İ", "i").lower()]
        x = dt.datetime(int(m.group(6) or n.year), ay, int(m.group(4)), 12)
        if not m.group(6) and x > n + dt.timedelta(days=2):
            x = x.replace(year=n.year - 1)
        return x.timestamp()
    except (ValueError, KeyError):
        return 0


class Oku(HTMLParser):
    """Sayfayı ('l', adres, yazı, title, baş, son) ve ('t', yazı, sıra) akışına çevirir."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.akis, self.a, self.sus, self.n = [], None, 0, 0      # n: kaçıncı etiketteyiz

    def handle_starttag(self, t, at):
        self.n += 1
        if t in ("script", "style", "noscript"):
            self.sus += 1
        elif t == "a":
            self.bitir()
            d = dict(at)
            self.a = [d.get("href") or "", [], d.get("title") or "", self.n]

    def handle_endtag(self, t):
        self.n += 1
        if t in ("script", "style", "noscript"):
            self.sus = max(0, self.sus - 1)
        elif t == "a":
            self.bitir()

    def bitir(self):
        if self.a:
            self.akis.append(("l", self.a[0], " ".join(" ".join(self.a[1]).split()), self.a[2], self.a[3], self.n))
        self.a = None

    def handle_data(self, x):
        if self.sus or not x.strip():
            return
        if self.a:
            self.a[1].append(x)
        else:
            self.akis.append(("t", x.strip(), self.n))


def duyuru_ayikla(sayfa, url):
    """Siteye özel kalıp yok: aynı sitedeki, yakınında tarih olan uzun yazılı linkler duyurudur.
    Tarih başlığın önünde de arkasında da olabilir; aradaki etiket sayısı az olan taraf aynı karttır."""
    o = Oku()
    o.feed(sayfa)
    o.close()
    ev = urllib.parse.urlsplit(url).netloc.removeprefix("www.")
    aday, ara = [], []                      # ara: iki aday arasındaki (sıra, yazı) parçaları
    for x in o.akis:
        if x[0] == "t":
            ara.append((x[2], x[1]))
            continue
        u = urllib.parse.urljoin(url, x[1])
        b = TARIH.sub("", x[2]).strip(" -–|·")
        if len(b) < 15 and len(x[3]) >= 15:
            b = x[3].strip()
        yol = urllib.parse.urlsplit(u)
        if ev not in yol.netloc or len(b) < 15 or yol.path.count("-") < 2:
            ara.append((x[4], x[2]))
            continue
        aday.append({"b": " ".join(b.replace("`", "'").split())[:200], "u": u, "ic": tarih(x[2]), "bas": x[4], "son": x[5],
                     "once": ara, "sonra": []})
        if len(aday) > 1:
            aday[-2]["sonra"] = ara
        ara = []
    if aday:
        aday[-1]["sonra"] = ara
    for a in aday:
        a["o"], a["s"] = yakin_tarih(a["once"], a["bas"], True), yakin_tarih(a["sonra"], a["son"], False)
    orta = lambda l: sorted(l)[len(l) // 2] if l else 999
    # ilk adayın önündeki tarih sayfa başlığındaki bugünün tarihi olabilir: birden çok aday varsa sayılmaz
    once = orta([a["o"][1] for a in aday[len(aday) > 1:] if a["o"]]) < orta([a["s"][1] for a in aday if a["s"]])
    out = {}
    for a in aday:
        y = a["o"] if once else a["s"]
        z = a["ic"] or (y[0] if y and y[1] <= 25 else 0)
        if z and a["b"].lower() not in out:
            out[a["b"].lower()] = {"b": a["b"], "z": z, "u": a["u"]}
    return list(out.values())


def yakin_tarih(parca, yer, once):
    """(zaman, arada kaç etiket var): linke en yakın tarih."""
    t, bas = "", []
    for n, x in parca:
        bas.append((len(t), n))
        t += x + " "
    m = list(TARIH.finditer(t))
    if not m:
        return None
    m = m[-1] if once else m[0]
    k = m.end() - 1 if once else m.start()
    n = [n for i, n in bas if i <= k][-1]
    z = tarih(m.group())
    return (z, abs(yer - n)) if z else None


def siteler(liste, uygun, gun):
    out, hata, kac = [], None, 0
    for ad, url in liste:
        try:
            for x in duyuru_ayikla(al(url).decode("utf-8", "replace"), url):
                if time.time() - x["z"] < gun * GUN and uygun(x["b"]):
                    out.append({**x, "k": ad})
            kac += 1
        except Exception as e:
            hata = e
            print("uyarılar:", ad, repr(e)[:120], file=sys.stderr, flush=True)
    if not kac:
        raise hata
    gor = set()                 # aynı duyuru iki sitede de olabilir
    return [x for x in sorted(out, key=lambda x: -x["z"]) if not (x["b"].lower() in gor or gor.add(x["b"].lower()))]


def yerel(_):
    return siteler(YEREL, lambda b: not ELE.search(b), 30)[:6]


def saglik(_):
    return siteler(SAGLIK, lambda b: SEC.search(b) and not ELE.search(b), 60)[:4]


# ---------------- Dünya Sağlık Örgütü ----------------

ULKE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ulkeler.json"), encoding="utf-8"))
HASTALIK = [(re.compile(a, re.I), b) for a, b in [
    (r"Middle East respiratory syndrome( coronavirus)?( \(?MERS(-CoV)?\)?)?", "MERS (Orta Doğu solunum sendromu)"),
    (r"Nipah virus( infection| disease)?", "Nipah virüsü"), (r"Hantavirus( \w+ syndrome| disease| infection| cluster)?", "Hantavirüs"),
    (r"(Avian influenza|Influenza A) ?\(?(A\()?(H\d+N\d+\w*)\)*( virus)?( infection)?", r"Kuş gribi (\3)"),
    (r"Avian influenza", "Kuş gribi"), (r"Mpox( virus)?( clade (\w+))?", lambda m: "Mpox (maymun çiçeği)" + (f" {m.group(3)}" if m.group(3) else "")),
    (r"Ebola( virus)? disease|Ebola", "Ebola"), (r"(Sudan) virus disease", "Sudan virüsü (Ebola)"), (r"Marburg( virus)?( disease)?", "Marburg virüsü"),
    (r"Crimean-Congo ha?emorrhagic fever( \(CCHF\))?", "Kırım-Kongo kanamalı ateşi"), (r"Chikungunya( virus disease| fever)?", "Çikungunya"),
    (r"Yellow fever", "Sarıhumma"), (r"Rift Valley fever", "Rift Vadisi humması"), (r"West Nile( virus| fever)( disease| infection)?", "Batı Nil virüsü"),
    (r"Oropouche( virus)?( disease| fever)?", "Oropouche virüsü"), (r"Lassa fever", "Lassa humması"), (r"Dengue( fever)?", "Dang humması"),
    (r"Zika( virus)?( disease| infection)?", "Zika virüsü"), (r"Measles", "Kızamık"), (r"Rubella", "Kızamıkçık"), (r"Cholera", "Kolera"),
    (r"Diphtheria", "Difteri"), (r"Malaria", "Sıtma"), (r"Plague", "Veba"), (r"Anthrax", "Şarbon"), (r"Rabies", "Kuduz"), (r"Botulism", "Botulizm"),
    (r"Meningococcal (disease|meningitis)|Meningitis", "Menenjit"), (r"Typhoid( fever)?", "Tifo"), (r"Pertussis", "Boğmaca"), (r"Legionell?osis|Legionnaires.? disease", "Lejyoner hastalığı"),
    (r"(Wild |Circulating vaccine-derived )?poliovirus( type (\d))?.*|Poliomyelitis.*|Polio\b", "Çocuk felci"), (r"COVID-19|SARS-CoV-2", "COVID-19"),
    (r"Hepatitis (\w)", r"Hepatit \1"), (r"Acute hepatitis", "Akut hepatit"), (r"Listeriosis", "Listeria"), (r"Salmonella|Salmonellosis", "Salmonella"),
    (r"Methanol poisoning", "Metil alkol zehirlenmesi"), (r"Lead poisoning", "Kurşun zehirlenmesi"), (r"Undiagnosed disease|Unknown disease", "Nedeni bilinmeyen hastalık"),
    (r"Acute respiratory infections?", "Akut solunum yolu enfeksiyonu"), (r"Seasonal influenza", "Mevsimsel grip"), (r"Human metapneumovirus", "Metapnömovirüs"),
    (r"Substandard.*|Falsified.*", "Sahte ya da bozuk ilaç")]]


def ulke(s):
    s = " ".join(s.lower().replace("’", "'").split()).strip(" .")
    s = re.sub(r"^(the )?(who )?(the )?(federal )?", "", s)
    if s in ULKE:
        return ULKE[s]
    p = [x for x in re.split(r",\s*and\s+|,\s*|\s+and\s+|\s*&\s*", s) if x]
    if len(p) > 1 and all(x.removeprefix("the ") in ULKE for x in p):
        return ", ".join(ULKE[x.removeprefix("the ")] for x in p)


def dso_baslik(t):
    """'Nipah virus infection-India' → ('Nipah virüsü', 'Hindistan'). Sözlükte yoksa None (çeviriye gider)."""
    t = " ".join(re.sub("[\u200b-\u200f\u00ad\ufeff]", "", re.sub("[\u2010-\u2015\u2212]", "-", html.unescape(t))).split())
    for m in reversed(list(re.finditer(r"\s*[-–—]\s*", t))):
        u = ulke(t[m.end():])
        if u:
            h, h_tr = t[:m.start()], None
            break
    else:
        h, u, h_tr = t, "", None
    for rx, tr in HASTALIK:
        m = rx.match(h)
        if not m:
            continue
        kalan = re.sub(r"^\W*(in )?|\W+$", "", h[m.end():], flags=re.I)
        if kalan and not u and ulke(kalan):         # "Mpox clade Ia in Germany"
            u, kalan = ulke(kalan), ""
        if len(kalan) < 4:
            h_tr = m.expand(tr) if isinstance(tr, str) else tr(m)
            break
    return h, h_tr, u


def dso(eski):
    onceki = {x["id"]: x for x in eski}
    out, is_ = [], []
    for v in json.loads(al(DSO, Accept="application/json"))["value"]:
        t = (v.get("OverrideTitle") if v.get("UseOverrideTitle") else "") or v.get("Title") or ""
        oz = max((duz(v.get("Summary")), duz(v.get("Overview"))), key=lambda s: min(len(s), 300))
        oz = kisalt(oz, 1000) if len(oz) > 20 else ""
        im = hashlib.md5((SURUM + t + oz).encode()).hexdigest()[:10]
        no = v.get("DonId") or im
        o = onceki.get(no)
        if o and o.get("im") == im and o.get("tr"):
            out.append(o)
            continue
        h, h_tr, u = dso_baslik(t)
        n = int(m.group()) % 20 + 1 if (m := re.search(r"\d+$", no)) else int(im, 16) % 20 + 1
        x = {"id": no, "im": im, "n": n, "o": t.replace("`", "'"), "h": h_tr or h, "u": u, "z": utc(v["PublicationDateAndTime"]),
             "m": oz, "tr": False}
        out.append(x)
        is_.append((x, h_tr))
    if is_:
        try:
            met = [m for x, h_tr in is_ for m in (x["m"] or ".", "." if h_tr else x["h"] + ".")]
            son = ceviri.calistir(met)
            for i, (x, h_tr) in enumerate(is_):
                x["m"] = son[2 * i].replace("`", "'") if x["m"] else ""
                if not h_tr:
                    x["h"] = son[2 * i + 1].strip(" .").replace("`", "'") or x["h"]
                x["tr"] = True
        except Exception as e:
            print("uyarılar: çeviri olmadı, İngilizce kalıyor:", repr(e)[:200], file=sys.stderr, flush=True)
    return out


# ---------------- döngü ----------------

IS = {"mgm": mgm, "ates": ates, "yerel": yerel, "saglik": saglik, "dso": dso}


def oku():
    try:
        d = json.load(open(F, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def topla(adlar=None, simdi=False):
    for ad in adlar or IS:
        e = oku().get(ad) or {}
        if not simdi and time.time() < e.get("sonra", 0):
            continue
        try:
            y = {"l": IS[ad](e.get("l", [])), "z": time.time()}
            tamam = ad != "dso" or all(x["tr"] for x in y["l"])
        except Exception as h:
            print("uyarılar:", ad, repr(h)[:200], file=sys.stderr, flush=True)
            y, tamam = {"l": e.get("l", []), "z": e.get("z", 0), "h": repr(h)[:120]}, False
        y["t"] = time.time()
        y["sonra"] = time.time() + (SURE[ad] if tamam else HATA_SURE)
        with KILIT:
            d = oku()
            d[ad] = y
            os.makedirs(os.path.dirname(F), exist_ok=True)
            with open(F + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(F + ".tmp", F)


def baslat():
    os.makedirs(os.path.dirname(F), exist_ok=True)
    open(ACILIS, "w").close()

    def dongu(adlar):
        try:                            # panel yeni sürümle açıldıysa süzgeç ve çeviri değişikliği hemen görünsün
            topla(adlar, simdi=True)
        except Exception as e:
            print("uyarılar:", repr(e)[:200], flush=True)
        while True:
            try:
                topla(adlar)
            except Exception as e:
                print("uyarılar:", repr(e)[:200], flush=True)
            time.sleep(60)
    # çeviri uzun sürebilir (ilk seferde model iner): hava ve yangın onu beklemesin
    threading.Thread(target=dongu, args=(["mgm", "ates", "yerel", "saglik"],), daemon=True, name="uyarilar").start()
    threading.Thread(target=dongu, args=(["dso"],), daemon=True, name="dso").start()


def rapor():
    s = lambda z: time.strftime("%d.%m %H:%M", time.localtime(z)) if z else "-"
    d = oku()
    for ad in IS:
        e = d.get(ad) or {}
        print(f"== {ad}: {len(e.get('l', []))} kayıt, son {s(e.get('z'))}" + (f"  HATA {e['h']}" if e.get("h") else ""))
        for x in e.get("l", []):
            print("  ", {"mgm": lambda: f"{x['s']} {x['h']} {s(x['b'])}→{s(x['e'])} {x['ilce']}",
                         "ates": lambda: f"{x['km']} km {x['yon']} {x['yer']} {s(x['z'])} n={x['n']} g={x['g']}",
                         "dso": lambda: f"{s(x['z'])} {x['h']} · {x['u']} | {x['o']} | çeviri={x['tr']} | {x['m'][:160]}"}
                  .get(ad, lambda: f"{s(x['z'])} [{x['k']}] {x['b']}")())
    for ad, url in YEREL + SAGLIK:                 # süzgeçten önce sitede ne görülüyor
        try:
            t = al(url).decode("utf-8", "replace")
            l = duyuru_ayikla(t, url)
            print(f"-- {ad}: {len(l)} duyuru okundu")
            for x in l[:5]:
                print("     ", s(x["z"])[:5], x["b"][:90])
        except Exception as h:
            print(f"-- {ad}: {h!r}")


if __name__ == "__main__":
    son = time.time() + 1200            # toplama işini panel yapar; burada ilk tur bitene kadar beklenir
    while time.time() < son:
        d, z = oku(), os.path.getmtime(ACILIS) if os.path.exists(ACILIS) else time.time()
        eksik = [x for x in IS if (d.get(x) or {}).get("t", 0) < z]
        if not eksik:
            break
        print("bekleniyor:", ", ".join(eksik), flush=True)
        time.sleep(15)
    rapor()
    if "ham" in sys.argv:               # site ayıklanamıyorsa: menüden sonra sayfada ne var
        for url in (YEREL[0][1], YEREL[0][1].replace("duyurular", "haberler")):
            o = Oku()
            o.feed(al(url).decode("utf-8", "replace"))
            o.close()
            son = max([i for i, x in enumerate(o.akis) if x[0] == "l" and x[1].rstrip("/").endswith("/iletisim")][:2] or [0])
            print("##", url, len(o.akis), "parça")
            print(" | ".join(x[1] if x[0] == "t" else f"[{x[2] or x[3]}]({x[1]})" for x in o.akis[son + 1:])[:2500])
