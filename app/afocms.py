#!/usr/bin/env python3
# Afo CMS - NomadNet sayfa oluşturucu (sadece standart kütüphane)
# Bu dosya panel tarafından storage/cms/ içine kopyalanır, elle düzenleme.
import os, sys, json, time, re, subprocess, textwrap

CMS = os.path.dirname(os.path.realpath(__file__))
STORAGE = os.path.dirname(CMS)
PAGES = os.path.join(STORAGE, "pages")
SAYAC = os.path.join(STORAGE, "sayac.txt")
DEFTER = os.path.join(STORAGE, "defter.json")
SAGLIK = os.path.join(STORAGE, "cache", "saglik.json")
ONB = os.path.join(CMS, "onbellek")
ONIZLE = bool(os.environ.get("AFOCMS_ONIZLE"))
WEB = bool(os.environ.get("AFO_WEB"))      # rns.afo sitesi için çalışıyor (site_web.py HTML'e çevirir)
NODE = "d4cde9e8844ceae524abfd1fe389c69c"
CANLI_DK = 60            # otomatik yenileme aralığı varsayılanı (dk); panel: canli_dk
YUVA, YUVA_SAYI = "hb", 30   # pages/hb/01..30.mu: haberler (otomatik yenilemede link alanı iletilmediği için adresle)
UYUVA, UYUVA_SAYI = "us", 20  # pages/us/01..20.mu: Uyarılar sayfasındaki salgın bildirimleri
IC = "ic"                # pages/ic/<sayfa>.mu → aynı sayfanın "iç" (yenilenen bölüm) hâli
_aktif = {"rel": "", "ic": False, "kip": ""}
NB = "\u00a0"


def genislik(s):
    import unicodedata
    n = 0
    for ch in str(s):
        o = ord(ch)
        if o in (0xFE0F, 0x200D) or unicodedata.combining(ch):
            continue
        n += 2 if (unicodedata.east_asian_width(ch) in ("W", "F") or o >= 0x1F000) else 1
    return n


def doldur(s, w):
    return s + NB * max(0, w - genislik(s))


def buyuk(s):
    return str(s).replace("i", "İ").replace("ı", "I").upper()

AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
         "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]

TEMALAR = {
    "yesil":    {"v": "0f0", "s": "080", "b": "fb0", "y": "ddd", "z": "666"},
    "amber":    {"v": "fb0", "s": "a60", "b": "0df", "y": "ddd", "z": "666"},
    "teletext": {"v": "0ff", "s": "088", "b": "ff0", "y": "fff", "z": "777"},
    "mavi":     {"v": "5af", "s": "37a", "b": "fd4", "y": "ddd", "z": "667"},
    "mor":      {"v": "c8f", "s": "86b", "b": "0fd", "y": "ddd", "z": "666"},
    "kirmizi":  {"v": "f66", "s": "a33", "b": "fc6", "y": "ddd", "z": "666"},
    "beyaz":    {"v": "fff", "s": "999", "b": "fb0", "y": "eee", "z": "777"},
}
SEVIYE = {"bilgi": ("06a", "fff"), "uyari": ("f80", "000"), "acil": ("d00", "fff")}
YAZI = {"bilgi": "6bf", "uyari": "fb4", "acil": "f66"}

VARSAYILAN = {
    "baslik": "AFO NODE BBS",
    "alt_baslik": "Karahallı · LoRa 869.525",
    "frekans": "869.525 MHz",
    "tema": "yesil",
    "genislik": 38,
    "son_yazi": 3,
    "menu_aralik": True,
    "durum_goster": True,
    "ust_metin": "",
    "alt_metin": "",
    "yazilar_yol": "yazilar",
    "defter_yol": "defter",
    "paket_aralik": 24,
    "paket_izin_saat": 3,
    "defter_limit": 100,
    "defter_aralik": 30,
    "yonetim_yol": "yonetim",
    "acil": {"aktif": False, "seviye": "acil", "metin": "", "zaman": 0, "her_sayfa": True},
    "menu": [],
}


def oku(yol, vars_=None):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return vars_


def yaz_json(yol, veri):
    tmp = yol + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    os.replace(tmp, yol)


def ayarlar():
    a = dict(VARSAYILAN)
    kayit = oku(os.path.join(CMS, "site.json"), {}) or {}
    if "arsiv_yol" in kayit:
        kayit.setdefault("yazilar_yol", kayit.pop("arsiv_yol"))
    a.update(kayit)
    if WEB:
        a.update(genislik=4000, canli_varsayilan=False)     # satırı tarayıcı böler; yenileme bölümü yok
    return a


def dizin():
    return oku(os.path.join(CMS, "dizin.json"), []) or []


def icerik(id_):
    return oku(os.path.join(CMS, "icerik", id_ + ".json"), {}) or {}


def buyuk_bas(s):
    """Menü öğesi: her kelimenin ilk harfi büyük (Türkçe i→İ, ı→I); gerisine dokunulmaz (LoRa kalır)."""
    def bas(k):
        if not k:
            return k
        c = k[0]
        return ({"i": "İ", "ı": "I"}.get(c) or c.upper()) + k[1:]
    return " ".join(bas(k) for k in str(s).split(" "))


def etiket(s):
    # link etiketinde ] ve ` olmamalı (Columba linki keser)
    return str(s).replace("]", ")").replace("[", "(").replace("`", "'")


def tarih_ac(s):
    try:
        return time.strptime(s[:16], "%Y-%m-%dT%H:%M")
    except Exception:
        return time.localtime()


def tarih_uzun(s):
    t = tarih_ac(s)
    return f"{t.tm_mday} {AYLAR[t.tm_mon]} {t.tm_year}, {GUNLER[t.tm_wday]}"


def tarih_kisa(s):
    t = tarih_ac(s)
    return f"{t.tm_mday:02d}.{t.tm_mon:02d}"


def sar_govde(metin, W):
    """Columba uzun satırları kaydırmıyor; düz metin satırlarını W'ye sarar.
    Link/form içeren, başlık/ayraç/yorum satırlarına ve `= bloklarına dokunmaz."""
    out, lit = [], False
    for l in metin.split("\n"):
        if l.strip() == "`=":
            lit = not lit; out.append(l); continue
        if lit or len(l) <= W or l[:1] in (">", "-", "#") or "`[" in l or "`<" in l or "`(" in l:
            out.append(l); continue
        out.extend(textwrap.wrap(l, W, break_long_words=False, break_on_hyphens=False) or [""])
    return "\n".join(out)


def link(yol):
    return f":/page/{yol}.mu"


CIZGI = 28  # Columba micron ayraç çizgisini (-) çizmiyor; ortalı sabit çizgi


def acil_bitis(ac):
    """Yayının bitiş anı (epoch); 0 = süresiz (varsayılan: elle kaldırılana kadar kalır)."""
    return int(ac.get("bitis") or 0)


def acil_acik(ac):
    if not ac or not ac.get("aktif") or not ac.get("metin"):
        return False
    b = acil_bitis(ac)
    return b == 0 or time.time() < b


def acil_saat(v):
    """Formdan gelen süre: saat (en çok 30 gün); boş, 0 ya da bozuksa süresiz."""
    try:
        return max(0, min(720, int(str(v).strip())))
    except Exception:
        return 0


def onbellek(c):
    """Acil yayının ilk 24 saatinde telefon önbelleğini kısalt: bant her sayfada hemen görünsün.
    Sonra normale döner (süresiz yayın LoRa'yı boşuna meşgul etmesin)."""
    ac = ayarlar().get("acil") or {}
    if acil_acik(ac) and ac.get("her_sayfa", True) and time.time() - (ac.get("zaman") or 0) < 86400:
        return min(int(c), 60)
    return int(c)


def link_araligi(satirlar):
    """Art arda iki link satırı arasına boş satır koyar (telefonda dokunması kolay olsun)."""
    if WEB:
        return satirlar
    out, onceki = [], False
    for l in satirlar:
        lnk = "`[" in l
        if lnk and onceki:
            out.append("")
        out.append(l)
        if l.strip() in ("`a", "`c", "`r", "`l"):
            continue
        onceki = lnk
    return out


def cizgi_satiri(t):
    if WEB:
        return "-"
    return f"`c`F{t['s']}" + "─" * CIZGI + "`f"


def baslik_satirlari(t, sol, sag="", alt=""):
    """Eski betik sayfalar (lib/afo.py) da bunu kullanır."""
    if WEB:
        return [f"\x01{sol}\x01{alt}"]
    out = [cizgi_satiri(t), f"`c`F{t['v']}`!{sol}`!`f" + (f" `F{t['s']}{sag}`f" if sag else "")]
    if alt:
        out.append(f"`c`F{t['s']}{alt}`f")
    out += [cizgi_satiri(t), "`a"]
    return out


IKONLAR = {"yazilar": "📝", "hava": "🌤️", "piyasa": "💱", "deprem": "🌍", "haber": "📰", "defter": "✍️",
           "sinyal": "📶", "ag": "📻", "lora": "📻", "hakkinda": "ℹ️", "yonetim": "🔐", "acil": "🚨",
           "ilce": "🏞️", "harita": "🗺️", "paket": "📦", "oku": "📖", "kurulum": "🐧", "uyari": "⚠️"}


def ikon(m):
    """Menü öğesinin ikonu: etiket zaten emojiyle başlıyorsa yok; yoksa sayfa adına göre."""
    et = str(m.get("etiket", ""))
    if et[:1] and genislik(et[:1]) == 2:
        return ""
    ad = str(m.get("hedef", "")).split("/")[-1].replace(".mu", "")
    a = ayarlar()
    if ad == a.get("yazilar_yol"):
        return IKONLAR["yazilar"]
    if ad == a.get("defter_yol"):
        return IKONLAR["defter"]
    return IKONLAR.get(ad) or IKONLAR.get(ad.split("-")[0]) or "▸"


def tema():
    return TEMALAR.get(ayarlar().get("tema"), TEMALAR["yesil"])


KIPLER = {"ic": "AFO_IC", "canli": "AFO_CANLI", "duz": "AFO_DUZ"}
# ic/    : yenilenen bölümün içi (partial)        canli/ : yenileme açık (bölümü çağıran dış sayfa)
# duz/   : yenileme kapalı (varsayılan açıkken)    Columba partial içindeki link alanlarını (`x=1) iletmediği için
#          durum alanla değil adresle taşınır.
KIP_SABLON = """#!/usr/bin/env python3
# afocms-ic (Afo CMS: otomatik yenileme yönlendiricisi, elle düzenleme)
import os, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), {hedef!r})
os.environ[{env!r}] = "1"
os.execv(sys.executable, [sys.executable, p] + sys.argv[1:])
"""


def ic_yaz(rel, pages=None, kip=IC):
    """pages/<kip>/<rel> yönlendiricisini yazar (yoksa ya da eskiyse)."""
    pages = pages or PAGES
    hedef = os.path.join(pages, kip, rel)
    icerik = KIP_SABLON.format(hedef=os.path.relpath(os.path.join(pages, rel), os.path.dirname(hedef)), env=KIPLER[kip])
    try:
        with open(hedef, encoding="utf-8") as f:
            if f.read() == icerik:
                return True
    except OSError:
        pass
    try:
        os.makedirs(os.path.dirname(hedef), exist_ok=True)
        with open(hedef + ".tmp", "w", encoding="utf-8") as f:
            f.write(icerik)
        os.chmod(hedef + ".tmp", 0o755)
        os.replace(hedef + ".tmp", hedef)
        return True
    except OSError:
        return False


def kip_sil(rel, pages=None):
    for k in KIPLER:
        try:
            os.remove(os.path.join(pages or PAGES, k, rel))
        except OSError:
            pass


YUVA_SABLON = """#!/usr/bin/env python3
# afocms-ic (Afo CMS: haber sayfası, elle düzenleme)
import os, sys
p = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "oku.mu")
os.environ["{env}"] = "{n}"
os.execv(sys.executable, [sys.executable, p] + sys.argv[1:])
"""


def yuva_kur(pages=None):
    """pages/hb/01.mu … 30.mu ve us/01.mu … 20.mu: listedeki yuva numarasını oku.mu'ya iletir."""
    for klasor, sayi, env in ((YUVA, YUVA_SAYI, "AFO_HABER"), (UYUVA, UYUVA_SAYI, "AFO_UYARI")):
        kok = os.path.join(pages or PAGES, klasor)
        os.makedirs(kok, exist_ok=True)
        for n in range(1, sayi + 1):
            p = os.path.join(kok, f"{n:02d}.mu")
            icerik = YUVA_SABLON.format(n=n, env=env)
            if oku_metin(p) != icerik:
                with open(p + ".tmp", "w", encoding="utf-8") as f:
                    f.write(icerik)
                os.chmod(p + ".tmp", 0o755)
                os.replace(p + ".tmp", p)


def oku_metin(p):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def ic_kur(pages=None):
    """Çalıştırılabilir her .mu için ic/, canli/, duz/ karşılıkları; hedefi kalmayanları siler."""
    pages = pages or PAGES
    kokler = {os.path.join(pages, k) for k in KIPLER}
    var = set()
    for kok, dirs, files in os.walk(pages):
        dirs[:] = [d for d in dirs if not d.startswith(".") and os.path.join(kok, d) not in kokler]
        for f in files:
            p = os.path.join(kok, f)
            if f.endswith(".mu") and os.access(p, os.X_OK):
                rel = os.path.relpath(p, pages)
                var.add(rel)
                for k in KIPLER:
                    ic_yaz(rel, pages, k)
    for kk in kokler:
        for kok, _, files in os.walk(kk):
            for f in files:
                rel = os.path.relpath(os.path.join(kok, f), kk)
                if rel not in var:
                    try:
                        os.remove(os.path.join(kok, f))
                    except OSError:
                        pass


def canli_haric(rel, a=None):
    a = a or ayarlar()
    y = rel[:-3] if rel.endswith(".mu") else rel
    return y in {a.get("yonetim_yol", "yonetim"), a.get("defter_yol", "defter"), "paket", "kurulum", "oku"} \
        or y.startswith((YUVA + "/", UYUVA + "/"))


_LINK_RX = re.compile(r"(`\[[^`\]]*`(?:" + NODE + r")?:/page/)([^`\]]+\.mu)\]")


def _link_kip(satir, kip, a):
    """Bu node'un alan içermeyen sayfa linklerini <kip>/ adresine çevirir (hariç sayfalar da: durum taşınsın)."""
    def f(m):
        rel = m.group(2)
        if rel.split("/", 1)[0] in KIPLER:
            return m.group(0)
        return f"{m.group(1)}{kip}/{rel}]"
    return _LINK_RX.sub(f, satir)


_ETIKET_RX = re.compile(r"`\[([^`\]]*)`([^`\]]*)(?:`[^\]]*)?\]")
_BICIM_RX = re.compile(r"`[FB][0-9a-fA-F]{3}|`[fb!*_=clra]|``")


def _gorunen(satir):
    t = _ETIKET_RX.sub(lambda m: m.group(1) or m.group(2), satir)
    return _BICIM_RX.sub("", t)


def _hizala(satirlar, ekran):
    """Columba partial içinde `c/`r uygulamıyor → hizayı NB boşlukla verir."""
    out, hiza = [], "l"
    for x in satirlar:
        if x.startswith("#"):
            out.append(x)
            continue
        while len(x) >= 2 and x[0] == "`" and x[1] in "clra":
            hiza = "l" if x[1] in "la" else x[1]
            x = x[2:]
        if hiza != "l" and x.strip():
            w = genislik(_gorunen(x))
            bos = max(0, ekran - w) // (2 if hiza == "c" else 1)
            x = NB * bos + x
        out.append(x)
    return out


def _cikti_cevir(kip, a, hizala):
    """Sayfa çıktısını tamponla; bitince linkleri <kip>/ yap (ve gerekirse NB ile hizala)."""
    import io, atexit
    gercek = sys.stdout
    tampon = io.StringIO()
    sys.stdout = tampon

    bitti = []

    def bitir():
        if bitti:
            return
        bitti.append(1)
        try:
            gercek.reconfigure(encoding="utf-8")
        except Exception:
            pass
        satirlar = tampon.getvalue().split("\n")
        if hizala:
            try:
                ekran = int(a.get("ekran_genislik") or 50)
            except Exception:
                ekran = 50
            satirlar = _hizala(satirlar, ekran)
        gercek.write("\n".join(_link_kip(x, kip, a) for x in satirlar))
        gercek.flush()
    atexit.register(bitir)
    tampon.reconfigure = lambda **k: None
    gercek_exit = os._exit

    def _exit(kod=0):       # os._exit atexit'i çalıştırmaz (paket.mu kullanıyor)
        try:
            bitir()
        finally:
            gercek_exit(kod)
    os._exit = _exit


def canli_sarmal(dosya):
    """Sayfa başında çağrılır. Yenileme açıksa sayfa, canli_dk'da bir kendini yenileyen
    bölüm (partial, ic/ adresi) olarak verilir ve betik biter."""
    try:
        rel = os.path.relpath(os.path.realpath(dosya), os.path.realpath(PAGES)).replace(os.sep, "/")
    except ValueError:
        return
    kip = next((k for k, e in KIPLER.items() if os.environ.get(e)), "")
    _aktif["rel"], _aktif["kip"], _aktif["ic"] = rel, kip, kip == IC
    if rel.startswith("..") or rel.split("/", 1)[0] in KIPLER:
        return
    a = ayarlar()
    if not a.get("canli_ozellik", True):
        return
    if canli_haric(rel, a):
        # bu sayfa yenilenmez ama durum taşınır: linkleri aynı kipte kalsın
        if kip in ("canli", "duz"):
            _cikti_cevir(kip, a, hizala=False)
        return
    if kip == IC:
        _cikti_cevir("canli", a, hizala=True)
        return
    varsayilan = bool(a.get("canli_varsayilan", False))
    if kip == "canli" or (kip == "" and varsayilan and os.environ.get("var_canli") != "0"):
        if not ic_yaz(rel):
            return
        sys.stdout.reconfigure(encoding="utf-8")
        print("#!c=0")
        print(f"`{{{NODE}:/page/{IC}/{rel}`{int(a.get('canli_dk') or CANLI_DK) * 60}}}")
        sys.exit(0)
    if kip == "duz" and varsayilan:
        _cikti_cevir("duz", a, hizala=False)


class Sayfa:
    def __init__(self, a):
        self.a = a
        self.t = TEMALAR.get(a.get("tema"), TEMALAR["yesil"])
        self.W = int(a.get("genislik") or 38)
        self.satirlar = []

    def p(self, s=""):
        self.satirlar.append(s)

    def bas(self):
        sys.stdout.reconfigure(encoding="utf-8")
        print("\n".join(link_araligi(self.satirlar)))

    def kutu(self, sol, sag="", alt=""):
        for x in baslik_satirlari(self.t, sol, sag, alt):
            self.p(x)

    def acil(self, ana=False):
        ac = self.a.get("acil") or {}
        if not acil_acik(ac):
            return
        if not ana and not ac.get("her_sayfa", True):
            return
        bg, fg = SEVIYE.get(ac.get("seviye"), SEVIYE["acil"])
        ad = {"bilgi": "DUYURU", "uyari": "UYARI", "acil": "ACİL DUYURU"}.get(ac.get("seviye"), "DUYURU")
        zaman = ""
        if ac.get("zaman"):
            zt = time.localtime(ac["zaman"])
            zaman = f" · {zt.tm_mday:02d}.{zt.tm_mon:02d} {zt.tm_hour:02d}:{zt.tm_min:02d}"
        yc = YAZI.get(ac.get("seviye"), YAZI["acil"])
        self.p("")
        ik = {"bilgi": "📢", "uyari": "⚠️", "acil": "🚨"}.get(ac.get("seviye"), "📢")
        self.p(f"`c`B{bg}`F{fg}`! {ik} {ad}{zaman} `!`b`f")
        for par in str(ac["metin"]).replace("`", "'").splitlines():
            for s in (textwrap.wrap(par, self.W - 2) or [""]):
                self.p(f"`F{yc}{s}`f")
        self.p("`a")

    def ust(self, kucuk=None):
        a = self.a
        if kucuk is None:
            self.kutu(a["baslik"], time.strftime("%d.%m %H:%M"), a.get("alt_baslik", ""))
        else:
            self.kutu(buyuk(kucuk), time.strftime("%H:%M"))

    def gezinme(self):
        """Sayfa altı yatay menü: Ana sayfa + menüdeki tüm sayfalar, ortalı, satır uzunluğuna göre bölünür.
        Emoji yok (satır ortasında hizayı bozar); etiket emojiyle başlıyorsa atılır."""
        ogeler = [("Ana Sayfa", ":/page/index.mu")]
        for m in (self.a.get("menu") or []):
            if not sayfa_acik(m.get("hedef", "")):
                continue
            et = str(m.get("etiket", "?")).strip()
            while et and (genislik(et[0]) == 2 or et[0] in "\ufe0f\u200d"):
                et = et[1:]
            ogeler.append((buyuk_bas(et.strip() or "?"), m.get("hedef", ":/page/index.mu")))
        satirlar, sat, w = [], [], 0
        for et, h in ogeler:
            g = genislik(et)
            if sat and w + 3 + g > self.W:
                satirlar.append(sat)
                sat, w = [], 0
            w += g + (3 if sat else 0)
            sat.append((et, h))
        if sat:
            satirlar.append(sat)
        ayr = f"`F{self.t['s']}{NB}·{NB}`f"
        for i, sat in enumerate(satirlar):
            if i:
                self.p("")
            self.p("`c" + ayr.join(f"`F{self.t['v']}`[{etiket(et)}`{h}]`f" for et, h in sat))

    def yenileme_dugmesi(self):
        rel = _aktif["rel"]
        if not rel or rel.startswith("..") or rel.split("/", 1)[0] in KIPLER or canli_haric(rel, self.a) \
                or not self.a.get("canli_ozellik", True):
            return
        if _aktif["ic"]:
            dk = int(self.a.get("canli_dk") or CANLI_DK)
            sure = f"{dk // 60} saatte bir" if dk % 60 == 0 and dk >= 60 else f"{dk} dakikada bir"
            sure = "saatte bir" if dk == 60 else sure
            self.p(f"`c`F{self.t['s']}Otomatik yenileme açık · {sure}`f")
            self.p("")
            self.p(f"`c`F{self.t['v']}`[Otomatik Yenilemeyi Kapat`:/page/duz/{rel}]`f")
        else:
            self.p(f"`c`F{self.t['v']}`[Otomatik Yenilemeyi Aç (Columba)`:/page/canli/{rel}]`f")
        self.p("")

    def alt(self, geri=True):
        sk, v = self.t["s"], self.t["v"]
        if WEB:                 # menü ve alt bilgi sitenin kendisinde
            if self.a.get("alt_metin"):
                self.p("-")
                self.p("`a" + self.a["alt_metin"])
            return
        self.p("")
        self.p(cizgi_satiri(self.t))
        self.p("")
        if geri:
            self.gezinme()
            self.p("")
        self.yenileme_dugmesi()
        if self.a.get("alt_metin"):
            self.p("`a" + sar_govde(self.a["alt_metin"], self.W))
            self.p("``")
            self.p("<")
        elif self.a.get("alt_baslik"):
            self.p(f"`c`F{sk}{self.a['baslik']} · {self.a['alt_baslik']}`f")
        self.p("`a")


# ---------------- durum ----------------

def guc_durum():
    """('Şebeke · %97' | 'Pil · %64', pilde_mi) — pil yoksa (None, False)."""
    kok = "/sys/class/power_supply"
    try:
        adlar = os.listdir(kok)
    except Exception:
        return None, False
    yuzde, ac = None, None
    for n in adlar:
        try:
            tip = open(os.path.join(kok, n, "type")).read().strip()
            if tip == "Battery" and yuzde is None:
                yuzde = int(open(os.path.join(kok, n, "capacity")).read().strip())
            elif tip == "Mains":
                ac = open(os.path.join(kok, n, "online")).read().strip() == "1"
        except Exception:
            pass
    if yuzde is None:
        return None, False
    pilde = ac is False
    return (f"Pil · %{yuzde}" if pilde else f"Şebeke · %{yuzde}"), pilde


def lora_durum():
    os.makedirs(ONB, exist_ok=True)
    f = os.path.join(ONB, "lora.json")
    d = oku(f, {})
    if WEB:                     # panel konteynerinde rnstatus yok: node'un son ölçümü, 1 saatten eskiyse yazılmaz
        return d.get("s") if time.time() - d.get("z", 0) < 3600 else None
    if d and (ONIZLE or time.time() - d.get("z", 0) < 60):
        return d.get("s", "?")
    if ONIZLE:
        return "?"
    s = "?"
    try:
        out = subprocess.run(["rnstatus"], capture_output=True, text=True, timeout=6).stdout
        on = False
        for l in out.splitlines():
            if "RNodeInterface" in l:
                on = True
            elif on and "Status" in l:
                s = "ONLINE" if "Up" in l else "OFFLINE"
                break
    except Exception:
        pass
    try:
        yaz_json(f, {"s": s, "z": time.time()})
    except Exception:
        pass
    return s


def internet_durum():
    d = oku(SAGLIK)
    if not isinstance(d, dict):
        return "?"
    try:
        z = d.get("z") or os.path.getmtime(SAGLIK)
    except OSError:
        z = 0
    vals = [v for k, v in d.items() if k != "z" and isinstance(v, bool)]
    if not vals or time.time() - z > 1200:      # kontrol betiği durmuş → bilinmiyor
        return "?"
    return "ONLINE" if any(vals) else "OFFLINE"


IZLENEN = ("hava", "piyasa", "deprem", "haber")


def sayfa_acik(hedef):
    """İnternete bağlı sayfanın verisi şu an çekilebiliyor mu (cache/saglik.json)."""
    ad = str(hedef).split("/")[-1].replace(".mu", "")
    if ad not in IZLENEN:
        return True
    d = oku(SAGLIK)
    if not isinstance(d, dict) or time.time() - d.get("z", 0) > 1200:
        return True
    return d.get(ad, True)


def sayac_artir():
    if ONIZLE:
        try:
            return int(open(SAYAC).read().strip() or 0)
        except Exception:
            return 0
    try:
        n = int(open(SAYAC).read().strip() or 0) + 1
    except Exception:
        n = 1
    try:
        with open(SAYAC, "w") as f:
            f.write(str(n))
    except Exception:
        pass
    return n


# ---------------- sayfalar ----------------

def yayinda(d):
    return [x for x in d if x.get("durum") == "yayinda"]


def yazilar(d):
    y = [x for x in yayinda(d) if x.get("tur") == "yazi"]
    y.sort(key=lambda x: x.get("tarih", ""), reverse=True)
    return y


def ana_sayfa(a, d):
    s = Sayfa(a)
    s.p("#!c=0")
    s.ust()
    s.acil(ana=True)
    v, sk, b = s.t["v"], s.t["s"], s.t["b"]
    if a.get("durum_goster", True):
        s.p("")
        for ik, ad, deg in (("📡", "LoRa", lora_durum()), ("🌐", "İnternet", internet_durum()),
                            ("📻", "Frekans", a.get("frekans", "")), ("👣", "Ziyaret", f"#{sayac_artir()}")):
            if deg is None:
                continue
            renk = v if deg not in ("OFFLINE", "?") else "f80"
            nokta = "🟢" if deg == "ONLINE" else ("🔴" if deg == "OFFLINE" else "")
            s.p(f"{ik} `F{sk}{ad}{NB * (9 - len(ad))}`f `F{renk}{deg}`f {nokta}".rstrip())
            if ad == "İnternet":
                kapali = [buyuk_bas(str(m.get("etiket", "?")).strip()) for m in (a.get("menu") or [])
                          if not sayfa_acik(m.get("hedef", ""))]
                if kapali:
                    satir, sat = [], "Kapalı: " + kapali[0]
                    for k in kapali[1:]:
                        if genislik(sat + " · " + k) > s.W - 5:
                            satir.append(sat); sat = k
                        else:
                            sat += " · " + k
                    satir.append(sat)
                    for i, sat in enumerate(satir):
                        s.p(f"{NB * 3}`Ff80{'✕ ' if i == 0 else NB * 2}{sat.replace(' ', NB)}`f")
        g, pilde = guc_durum()
        if g:
            s.p(f"{'🔋' if pilde else '🔌'} `F{sk}Güç{NB * 6}`f `F{'f80' if pilde else v}{g}`f")
    if a.get("ust_metin"):
        s.p("")
        s.p(sar_govde(a["ust_metin"], s.W))
        s.p("``")
        s.p("<")
    son = yazilar(d)[: int(a.get("son_yazi") or 0)]
    if son:
        s.p("")
        s.p(f"`F{b}`!📝 SON YAZILAR`!`f")
        s.p("")
        for x in son:
            s.p(f"`F{sk}{tarih_kisa(x['tarih'])}`f `F{v}`_`[{etiket(x['baslik'])}`{link(x['yol'])}]`_`f")
            if a.get("menu_aralik"):
                s.p("")
        s.p(f"`c`F{v}`[≡ Tüm Yazılar`{link(a.get('yazilar_yol', 'yazilar'))}]`f")
        s.p("`a")
    menu = a.get("menu") or []
    if menu and not WEB:
        s.p("")
        s.p(f"`F{b}`!🧭 MENÜ`!`f")
        s.p("")
        for i, m in enumerate(menu, 1):
            if not sayfa_acik(m.get("hedef", "")):
                continue    # internet servisi şu an yok → menüde gösterme (durumda "✕ Kapalı" yazar)
            s.p(f"{ikon(m)} `F{s.t['y']}`[{etiket(buyuk_bas(m.get('etiket', '?')))}`{m.get('hedef', ':/page/index.mu')}]`f")
            if a.get("menu_aralik"):
                s.p("")
    s.alt(geri=False)
    s.bas()


def icerik_sayfasi(a, d, x):
    s = Sayfa(a)
    c = x.get("onbellek")
    s.p(f"#!c={onbellek(int(c) if c not in (None, '') else 3600)}")
    kat = "Yazılar" if x.get("tur") == "yazi" else (x.get("yol", "").split("/")[0] if "/" in x.get("yol", "") else x["baslik"][:20])
    s.ust(kucuk=x["baslik"] if WEB else kat)
    s.acil()
    govde = icerik(x["id"]).get("govde", "")
    if not WEB:
        s.p("")
        s.p(f"`F{s.t['b']}`!{x['baslik']}`!`f")
    if x.get("tur") == "yazi":
        s.p(f"`F{s.t['z']}{tarih_uzun(x['tarih'])}`f")
    s.p("")
    s.p(sar_govde(govde.rstrip("\n"), s.W))
    s.p("``")
    s.p("<")
    s.p("`a")
    if x.get("tur") == "yazi":
        y = yazilar(d)
        ids = [k["id"] for k in y]
        if x["id"] in ids:
            i = ids.index(x["id"])
            s.p("")
            s.p(cizgi_satiri(s.t))
            s.p("`a")
            if i + 1 < len(y):
                s.p(f"`F{s.t['v']}`[« {etiket(y[i+1]['baslik'])}`{link(y[i+1]['yol'])}]`f")
            if i > 0:
                s.p(f"`r`F{s.t['v']}`[{etiket(y[i-1]['baslik'])} »`{link(y[i-1]['yol'])}]`f")
                s.p("`a")
            s.p(f"`c`F{s.t['v']}`[≡ Tüm Yazılar`{link(a.get('yazilar_yol', 'yazilar'))}]`f")
            s.p("`a")
    s.alt()
    s.bas()


def tasindi(a, x):
    s = Sayfa(a)
    s.p("#!c=0")
    s.ust(kucuk="Taşındı")
    s.p("")
    s.p("Bu sayfanın adresi değişti:")
    s.p("")
    s.p(f"`F{s.t['v']}`_`[» {etiket(x['baslik'])}`{link(x['yol'])}]`_`f")
    s.alt()
    s.bas()


def tum_yazilar(a, d):
    s = Sayfa(a)
    s.p(f"#!c={onbellek(300)}")
    s.ust(kucuk="Yazılar")
    s.acil()
    y = yazilar(d)
    try:
        sf = max(1, int(os.environ.get("var_s", "1")))
    except Exception:
        sf = 1
    N = 25
    parca = y[(sf - 1) * N: sf * N]
    s.p("")
    s.p(f"`F{s.t['b']}`!Yazılar`!`f `F{s.t['z']}({len(y)} yazı)`f")
    if not y:
        s.p("")
        s.p("Henüz yazı yok.")
    ay = None
    for x in parca:
        t = tarih_ac(x["tarih"])
        k = (t.tm_year, t.tm_mon)
        if k != ay:
            ay = k
            s.p("")
            s.p(f"`F{s.t['s']}`!{AYLAR[t.tm_mon]} {t.tm_year}`!`f")
        s.p(f" `F{s.t['z']}{t.tm_mday:02d}`f `F{s.t['v']}`[{etiket(x['baslik'])}`{link(x['yol'])}]`f")
        if a.get("menu_aralik"):
            s.p("")
    yol = link(a.get("yazilar_yol", "yazilar"))
    if sf > 1 or len(y) > sf * N:
        s.p("")
        if sf > 1:
            s.p(f"`[« Yeni`{yol}`s={sf-1}]")
        if len(y) > sf * N:
            s.p(f"`[Eski »`{yol}`s={sf+1}]")
    s.alt()
    s.bas()


def temiz(v, n):
    return " ".join(str(v).replace("`", "'").split())[:n]


def defter(a):
    s = Sayfa(a)
    s.p("#!c=0")
    s.ust(kucuk="Ziyaretçi defteri")
    s.acil()
    kayit = oku(DEFTER, [])
    if not isinstance(kayit, list):
        kayit = []
    isim = temiz(os.environ.get("field_isim", ""), 20) or "Anonim"
    mesaj = temiz(os.environ.get("field_mesaj", ""), 200)
    kim = os.environ.get("remote_identity") or os.environ.get("link_id") or ""
    durum = ""
    if mesaj and not ONIZLE:
        simdi = time.time()
        bekle = int(a.get("defter_aralik") or 0)
        if kayit and kayit[0].get("i") == isim and kayit[0].get("m") == mesaj:
            durum = "zaten"
        elif bekle and kim and any(k.get("k") == kim[:16] and simdi - k.get("z", 0) < bekle for k in kayit[:20]):
            durum = "bekle"
        else:
            kayit.insert(0, {"i": isim, "m": mesaj, "t": time.strftime("%d.%m %H:%M"),
                             "z": int(simdi), "k": kim[:16]})
            kayit = kayit[: int(a.get("defter_limit") or 100)]
            try:
                yaz_json(DEFTER, kayit)
                durum = "ok"
            except Exception:
                durum = "hata"
    v = s.t["v"]
    s.p("")
    if durum == "ok":
        s.p(f"`c`F{v}Notun kaydedildi, teşekkürler!`f")
        s.p("`a")
    elif durum == "bekle":
        s.p("`c`Ff80Biraz bekleyip tekrar dene.`f")
        s.p("`a")
    elif durum == "hata":
        s.p("`c`Ff00Kaydedilemedi.`f")
        s.p("`a")
    s.p(f"`F{s.t['b']}`!✍️ Not bırak`!`f")
    s.p("")
    s.p("İsim:")
    s.p("`B333`<20|isim`>`b")
    s.p("Mesaj:")
    s.p(f"`B333`<{s.W - 4}|mesaj`>`b")
    s.p("")
    s.p(f"`c`F{v}`[✎ Gönder`:/page/{a.get('defter_yol', 'defter')}.mu`isim|mesaj]`f")
    s.p("`a")
    s.p("")
    s.p(f"`F{s.t['b']}`!📖 Notlar ({len(kayit)})`!`f")
    if not kayit:
        s.p(f"`F{s.t['z']}Henüz not yok.`f")
    for k in kayit:
        s.p("")
        s.p(f"`F{v}`!{k.get('i', '?')}`!`f `F{s.t['z']}{k.get('t', '')}`f")
        for satir in textwrap.wrap(k.get("m", ""), s.W - 2):
            s.p("  " + satir)
    s.alt()
    s.bas()


# ---------------- yönetim (LoRa üzerinden) ----------------

YSIFRE = os.path.join(CMS, "yonetim-sifre.json")
TRK = str.maketrans("çğıöşüÇĞİÖŞÜâîûÂÎÛ", "cgiosuCGIOSUaiuAIU")
STUB = """#!/usr/bin/env python3
# afocms-stub (Afo CMS tarafindan yazildi, elle duzenleme)
import os,sys
d=os.path.dirname(os.path.realpath(__file__))
while not os.path.exists(os.path.join(d,"cms","afocms.py")):
    d=os.path.dirname(d)
sys.path.insert(0,os.path.join(d,"cms"))
import afocms
afocms.calistir(__file__)
"""


def slug(t):
    t = str(t).translate(TRK).lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t[:60]


def ysifre_dogru(sifre):
    import hashlib, hmac
    d = oku(YSIFRE)
    if not d or not d.get("ozet"):
        return False
    o = hashlib.pbkdf2_hmac("sha256", sifre.encode(), bytes.fromhex(d["tuz"]), 200_000).hex()
    return hmac.compare_digest(o, d["ozet"])


def oturum(kim, yeni=None):
    os.makedirs(ONB, exist_ok=True)
    f = os.path.join(ONB, "oturum.json")
    d = {k: v for k, v in (oku(f, {}) or {}).items() if v > time.time()}
    if yeni is True:
        d[kim] = time.time() + 1800
    elif yeni is False:
        d.pop(kim, None)
    if yeni is not None:
        yaz_json(f, d)
    if kim in d:
        d[kim] = time.time() + 1800      # her işlemde süre uzar
        yaz_json(f, d)
        return True
    return False


def hatali_giris(ekle=False):
    f = os.path.join(ONB, "yonetim-hata.json")
    d = oku(f, {}) or {}
    if time.time() - d.get("z", 0) > 600:
        d = {"n": 0, "z": time.time()}
    if ekle:
        d["n"] = d.get("n", 0) + 1
        d["z"] = time.time()
        yaz_json(f, d)
    return d.get("n", 0) >= 5


def hizli_yazi(a, baslik, metin):
    d = dizin()
    taban = slug(baslik) or "not"
    yol, i = f"blog/{taban}", 2
    while any(x.get("yol") == yol for x in d) or os.path.exists(os.path.join(PAGES, yol + ".mu")):
        yol, i = f"blog/{taban}-{i}", i + 1
    id_ = os.urandom(5).hex()
    os.makedirs(os.path.join(CMS, "icerik"), exist_ok=True)
    yaz_json(os.path.join(CMS, "icerik", id_ + ".json"), {"govde": metin})
    d.append({"id": id_, "tur": "yazi", "baslik": baslik, "yol": yol, "tarih": time.strftime("%Y-%m-%dT%H:%M"),
              "durum": "yayinda", "onbellek": None, "eski_yollar": [], "z": int(time.time()), "boyut": len(metin.encode())})
    yaz_json(os.path.join(CMS, "dizin.json"), d)
    p = os.path.join(PAGES, yol + ".mu")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(STUB)
    os.chmod(p, 0o755)
    for k in KIPLER:
        ic_yaz(yol + ".mu", PAGES, k)
    return yol


def _paket_izin():
    sys.path.insert(0, os.path.join(STORAGE, "lib"))
    import paket_izin
    return paket_izin


def paket_bolumu(s, a, ben):
    """Yönetim sayfasında: LoRa'dan da paket indirme izni (şifreli giriş + kimlik)."""
    v, b, z = s.t["v"], s.t["b"], s.t["z"]
    s.p(f"`F{b}`!📦 PAKET İNDİRME`!`f")
    rid = os.environ.get("remote_identity", "")
    try:
        izin = _paket_izin().oku().get(rid) if rid else None
    except Exception:
        izin = None
    if not rid:
        s.p(f"`F{z}İzin için parmak izi düğmesiyle kimliğini gönderip yenile.`f")
        s.p("")
        return
    if not (izin and izin.get("tur") == "yonetici"):
        saat = float(a.get("paket_izin_saat") or 3)
        s.p(f"`F{z}LoRa'dan da indirebilmek için {saat:g} saatlik izin al. Büyük dosya kanalı saatlerce meşgul eder.`f")
        s.p(f"`F{v}`[» İndirme izni al ({saat:g} sa)`{ben}`islem=paket_izin]`f")
        s.p("")
        return
    s.p(f"`F{v}İzin {time.strftime('%H:%M', time.localtime(izin['bitis']))}'e kadar açık.`f")
    durum_ = oku(os.path.join(CMS, "paketler.json"), {}) or {}
    kaynak = oku(os.path.join(CMS, "paket-kaynak.json"), []) or []
    ad = {k["id"]: k.get("ad", k["id"]) for k in kaynak}
    ad["linux"] = "Linux kurulum paketi"
    for id_ in ["linux"] + [k["id"] for k in kaynak if k.get("acik") and k.get("grup") != "linux"]:
        fs = (durum_.get("k", {}).get(id_) or {}).get("dosyalar") or []
        if not fs:
            continue
        s.p(f"`F{z}{ad.get(id_, id_)}`f")
        for x in fs:
            n = x["boyut"]
            sn = n / 300
            sure = f"~{round(sn / 60)} dk" if sn < 5400 else f"~{sn / 3600:.0f} sa"
            boy = f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, n // 1024)} KB"
            s.p(f"`F{v}`[⬇ {x['ad'][:s.W - 2].replace('`', '')}`:/file/paketler/{id_}/{x['ad']}]`f")
            s.p(f"`F{z}   {boy} · LoRa'da {sure}`f")
    s.p("")
    s.p(f"`Ff66`[» İzni kapat`{ben}`islem=paket_kapat]`f")
    s.p("")


def yonetim(a):
    s = Sayfa(a)
    s.p("#!c=0")
    s.ust(kucuk="Yönetim")
    E = os.environ.get
    kim = (E("remote_identity") or E("link_id") or "")[:32]
    islem = E("var_islem", "")
    ben = f":/page/{a.get('yonetim_yol', 'yonetim')}.mu"
    v, b, z = s.t["v"], s.t["b"], s.t["z"]
    mesaj = ""

    if not os.path.exists(YSIFRE):
        s.p("")
        s.p("Yönetim sayfası kapalı.")
        s.p(f"`F{z}Panelde Ayarlar → Node yönetim şifresi ile açılır.`f")
        s.alt(); return s.bas()

    girdi = kim and oturum(kim)
    if islem == "giris" and not ONIZLE:
        if hatali_giris():
            mesaj = "`Ff80Çok fazla hatalı deneme, 10 dk bekle.`f"
        elif kim and ysifre_dogru(E("field_sifre", "")):
            oturum(kim, True); girdi = True
        else:
            hatali_giris(True); mesaj = "`Ff66Şifre yanlış.`f"
    elif islem == "cikis" and kim:
        oturum(kim, False); girdi = False; mesaj = f"`F{v}Çıkış yapıldı.`f"

    if not girdi:
        s.p("")
        if mesaj:
            s.p(mesaj); s.p("")
        s.p("Şifre:")
        s.p("`B333`<!20|sifre`>`b")
        s.p("")
        s.p(f"`F{v}`[» Giriş`{ben}`sifre|islem=giris]`f")
        s.alt(); return s.bas()

    # --- işlemler ---
    if not ONIZLE:
        try:
            if islem == "acil":
                metin = " ".join(E("field_acil_metin", "").replace("`", "'").split())[:500]
                if metin:
                    st = ayarlar()
                    sev = E("var_seviye", "") or E("field_seviye", "") or (st.get("acil") or {}).get("seviye", "acil")
                    st["acil"] = {"aktif": True, "seviye": sev if sev in SEVIYE else "acil", "metin": metin,
                                  "her_sayfa": (st.get("acil") or {}).get("her_sayfa", True), "zaman": int(time.time())}
                    saat = acil_saat(E("field_acil_saat", ""))
                    st["acil"]["bitis"] = int(time.time()) + saat * 3600 if saat else 0
                    yaz_json(os.path.join(CMS, "site.json"), st); a = st; s.a = st
                    mesaj = f"`F{v}Acil yayın açıldı.`f"
                else:
                    mesaj = "`Ff80Metin boş.`f"
            elif islem == "acil_kapat":
                st = ayarlar(); ac = st.get("acil") or {}; ac["aktif"] = False; st["acil"] = ac
                yaz_json(os.path.join(CMS, "site.json"), st); a = st; s.a = st
                mesaj = f"`F{v}Acil yayın kaldırıldı.`f"
            elif islem == "yazi":
                bas = " ".join(E("field_y_baslik", "").replace("`", "'").split())[:80]
                met = E("field_y_metin", "").replace("`", "'").strip()[:2000]
                if bas and met:
                    yol = hizli_yazi(a, bas, met)
                    mesaj = f"`F{v}Yayında: /page/{yol}.mu (~1 dk)`f"
                else:
                    mesaj = "`Ff80Başlık ve metin gerekli.`f"
            elif islem == "ust":
                st = ayarlar(); st["ust_metin"] = E("field_ust_metin", "").replace("`", "'").strip()[:500]
                yaz_json(os.path.join(CMS, "site.json"), st); a = st; s.a = st
                mesaj = f"`F{v}Ana sayfa metni güncellendi.`f"
            elif islem == "sayac":
                with open(SAYAC, "w") as f:
                    f.write("0")
                mesaj = f"`F{v}Ziyaret sayacı sıfırlandı.`f"
            elif islem in ("paket_izin", "paket_kapat"):
                pi = _paket_izin()
                rid = E("remote_identity", "")
                if not rid:
                    mesaj = "`Ff80Önce parmak izi düğmesiyle kimliğini gönder.`f"
                elif islem == "paket_izin":
                    saat = float(a.get("paket_izin_saat") or 3)
                    pi.ver(rid, "yonetici", int(saat * 3600))
                    mesaj = f"`F{v}Paket indirme izni: {saat:g} saat.`f"
                else:
                    pi.al(rid)
                    mesaj = f"`F{v}Paket izni kapatıldı.`f"
            elif islem == "dsil":
                kayit = oku(DEFTER, []) or []
                i, t = int(E("var_i", "-1")), E("var_t", "")
                if 0 <= i < len(kayit) and kayit[i].get("t") == t:
                    kayit.pop(i); yaz_json(DEFTER, kayit); mesaj = f"`F{v}Not silindi.`f"
        except Exception as e:
            mesaj = f"`Ff66Hata: {type(e).__name__}`f"

    ac = a.get("acil") or {}
    s.p("")
    if mesaj:
        s.p(mesaj); s.p("")
    s.p(f"`F{b}`!🚨 ACİL YAYIN`!`f")
    acik = acil_acik(ac)
    s.p(f"Durum: `!{'AÇIK' if acik else 'kapalı'}`!")
    if acik:
        b_ = acil_bitis(ac)
        s.p(f"`F{z}" + (f"Bitiş: {time.strftime('%d.%m %H:%M', time.localtime(b_))}" if b_ else "Süresiz") + "`f")
        s.p(f"`F{z}{ac.get('metin', '')[:120]}`f")
    s.p("Metin:")
    s.p(f"`B333`<{s.W - 4}|acil_metin`>`b")
    s.p("Kaç saat kalsın (boş = süresiz):")
    s.p("`B333`<6|acil_saat`>`b")
    s.p("")
    for k, ad, renk in (("acil", "ACİL", "f66"), ("uyari", "UYARI", "fb4"), ("bilgi", "DUYURU", "6bf")):
        s.p(f"`F{renk}`[» {ad} olarak yayınla`{ben}`acil_metin|acil_saat|islem=acil|seviye={k}]`f")
        s.p("")
    if acik:
        s.p(f"`F{z}`[» Yayını kaldır`{ben}`islem=acil_kapat]`f")
    s.p("")
    s.p(f"`F{b}`!📝 HIZLI YAZI`!`f")
    s.p("Başlık:")
    s.p(f"`B333`<{s.W - 4}|y_baslik`>`b")
    s.p("Metin:")
    s.p(f"`B333`<{s.W - 4}|y_metin`>`b")
    s.p("")
    s.p(f"`F{v}`[» Günlüğe yayınla`{ben}`y_baslik|y_metin|islem=yazi]`f")
    s.p("")
    s.p(f"`F{b}`!🏠 ANA SAYFA`!`f")
    if a.get("ust_metin"):
        s.p(f"`F{z}Şu an: {a['ust_metin'][:80].replace('`', chr(39))}`f")
    s.p("Menü üstü metin:")
    s.p(f"`B333`<{s.W - 4}|ust_metin`>`b")
    s.p("")
    s.p(f"`F{v}`[» Metni kaydet`{ben}`ust_metin|islem=ust]`f")
    s.p(f"`F{z}(boş kaydedersen metin kalkar)`f")
    s.p("")
    try:
        n = int(open(SAYAC).read().strip() or 0)
    except Exception:
        n = 0
    s.p(f"Ziyaret sayacı: `!#{n}`!")
    s.p(f"`Ff66`[» Sayacı sıfırla`{ben}`islem=sayac]`f")
    s.p("")
    paket_bolumu(s, a, ben)
    kayit = oku(DEFTER, []) or []
    s.p(f"`F{b}`!📖 DEFTER (son 5)`!`f")
    for i, k in enumerate(kayit[:5]):
        s.p(f"`F{v}{k.get('i', '?')}`f `F{z}{k.get('t', '')}`f")
        s.p(f" {k.get('m', '')[:60]}")
        s.p(f"`Ff66`[sil`{ben}`islem=dsil|i={i}|t={k.get('t', '')}]`f")
    if not kayit:
        s.p(f"`F{z}Not yok.`f")
    s.p("")
    s.p(f"`F{z}`[Çıkış`{ben}`islem=cikis]`f")
    s.alt()
    s.bas()


def calistir(dosya):
    canli_sarmal(dosya)
    a = ayarlar()
    d = dizin()
    rel = os.path.relpath(os.path.realpath(dosya), os.path.realpath(PAGES))
    yol = rel[:-3] if rel.endswith(".mu") else rel
    yol = yol.replace(os.sep, "/")
    try:
        if yol == "index":
            return ana_sayfa(a, d)
        if yol == a.get("yazilar_yol", "yazilar"):
            return tum_yazilar(a, d)
        if yol == a.get("defter_yol", "defter"):
            return defter(a)
        if yol == a.get("yonetim_yol", "yonetim"):
            return yonetim(a)
        for x in d:
            if x.get("yol") == yol and x.get("durum") == "yayinda":
                return icerik_sayfasi(a, d, x)
        for x in d:
            if yol in (x.get("eski_yollar") or []) and x.get("durum") == "yayinda":
                return tasindi(a, x)
        s = Sayfa(a)
        s.p("#!c=0")
        s.ust(kucuk="Bulunamadı")
        s.p("")
        s.p("Bu sayfa yayında değil.")
        s.alt()
        s.bas()
    except Exception as e:
        sys.stdout.reconfigure(encoding="utf-8")
        print("#!c=0")
        print(">Hata")
        print(f"Sayfa oluşturulamadı: {type(e).__name__}")
        print("`[« Ana Sayfa`:/page/index.mu]")


if __name__ == "__main__":
    calistir(sys.argv[1] if len(sys.argv) > 1 else os.path.join(PAGES, "index.mu"))
