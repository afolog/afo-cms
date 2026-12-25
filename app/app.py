import os, re, json, time, shutil, secrets, subprocess, hmac, io, hashlib
from functools import wraps
from flask import Flask, request, jsonify, session, send_from_directory, abort, Response

DATA = os.environ.get("CMS_DATA", "/data")          # = ~/.nomadnetwork/storage
CMS = os.path.join(DATA, "cms")
PAGES = os.path.join(DATA, "pages")
ICERIK = os.path.join(CMS, "icerik")
YEDEK = os.path.join(CMS, "yedek")
SURUM = os.path.join(CMS, "surumler")
MEDYA = os.path.join(PAGES, "medya")
DEFTER = os.path.join(DATA, "defter.json")
BURADA = os.path.dirname(os.path.realpath(__file__))
SIFRE = os.environ.get("CMS_SIFRE", "")

STUB = '''#!/usr/bin/env python3
# afocms-stub (Afo CMS tarafindan yazildi, elle duzenleme)
import os,sys
d=os.path.dirname(os.path.realpath(__file__))
while not os.path.exists(os.path.join(d,"cms","afocms.py")):
    d=os.path.dirname(d)
sys.path.insert(0,os.path.join(d,"cms"))
import afocms
afocms.calistir(__file__)
'''

app = Flask(__name__, static_folder=None)
app.secret_key = os.environ.get("CMS_GIZLI") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
app.config["SESSION_COOKIE_SAMESITE"] = "Strict"
app.config["PERMANENT_SESSION_LIFETIME"] = 30 * 24 * 3600

import sys
sys.path.insert(0, BURADA)
import afocms  # varsayılanlar, menü ve acil bandı için (yolları asıl depoya çevrilir)
afocms.CMS, afocms.STORAGE, afocms.PAGES = CMS, DATA, PAGES
afocms.SAGLIK, afocms.ONB = os.path.join(DATA, "cache", "saglik.json"), os.path.join(CMS, "onbellek")

TR = str.maketrans("çğıöşüÇĞİÖŞÜâîûÂÎÛ", "cgiosuCGIOSUaiuAIU")


def slug(s):
    s = str(s).translate(TR).lower()
    s = re.sub(r"[^a-z0-9_\-/]+", "-", s)
    s = re.sub(r"-{2,}", "-", s)
    s = "/".join(p.strip("-_") for p in s.split("/") if p.strip("-_"))
    return s[:80]


def oku(yol, v=None):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return v


def yaz(yol, veri):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    tmp = yol + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    os.replace(tmp, yol)


def ayarlar():
    a = json.loads(json.dumps(afocms.VARSAYILAN))
    kayit = oku(os.path.join(CMS, "site.json"), {}) or {}
    if "arsiv_yol" in kayit:
        kayit.setdefault("yazilar_yol", kayit.pop("arsiv_yol"))
    a.update(kayit)
    return a


def dizin():
    return oku(os.path.join(CMS, "dizin.json"), []) or []


def mu(yol):
    return os.path.join(PAGES, yol + ".mu")


def stub_mu(yol):
    p = mu(yol)
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8", errors="ignore") as f:
            return "afocms-stub" in f.read(300)
    except Exception:
        return False


def yedekle(p):
    os.makedirs(YEDEK, exist_ok=True)
    rel = os.path.relpath(p, PAGES).replace(os.sep, "__")
    hedef = os.path.join(YEDEK, time.strftime("%Y%m%d-%H%M%S-") + rel)
    shutil.move(p, hedef)
    return hedef


def stub_yaz(yol):
    p = mu(yol)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(STUB)
    os.chmod(p, 0o755)
    for k in afocms.KIPLER:
        afocms.ic_yaz(yol + ".mu", PAGES, k)


def stub_sil(yol):
    if stub_mu(yol):
        os.remove(mu(yol))
        afocms.kip_sil(yol + ".mu", PAGES)
        d = os.path.dirname(mu(yol))
        while os.path.realpath(d) != os.path.realpath(PAGES):
            try:
                os.rmdir(d)
            except OSError:
                break
            d = os.path.dirname(d)


def ozel_yollar(a=None):
    a = a or ayarlar()
    return {"index", a.get("yazilar_yol", "yazilar"), a.get("defter_yol", "defter"), a.get("yonetim_yol", "yonetim")}


# ---------------- ilk kurulum ----------------

ETIKETLER = {"hava": "Hava durumu", "piyasa": "Piyasa", "deprem": "Son depremler",
             "haber": "Haberler", "uyari": "Uyarılar", "sinyal": "Sinyal ölçer", "hakkinda": "Hakkında"}


def eski_menu():
    """Kurulum betiğinin kaydettiği eski ana sayfa çıktısından menüyü çıkarır."""
    menu = []
    t = ""
    try:
        t = open(os.path.join(CMS, "eski-index.txt"), encoding="utf-8").read()
    except Exception:
        pass
    for lbl, hedef in re.findall(r"`\[([^`\]]*)`(:/page/[^\]`]+)\]", t):
        ad = re.sub(r"^[\s(\d)»›.\-]*", "", lbl).strip() or hedef
        if "eglence" in hedef or hedef.endswith("/index.mu"):
            continue
        if hedef not in [m["hedef"] for m in menu]:
            menu.append({"etiket": ad, "hedef": hedef})
    if not menu:
        for f in sorted(os.listdir(PAGES)) if os.path.isdir(PAGES) else []:
            b = f[:-3]
            if f.endswith(".mu") and b in ETIKETLER:
                menu.append({"etiket": ETIKETLER[b], "hedef": f":/page/{f}"})
    return menu


def moduller_kur():
    """Eski betik sayfaların yeni sürümlerini (moduller/) storage'a yazar.
    'afocms-modul' işareti olmayan eski dosya ilk seferde yedeklenir."""
    kok = os.path.join(BURADA, "moduller")
    for alt, hedef_kok in (("lib", os.path.join(DATA, "lib")), ("pages", PAGES)):
        kaynak = os.path.join(kok, alt)
        if not os.path.isdir(kaynak):
            continue
        os.makedirs(hedef_kok, exist_ok=True)
        for f in sorted(os.listdir(kaynak)):
            src, dst = os.path.join(kaynak, f), os.path.join(hedef_kok, f)
            if not os.path.isfile(src) or f.endswith((".pyc", ".tmp")):
                continue
            yeni = open(src, encoding="utf-8").read()
            if os.path.exists(dst):
                try:
                    eski = open(dst, encoding="utf-8", errors="ignore").read()
                except Exception:
                    eski = ""
                if eski == yeni:
                    continue
                if "afocms-modul" not in eski[:400]:
                    os.makedirs(YEDEK, exist_ok=True)
                    shutil.copy(dst, os.path.join(YEDEK, time.strftime("%Y%m%d-%H%M%S-") + alt + "__" + f))
            tmp = dst + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(yeni)
            os.replace(tmp, dst)
            if alt == "pages" or yeni.startswith("#!"):
                os.chmod(dst, 0o755)


def ilk_kurulum():
    for d in (CMS, ICERIK, YEDEK, SURUM, PAGES):
        os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(BURADA, "afocms.py"), os.path.join(CMS, "afocms.py"))
    try:
        moduller_kur()
    except Exception as e:
        print("modül kurulumu:", e, flush=True)
    try:
        afocms.yuva_kur(PAGES)
        afocms.ic_kur(PAGES)
    except Exception as e:
        print("ic kurulumu:", e, flush=True)
    site = os.path.join(CMS, "site.json")
    if not os.path.exists(site):
        a = json.loads(json.dumps(afocms.VARSAYILAN))
        menu = eski_menu()
        # Yazılar ve defter menüde olsun
        hedefler = [m["hedef"] for m in menu]
        if ":/page/defter.mu" not in hedefler:
            menu.append({"etiket": "Ziyaretçi defteri", "hedef": ":/page/defter.mu"})
        menu.insert(0, {"etiket": "Yazılar", "hedef": ":/page/yazilar.mu"})
        a["menu"] = menu
        yaz(site, a)
    if not os.path.exists(os.path.join(CMS, "dizin.json")):
        yaz(os.path.join(CMS, "dizin.json"), [])
    a = ayarlar()
    # geçiş: eski ayar adı ve eski sayfa adları (gunluk/gundem) -> yazilar
    if "arsiv_yol" in (oku(os.path.join(CMS, "site.json"), {}) or {}):
        yaz(os.path.join(CMS, "site.json"), a)
    if a.get("yazilar_yol") in ("gunluk", "gundem") and stub_mu("yazilar") is not False:
        eskiy = a["yazilar_yol"]
        stub_sil(eskiy)
        a["yazilar_yol"] = "yazilar"
        a["menu"] = [{"etiket": "Yazılar", "hedef": ":/page/yazilar.mu"} if m.get("hedef") == f":/page/{eskiy}.mu" else m
                     for m in a.get("menu", [])]
        for k in ("arsiv_ad", "yonlendir"):
            a.pop(k, None)
        yaz(os.path.join(CMS, "site.json"), a)
    for e in ("gunluk", "gundem"):
        if e != a.get("yazilar_yol") and stub_mu(e):
            stub_sil(e)
    yh = f":/page/{a.get('yazilar_yol', 'yazilar')}.mu"
    if any(m.get("hedef") in (":/page/gunluk.mu", ":/page/gundem.mu") for m in a.get("menu", [])):
        yeni, gor = [], set()
        for m in a["menu"]:
            if m.get("hedef") in (":/page/gunluk.mu", ":/page/gundem.mu"):
                m = {"etiket": "Yazılar", "hedef": yh}
            if m["hedef"] not in gor:
                gor.add(m["hedef"]); yeni.append(m)
        a["menu"] = yeni
        yaz(os.path.join(CMS, "site.json"), a)
    for y in ozel_yollar(a):
        if stub_mu(y) is False:      # var ama CMS dosyası değil -> yedekle
            yedekle(mu(y))
        if not stub_mu(y):
            stub_yaz(y)
    for x in dizin():
        if x.get("durum") == "yayinda" and not os.path.exists(mu(x["yol"])):
            stub_yaz(x["yol"])
    # Acil durum rehberi: bir kez CMS sayfası olarak eklenir (panelden düzenlenir)
    if not a.get("acil_rehber_eklendi"):
        try:
            d = dizin()
            if not any(x["yol"] == "acil-rehber" for x in d) and stub_mu("acil-rehber") is None:
                govde = open(os.path.join(BURADA, "tohum", "acil-rehber.mu"), encoding="utf-8").read()
                id_ = secrets.token_hex(5)
                yaz(os.path.join(ICERIK, id_ + ".json"), {"govde": govde})
                d.append({"id": id_, "tur": "sayfa", "baslik": "Acil durum rehberi", "yol": "acil-rehber",
                          "tarih": time.strftime("%Y-%m-%dT%H:%M"), "durum": "yayinda", "onbellek": None,
                          "eski_yollar": [], "z": int(time.time()), "boyut": len(govde.encode())})
                yaz(os.path.join(CMS, "dizin.json"), d)
                stub_yaz("acil-rehber")
                if not any(m.get("hedef") == ":/page/acil-rehber.mu" for m in a.get("menu", [])):
                    a.setdefault("menu", []).insert(1, {"etiket": "Acil durum rehberi", "hedef": ":/page/acil-rehber.mu"})
            a["acil_rehber_eklendi"] = True
            yaz(os.path.join(CMS, "site.json"), a)
        except Exception as e:
            print("acil rehber:", e, flush=True)
    try:
        import paket as _pk
        _pk.izin_baglari()
    except Exception as e:
        print("paket izin bağları:", e, flush=True)
    # Paketler sayfası bir kez menüye eklenir (sonra çıkarılırsa geri gelmez)
    if not a.get("paket_menude_eklendi"):
        if not any(m.get("hedef") == ":/page/paket.mu" for m in a.get("menu", [])):
            a.setdefault("menu", []).append({"etiket": "Paketler", "hedef": ":/page/paket.mu"})
        a["paket_menude_eklendi"] = True
        yaz(os.path.join(CMS, "site.json"), a)
    if not a.get("uyari_menude_eklendi"):
        m = a.setdefault("menu", [])
        if not any(x.get("hedef") == ":/page/uyari.mu" for x in m):
            yer = next((i for i, x in enumerate(m) if x.get("hedef") == ":/page/acil-rehber.mu"), -1) + 1
            m.insert(yer, {"etiket": "Uyarılar", "hedef": ":/page/uyari.mu"})
        a["uyari_menude_eklendi"] = True
        yaz(os.path.join(CMS, "site.json"), a)


# ---------------- yetki ----------------

def giris_gerekli(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("ok"):
            return jsonify(hata="Giriş gerekli"), 401
        return f(*a, **k)
    return w


_deneme = {}
SIFRE_DOSYA = os.path.join(CMS, "panel-sifre.json")


def sifre_ozet(s, tuz):
    return hashlib.pbkdf2_hmac("sha256", s.encode(), bytes.fromhex(tuz), 200_000).hex()


def sifre_dogru(s):
    d = oku(SIFRE_DOSYA)
    if d and d.get("ozet") and d.get("tuz"):
        return hmac.compare_digest(sifre_ozet(s, d["tuz"]), d["ozet"])
    return bool(SIFRE) and hmac.compare_digest(s, SIFRE)


@app.post("/api/sayac")
def sayac_ayarla():
    if not session.get("ok"):
        return jsonify(hata="Giriş gerekli"), 401
    try:
        n = max(0, int((request.json or {}).get("deger", 0)))
    except Exception:
        return jsonify(hata="Sayı gir"), 400
    with open(os.path.join(DATA, "sayac.txt"), "w") as f:
        f.write(str(n))
    return jsonify(ok=True, sayac=n)


@app.post("/api/yonetim-sifre")
def yonetim_sifre():
    if not session.get("ok"):
        return jsonify(hata="Giriş gerekli"), 401
    f = os.path.join(CMS, "yonetim-sifre.json")
    j = request.json or {}
    if j.get("kapat"):
        if os.path.exists(f):
            os.remove(f)
        return jsonify(ok=True, acik=False)
    yeni = str(j.get("yeni", ""))
    if len(yeni) < 8:
        return jsonify(hata="En az 8 karakter"), 400
    tuz = secrets.token_hex(16)
    yaz(f, {"tuz": tuz, "ozet": sifre_ozet(yeni, tuz), "z": int(time.time())})
    os.chmod(f, 0o600)
    return jsonify(ok=True, acik=True)


@app.post("/api/sifre")
def sifre_degistir():
    if not session.get("ok"):
        return jsonify(hata="Giriş gerekli"), 401
    j = request.json or {}
    if not sifre_dogru(str(j.get("eski", ""))):
        return jsonify(hata="Mevcut şifre yanlış"), 403
    yeni = str(j.get("yeni", ""))
    if len(yeni) < 8:
        return jsonify(hata="Yeni şifre en az 8 karakter olmalı"), 400
    if yeni != str(j.get("yeni2", "")):
        return jsonify(hata="Yeni şifreler aynı değil"), 400
    tuz = secrets.token_hex(16)
    yaz(SIFRE_DOSYA, {"tuz": tuz, "ozet": sifre_ozet(yeni, tuz), "z": int(time.time())})
    try:
        os.chmod(SIFRE_DOSYA, 0o600)
    except Exception:
        pass
    return jsonify(ok=True)


@app.post("/api/giris")
def giris():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr)
    n, z = _deneme.get(ip, (0, 0))
    if n >= 5 and time.time() - z < 300:
        return jsonify(hata="Çok fazla deneme, 5 dk bekle"), 429
    s = (request.json or {}).get("sifre", "")
    if sifre_dogru(str(s)):
        session.permanent = True
        session["ok"] = True
        _deneme.pop(ip, None)
        return jsonify(ok=True)
    _deneme[ip] = (n + 1, time.time())
    return jsonify(hata="Şifre yanlış"), 403


@app.post("/api/cikis")
def cikis():
    session.clear()
    return jsonify(ok=True)


# ---------------- içerik ----------------

def dosyalar():
    out = []
    for kok, dirs, files in os.walk(PAGES):
        dirs[:] = [d for d in dirs if not d.startswith(".") and not (kok == PAGES and (d in afocms.KIPLER or d in (afocms.YUVA, afocms.UYUVA)))]
        for f in files:
            if f.startswith(".") or f.endswith(".tmp"):
                continue
            p = os.path.join(kok, f)
            rel = os.path.relpath(p, PAGES).replace(os.sep, "/")
            cms = modul = False
            if f.endswith(".mu"):
                try:
                    bas = open(p, encoding="utf-8", errors="ignore").read(400)
                    cms, modul = "afocms-stub" in bas, "afocms-modul" in bas
                except Exception:
                    pass
            out.append({"yol": rel, "boyut": os.path.getsize(p), "cms": cms, "modul": modul,
                        "calisir": os.access(p, os.X_OK), "z": int(os.path.getmtime(p))})
    out.sort(key=lambda x: x["yol"])
    return out


@app.get("/api/durum")
@giris_gerekli
def durum():
    a = ayarlar()
    ac = a.get("acil") or {}
    return jsonify(ayarlar=a, acil_acik=afocms.acil_acik(ac), acil_bitis=afocms.acil_bitis(ac), dizin=dizin(), dosyalar=dosyalar(),
                   yonetim_acik=os.path.exists(os.path.join(CMS, "yonetim-sifre.json")), sayac=sayac_oku())


def sayac_oku():
    try:
        return int(open(os.path.join(DATA, "sayac.txt")).read().strip() or 0)
    except Exception:
        return 0


@app.get("/api/icerik/<id_>")
@giris_gerekli
def icerik_al(id_):
    x = next((k for k in dizin() if k["id"] == id_), None)
    if not x:
        abort(404)
    g = oku(os.path.join(ICERIK, id_ + ".json"), {}) or {}
    surumler = sorted(os.listdir(os.path.join(SURUM, id_)), reverse=True) if os.path.isdir(os.path.join(SURUM, id_)) else []
    return jsonify(dict(x, govde=g.get("govde", ""), surumler=surumler[:10]))


@app.get("/api/surum/<id_>/<ad>")
@giris_gerekli
def surum_al(id_, ad):
    if not re.fullmatch(r"[0-9a-f]+", id_) or not re.fullmatch(r"[0-9\-]+\.json", ad):
        abort(400)
    return jsonify(oku(os.path.join(SURUM, id_, ad), {}))


@app.post("/api/icerik")
@giris_gerekli
def icerik_kaydet():
    j = request.json or {}
    a = ayarlar()
    d = dizin()
    id_ = j.get("id") or secrets.token_hex(5)
    if not re.fullmatch(r"[0-9a-f]+", id_):
        return jsonify(hata="Geçersiz id"), 400
    eski = next((k for k in d if k["id"] == id_), None)
    baslik = " ".join(str(j.get("baslik", "")).split())[:120]
    if not baslik:
        return jsonify(hata="Başlık boş olamaz"), 400
    klasor = slug(j.get("klasor", ""))
    dosya = slug(str(j.get("dosya", "")).replace("/", "-")) or slug(baslik.replace("/", "-"))
    if dosya.endswith(".mu"):
        dosya = dosya[:-3]
    if not dosya:
        return jsonify(hata="Dosya adı boş olamaz"), 400
    yol = f"{klasor}/{dosya}" if klasor else dosya
    if yol.count("/") > 2:
        return jsonify(hata="En fazla 2 klasör derinliği"), 400
    if yol in ozel_yollar(a):
        return jsonify(hata=f"'{yol}' sistem sayfası, başka ad seç"), 409
    for k in d:
        if k["id"] != id_ and (k["yol"] == yol):
            return jsonify(hata=f"'{yol}.mu' başka bir içerikte kullanılıyor"), 409
    if stub_mu(yol) is False:
        return jsonify(hata=f"'{yol}.mu' adında CMS dışı bir sayfa var (Diğer sayfalar sekmesi)"), 409
    tarih = str(j.get("tarih") or time.strftime("%Y-%m-%dT%H:%M"))[:16]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", tarih):
        return jsonify(hata="Tarih biçimi hatalı"), 400
    onb = j.get("onbellek")
    onb = None if onb in (None, "") else max(0, min(86400 * 7, int(onb)))
    durum_ = "yayinda" if j.get("durum") == "yayinda" else "taslak"
    tur = "sayfa" if j.get("tur") == "sayfa" else "yazi"
    govde = str(j.get("govde", "")).replace("\r\n", "\n")

    eski_yollar = list((eski or {}).get("eski_yollar") or [])
    if eski and eski["yol"] != yol:
        if eski.get("durum") == "yayinda" and eski["yol"] not in eski_yollar:
            eski_yollar.append(eski["yol"])          # yönlendirme sayfası kalsın
        elif eski.get("durum") != "yayinda":
            stub_sil(eski["yol"])
    eski_yollar = [y for y in eski_yollar if y != yol][-10:]

    # eski sürümü sakla
    if eski:
        g = oku(os.path.join(ICERIK, id_ + ".json"), {}) or {}
        if g.get("govde", "") != govde or eski.get("baslik") != baslik:
            yaz(os.path.join(SURUM, id_, time.strftime("%Y%m%d-%H%M%S") + ".json"),
                dict(eski, govde=g.get("govde", "")))
            sd = os.path.join(SURUM, id_)
            for f in sorted(os.listdir(sd))[:-20]:
                os.remove(os.path.join(sd, f))

    kayit = {"id": id_, "tur": tur, "baslik": baslik, "yol": yol, "tarih": tarih,
             "durum": durum_, "onbellek": onb, "eski_yollar": eski_yollar,
             "z": int(time.time()), "boyut": len(govde.encode())}
    yaz(os.path.join(ICERIK, id_ + ".json"), {"govde": govde})
    d = [k for k in d if k["id"] != id_] + [kayit]
    yaz(os.path.join(CMS, "dizin.json"), d)

    # ana menü bağlantısı
    if "menude" in j:
        a = ayarlar()
        eski_h = {f":/page/{y}.mu" for y in ([eski["yol"]] if eski else []) + eski_yollar}
        yeni_h = f":/page/{yol}.mu"
        menu = [m for m in a.get("menu", []) if m.get("hedef") not in eski_h | {yeni_h}]
        if j.get("menude") and durum_ == "yayinda":
            onceki = next((m for m in a.get("menu", []) if m.get("hedef") in eski_h | {yeni_h}), None)
            konum = a.get("menu", []).index(onceki) if onceki else len(menu)
            menu.insert(min(konum, len(menu)), {"etiket": (onceki or {}).get("etiket") if onceki and eski and onceki.get("etiket") != eski.get("baslik") else baslik, "hedef": yeni_h})
        a["menu"] = menu
        yaz(os.path.join(CMS, "site.json"), a)

    if durum_ == "yayinda":
        stub_yaz(yol)
        for y in eski_yollar:
            if stub_mu(y) is None:
                stub_yaz(y)
    else:
        stub_sil(yol)
    return jsonify(ok=True, kayit=kayit, yeni=not eski)


@app.delete("/api/icerik/<id_>")
@giris_gerekli
def icerik_sil(id_):
    d = dizin()
    x = next((k for k in d if k["id"] == id_), None)
    if not x:
        abort(404)
    for y in [x["yol"]] + list(x.get("eski_yollar") or []):
        stub_sil(y)
    src = os.path.join(ICERIK, id_ + ".json")
    if os.path.exists(src):
        os.makedirs(YEDEK, exist_ok=True)
        g = oku(src, {}) or {}
        yaz(os.path.join(YEDEK, time.strftime("%Y%m%d-%H%M%S-silinen-") + id_ + ".json"), dict(x, govde=g.get("govde", "")))
        os.remove(src)
    yaz(os.path.join(CMS, "dizin.json"), [k for k in d if k["id"] != id_])
    hedefler = {f":/page/{y}.mu" for y in [x["yol"]] + list(x.get("eski_yollar") or [])}
    a = ayarlar()
    if any(m.get("hedef") in hedefler for m in a.get("menu", [])):
        a["menu"] = [m for m in a["menu"] if m.get("hedef") not in hedefler]
        yaz(os.path.join(CMS, "site.json"), a)
    return jsonify(ok=True)


@app.post("/api/ayarlar")
@giris_gerekli
def ayar_kaydet():
    j = request.json or {}
    eski = ayarlar()
    a = dict(eski)
    for k in ("baslik", "alt_baslik", "frekans", "ust_metin", "alt_metin"):
        if k in j:
            a[k] = str(j[k])[:4000]
    if j.get("tema") in afocms.TEMALAR:
        a["tema"] = j["tema"]
    for k, lo, hi in (("genislik", 28, 80), ("son_yazi", 0, 20), ("defter_limit", 10, 1000), ("defter_aralik", 0, 3600),
                     ("paket_aralik", 1, 720), ("paket_izin_saat", 1, 24), ("canli_dk", 1, 1440), ("ekran_genislik", 30, 120)):
        if k in j:
            try:
                a[k] = max(lo, min(hi, int(j[k])))
            except Exception:
                pass
    for k in ("menu_aralik", "durum_goster", "canli_ozellik", "canli_varsayilan"):
        if k in j:
            a[k] = bool(j[k])
    if "menu" in j:
        a["menu"] = [{"etiket": " ".join(str(m.get("etiket", "")).split())[:60],
                      "hedef": str(m.get("hedef", "")).strip()[:200]}
                     for m in j["menu"] if str(m.get("hedef", "")).strip()][:40]
    if "acil" in j:
        ac = j["acil"] or {}
        yeni = {"aktif": bool(ac.get("aktif")), "seviye": ac.get("seviye") if ac.get("seviye") in afocms.SEVIYE else "acil",
                "metin": str(ac.get("metin", ""))[:1000], "her_sayfa": bool(ac.get("her_sayfa", True)),
                "zaman": (eski.get("acil") or {}).get("zaman", 0), "bitis": 0}
        if yeni["aktif"]:
            simdi = int(time.time())
            if yeni["metin"] != (eski.get("acil") or {}).get("metin") or not afocms.acil_acik(eski.get("acil")):
                yeni["zaman"] = simdi
            saat = afocms.acil_saat(ac.get("saat", ""))
            yeni["bitis"] = simdi + saat * 3600 if saat else 0
        a["acil"] = yeni
    yeniler = {}
    for k in ("yazilar_yol", "defter_yol", "yonetim_yol"):
        if k in j:
            y = slug(j[k])
            if not y or y == "index":
                return jsonify(hata=f"{k} geçersiz"), 400
            if y != eski.get(k):
                if any(x["yol"] == y for x in dizin()) or stub_mu(y) is False:
                    return jsonify(hata=f"'{y}.mu' zaten kullanılıyor"), 409
                yeniler[k] = y
    if a.get("yazilar_yol") == a.get("defter_yol") and not yeniler:
        pass
    for k, y in yeniler.items():
        stub_sil(eski[k])
        a[k] = y
        stub_yaz(y)
        a["menu"] = [dict(m, hedef=f":/page/{y}.mu") if m["hedef"] == f":/page/{eski[k]}.mu" else m for m in a["menu"]]
    yaz(os.path.join(CMS, "site.json"), a)
    return jsonify(ok=True, ayarlar=a)


# ---------------- önizleme ----------------

@app.post("/api/onizle")
@giris_gerekli
def onizle():
    """Kayıtlı bir sayfanın gerçek çıktısını (afocms ile) döndürür."""
    yol = slug((request.json or {}).get("yol", "index")) or "index"
    p = mu(yol)
    if not os.path.exists(p):
        return jsonify(hata="Sayfa yok"), 404
    env = {"PATH": os.environ.get("PATH", ""), "AFOCMS_ONIZLE": "1", "TZ": os.environ.get("TZ", "Europe/Istanbul")}
    try:
        if stub_mu(yol):
            out = subprocess.run([sys.executable, os.path.join(CMS, "afocms.py"), p], capture_output=True, timeout=10, env=env).stdout
        elif os.access(p, os.X_OK):
            return jsonify(metin="# Bu sayfa sunucuda çalışan bir betik; önizlemesi burada yapılamıyor.\n`[« Ana sayfa`:/page/index.mu]")
        else:
            out = open(p, "rb").read()
    except Exception as e:
        return jsonify(hata=str(e)), 500
    return jsonify(metin=out.decode("utf-8", "replace"))


# ---------------- defter ----------------

@app.get("/api/defter")
@giris_gerekli
def defter_al():
    return jsonify(oku(DEFTER, []) or [])


@app.post("/api/defter/sil")
@giris_gerekli
def defter_sil():
    j = request.json or {}
    kayit = oku(DEFTER, []) or []
    hedef = (j.get("i"), j.get("m"), j.get("t"))
    yeni = [k for k in kayit if (k.get("i"), k.get("m"), k.get("t")) != hedef]
    yaz(DEFTER, yeni)
    return jsonify(ok=True, kalan=len(yeni))


# ---------------- dosyalar ----------------

def guvenli(rel):
    p = os.path.realpath(os.path.join(PAGES, rel))
    if not p.startswith(os.path.realpath(PAGES) + os.sep):
        abort(400)
    return p


@app.post("/api/dosya/kaldir")
@giris_gerekli
def dosya_kaldir():
    rel = (request.json or {}).get("yol", "")
    p = guvenli(rel)
    if not os.path.isfile(p):
        abort(404)
    if rel.endswith(".mu") and stub_mu(rel[:-3]):
        return jsonify(hata="CMS sayfası; İçerik sekmesinden sil"), 409
    if rel.endswith(".mu") and "afocms-modul" in open(p, encoding="utf-8", errors="ignore").read(400):
        return jsonify(hata="Hazır modül; menüden çıkarman yeterli"), 409
    h = yedekle(p)
    a = ayarlar()
    a["menu"] = [m for m in a["menu"] if m["hedef"] != f":/page/{rel}"]
    yaz(os.path.join(CMS, "site.json"), a)
    return jsonify(ok=True, yedek=os.path.basename(h))


@app.get("/api/dosya/oku")
@giris_gerekli
def dosya_oku():
    p = guvenli(request.args.get("yol", ""))
    if not os.path.isfile(p) or os.path.getsize(p) > 200_000:
        abort(404)
    return jsonify(metin=open(p, encoding="utf-8", errors="replace").read())


# ---------------- medya ----------------

@app.post("/api/medya")
@giris_gerekli
def medya_yukle():
    from PIL import Image, ImageOps
    f = request.files.get("dosya")
    if not f:
        return jsonify(hata="Dosya yok"), 400
    gen = max(40, min(1200, int(request.form.get("genislik", 240))))
    kal = max(10, min(95, int(request.form.get("kalite", 45))))
    gri = request.form.get("gri") == "1"
    ad = slug(request.form.get("ad") or os.path.splitext(f.filename or "resim")[0]).replace("/", "-") or "resim"
    try:
        im = Image.open(f.stream)
        im = ImageOps.exif_transpose(im)
    except Exception:
        return jsonify(hata="Resim açılamadı"), 400
    if gri:
        im = im.convert("L")
    elif im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
    if im.width > gen:
        im = im.resize((gen, max(1, round(im.height * gen / im.width))), Image.LANCZOS)
    os.makedirs(MEDYA, exist_ok=True)
    hedef = os.path.join(MEDYA, ad + ".webp")
    i = 2
    while os.path.exists(hedef):
        hedef = os.path.join(MEDYA, f"{ad}-{i}.webp")
        i += 1
    im.save(hedef, "WEBP", quality=kal, method=6)
    rel = os.path.relpath(hedef, PAGES).replace(os.sep, "/")
    return jsonify(ok=True, yol=rel, boyut=os.path.getsize(hedef), en=im.width, boy=im.height)


@app.get("/media/<path:rel>")
def medya_goster(rel):
    """Sayfalardaki resimler (site girişsiz gösterir); resim dışı dosya verilmez."""
    p = guvenli(rel)
    if not os.path.isfile(p) or not p.lower().endswith((".webp", ".png", ".jpg", ".jpeg", ".gif")):
        abort(404)
    return send_from_directory(os.path.dirname(p), os.path.basename(p))


# ---------------- paketler ----------------
import paket


def _paket_ozet():
    d = paket.durum()
    out = []
    for k in paket.kaynaklar():
        st = d.get("k", {}).get(k["id"], {})
        out.append(dict(k, **{x: st.get(x) for x in ("surum", "tarih", "beta", "sayfa", "dosyalar", "hata", "kontrol")}))
    return out


@app.get("/api/paketler")
@giris_gerekli
def paket_liste():
    return jsonify(kaynaklar=_paket_ozet(), son=paket.durum().get("son", 0), calisiyor=paket.calisiyor(),
                   toplam=paket.toplam(), linux=paket.durum().get("k", {}).get("linux"),
                   zim=[dict(x, baslik=_zim_ad(x["ad"])) for x in paket.zim_listesi()])


ZIM_ADLAR = [("wikipedia_tr", "Vikipedi (Türkçe, resimsiz)"), ("mdwiki_en", "WikiMed tıp ansiklopedisi (İngilizce)"),
             ("zimgit-post-disaster", "Afet sonrası yaşam (İngilizce)"), ("zimgit-medicine", "Tıp ve ilk yardım (İngilizce)"),
             ("zimgit-water", "Su temini ve arıtma (İngilizce)"), ("zimgit-food-preparation", "Yiyecek hazırlama ve saklama (İngilizce)")]


def _zim_ad(f):
    return next((b for o, b in ZIM_ADLAR if f.startswith(o)), f.rsplit("_", 1)[0])


@app.get("/zim/<ad>")
def zim_indir(ad):
    """Kiwix içeriği indirme (yerel ağ, giriş gerekmez)."""
    if not any(x["ad"] == ad for x in paket.zim_listesi()):
        abort(404)
    return send_from_directory(paket.ZIM, ad, as_attachment=True)


@app.post("/api/paketler/kontrol")
@giris_gerekli
def paket_kontrol():
    import threading
    if paket.calisiyor()["durum"]:
        return jsonify(ok=True, zaten=True)
    threading.Thread(target=paket.kontrol, args=((request.json or {}).get("id"),), daemon=True).start()
    return jsonify(ok=True)


@app.post("/api/paketler/kaynak")
@giris_gerekli
def paket_kaynak():
    j = request.json or {}
    l = paket.kaynaklar()
    tur = j.get("tur") if j.get("tur") in ("github", "pypi", "osmand", "osmand-harita") else "github"
    repo = str(j.get("repo", "")).strip().strip("/")
    repo = re.sub(r"^https?://(github\.com|pypi\.org/project)/", "", repo).strip("/")
    if tur == "github" and not re.fullmatch(r"[\w.\-]+/[\w.\-]+", repo):
        return jsonify(hata="GitHub için kullanıcı/depo yaz (ör. markqvist/Sideband)"), 400
    if tur == "pypi" and not re.fullmatch(r"[\w.\-]+", repo):
        return jsonify(hata="PyPI paket adı geçersiz"), 400
    filtre = str(j.get("filtre", ""))[:300]
    try:
        re.compile(filtre)
    except re.error:
        return jsonify(hata="Dosya filtresi geçersiz"), 400
    if tur.startswith("osmand"):
        repo = ""
    id_ = slug(j.get("id") or repo.split("/")[-1] or tur).replace("/", "-")[:40] or "paket"
    var = next((k for k in l if k["id"] == id_), None)
    if not j.get("id"):
        i = 2
        while next((k for k in l if k["id"] == id_), None):
            id_ = f"{id_[:36]}-{i}"
            i += 1
        var = None
    yeni = {"id": id_, "ad": str(j.get("ad") or repo)[:60], "tur": tur, "repo": repo, "filtre": filtre,
            "beta": bool(j.get("beta")), "acik": bool(j.get("acik", True))}
    if var:
        var.update(yeni)
    else:
        l.append(yeni)
    paket.kaynak_kaydet(l)
    return jsonify(ok=True, id=id_)


@app.delete("/api/paketler/kaynak/<id_>")
@giris_gerekli
def paket_kaynak_sil(id_):
    paket.kaynak_sil(id_)
    shutil.rmtree(os.path.join(paket.KOK, id_), ignore_errors=True)
    d = paket.durum()
    d.get("k", {}).pop(id_, None)
    yaz(paket.DURUM_F, d)
    return jsonify(ok=True)


@app.get("/paket/<id_>/<ad>")
def paket_indir(id_, ad):
    """Yerel ağdan indirme (giriş gerekmez)."""
    klasor = os.path.join(paket.KOK, id_)
    p = os.path.realpath(os.path.join(klasor, ad))
    if not p.startswith(os.path.realpath(paket.KOK) + os.sep) or not os.path.isfile(p):
        abort(404)
    return send_from_directory(klasor, ad, as_attachment=True)


NOT_INDIR = {
    "osmand": "Haritayı kullanmak için önce bu uygulamayı kur.",
    "osmand-harita": "Kendi bölgeni indir (Uşak: <b>aegean</b> = Ege). İnince dosyaya dokun → <b>OsmAnd ile aç</b>; "
                     "OsmAnd haritayı içeri alır, internetsiz çalışır.",
}


@app.get("/indir")
def indir_sayfa():
    """Herkese açık indirme sayfası (yerel ağ / misafir Wi-Fi) + Linux kurulum rehberi."""
    from html import escape as e
    sys.path.insert(0, os.path.join(BURADA, "moduller", "lib"))
    sys.dont_write_bytecode = True
    from kurulum_rehber import REHBER
    st = paket.durum().get("k", {})

    def dosya_li(id_, x):
        return (f"<li><a href='/paket/{e(id_)}/{e(x['ad'])}'>{e(x['ad'])}</a> "
                f"<small>{x['boyut'] / 1048576:.1f} MB</small></li>")

    satir = []
    lx = st.get("linux", {})
    if lx.get("dosyalar"):
        satir.append(f"<h2>🐧 Linux kurulum paketi <small>{e(lx.get('surum', ''))}</small></h2><ul>"
                     + "".join(dosya_li("linux", x) for x in lx["dosyalar"]) + "</ul>"
                     "<p><small>Bağımlılıklar dahil, internetsiz kurulur. Aşağıdaki rehbere bak.</small></p>")
    for k in _paket_ozet():
        if not k.get("acik") or not k.get("dosyalar") or k.get("grup") == "linux":
            continue
        satir.append(f"<h2>{e(k['ad'])} <small>{e(k.get('surum') or '')}{' beta' if k.get('beta') and 'beta' not in str(k.get('surum')).lower() else ''} · {e(k.get('tarih') or '')}</small></h2><ul>")
        satir.extend(dosya_li(k["id"], x) for x in k["dosyalar"])
        satir.append("</ul>")
        if NOT_INDIR.get(k["tur"]):
            satir.append(f"<p><small>{NOT_INDIR[k['tur']]}</small></p>")
    zl = paket.zim_listesi()
    if zl:
        satir.append("<h2 id=kiwix>📚 Kiwix içerikleri <small>çevrimdışı Vikipedi ve rehberler</small></h2><ul>"
                     + "".join(f"<li><a href='/zim/{e(x['ad'])}'>{e(_zim_ad(x['ad']))}</a> <small>{x['boyut'] / 1048576:.0f} MB · {e(x['tarih'])}</small></li>" for x in zl)
                     + "</ul><p><small>Önce Kiwix uygulamasını kur (yukarıda). Dosyayı indir → Kiwix → ☰ → Dosya seç / Yerel kütüphane → dosyayı seç. "
                       "Büyük dosyalar; sadece Wi-Fi'de indir. Tarayıcıdan okumak için: <a href='https://wiki.afo'>wiki.afo</a></small></p>")
    govde = "".join(satir) or "<p>Henüz paket yok.</p>"
    r = ["<h1 id=linux>🐧 Linux kurulum</h1>"]
    for tur, x in REHBER:
        if tur == "h":
            r.append(f"<h2>{e(x)}</h2>")
        elif tur == "p":
            r.append(f"<p>{e(x)}</p>")
        elif tur == "k":
            r.append(f"<pre class=k><code>{e(x)}</code><button>Kopyala</button></pre>")
        elif tur == "blok":
            r.append(f"<pre class=k><code>{e(chr(10).join(x))}</code><button>Kopyala</button></pre>")
        elif tur == "dosya":
            fs = [f for f in st.get(x, {}).get("dosyalar", []) if x != "meshchat" or f["ad"].lower().endswith(".appimage")]
            r.append("<ul>" + "".join(dosya_li(x, f) for f in fs) + "</ul>" if fs else "<p><small>(dosya henüz inmedi)</small></p>")
    rehber = "".join(r)
    return Response(f"""<!doctype html><html lang=tr><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Afo Node · Paketler</title><style>body{{font:15px system-ui;background:#0b0f0b;color:#ddd;max-width:720px;margin:auto;padding:16px}}
h1{{color:#3f3;font-size:20px;margin-top:28px}}h2{{font-size:16px;margin:22px 0 6px}}small{{color:#888;font-weight:400}}a{{color:#6cf;word-break:break-all}}li{{margin:6px 0}}
pre.k{{position:relative;background:#111a11;border:1px solid #243;border-radius:8px;padding:10px 70px 10px 10px;overflow-x:auto;margin:8px 0}}
pre.k code{{font:13px ui-monospace,monospace;color:#7f7}}pre.k button{{position:absolute;top:6px;right:6px;background:#1d3;color:#000;border:0;border-radius:6px;padding:4px 8px;font-size:12px}}</style>
<p><a href="/">← Ana sayfa</a></p><h1>📦 Afo Node · Paketler</h1><p><small>İnternet olmasa da buradan indirilebilir. <a href="#linux">Linux kurulum rehberi ↓</a> · 📚 Çevrimdışı Vikipedi ve sağlık rehberleri: <a href="https://wiki.afo">wiki.afo</a></small></p>{govde}{rehber}
<script>document.querySelectorAll("pre.k button").forEach(b=>b.onclick=()=>{{const t=b.previousElementSibling.textContent;
(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>b.textContent="✓",()=>{{const a=document.createElement("textarea");a.value=t;document.body.append(a);a.select();document.execCommand("copy");a.remove();b.textContent="✓"}})}})</script>""",
                    mimetype="text/html")


paket.arkaplan(lambda: ayarlar().get("paket_aralik", 24))

import saglik
saglik.baslat()     # 5 dk'da bir: internet sayfalarının kaynakları açılıyor mu
import uyarilar
uyarilar.baslat()   # Uyarılar sayfası: hava uyarısı, yangın, duyurular, salgın bildirimleri


# ---------------- arayüz ----------------

@app.get("/admin")
@app.get("/admin/")
def yonetim_paneli():
    return send_from_directory(os.path.join(BURADA, "static"), "index.html")


@app.get("/static/<path:f>")
def statik(f):
    return send_from_directory(os.path.join(BURADA, "static"), f)


# ---------------- site (girişsiz) ----------------
import site_web, uyari_web
_defter_ip = {}


def html(h, kod=200):
    return Response(h, status=kod, mimetype="text/html", headers={
        "Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"})


@app.route("/", methods=["GET", "POST"], defaults={"yol": "index"})
@app.route("/<path:yol>", methods=["GET", "POST"])
def site(yol):
    a, yol = ayarlar(), yol.strip("/")
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "")
    if request.method == "POST":
        if yol != a.get("defter_yol", "defter"):
            abort(405)
        son = [z for z in _defter_ip.get(ip, []) if time.time() - z < 600]
        if len(son) >= 5:
            return html(site_web.kabuk(a, yol, "Biraz bekle", "<h1>Biraz bekle</h1><p>Kısa sürede çok not yazıldı, 10 dakika sonra yeniden dene.</p>"), 429)
        _defter_ip[ip] = son + [time.time()]
    if yol == "uyari":
        return html(site_web.kabuk(a, yol, "Uyarılar", site_web.acil(a) + uyari_web.govde(uyarilar.oku()), uyari_web.CSS, yenile=600))
    return html(*site_web.goster(yol, a, dizin(), site_web.ortam(request.args, request.form, ip)))


ilk_kurulum()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
