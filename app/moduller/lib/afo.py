# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
# Eski betik sayfalar (hava, piyasa, deprem, haber, sinyal, ag, hakkinda, oku) için ortak yardımcılar.
import os, sys, json, time, textwrap
NODE = "d4cde9e8844ceae524abfd1fe389c69c"
ST = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
F = os.path.join(ST, "tercih.json")
SAGLIK = os.path.join(ST, "cache", "saglik.json")
IZLENEN = ("hava", "piyasa", "deprem", "haber")
ONBELLEK = {"hava": "hava.json", "piyasa": "piyasa.json", "deprem": "deprem.json", "haber": "haber.json"}
NB = " "
W = 38
YESIL, SOLUK, KEHRIBAR, YAZI = "3f3", "6a6", "fa0", "ddd"
_cms = None
try:
    sys.path.insert(0, os.path.join(ST, "cms"))
    import afocms as _cms
    _t = _cms.tema()
    YESIL, SOLUK, KEHRIBAR, YAZI = _t["v"], _t["s"], _t["b"], _t.get("y", "ddd")
    W = int(_cms.ayarlar().get("genislik") or 38)
except Exception:
    _cms = None

if _cms:
    try:
        _cms.canli_sarmal(sys.argv[0])
    except SystemExit:
        raise
    except Exception:
        pass


def buyuk(t):
    return str(t).replace("i", "İ").replace("ı", "I").upper()


def acik(sayfa):
    if sayfa not in IZLENEN:
        return True
    try:
        d = json.load(open(SAGLIK))
        if time.time() - d.get("z", 0) > 1200:
            return True
        return d.get(sayfa, True)
    except Exception:
        return True


def internet():
    return any(acik(s) for s in IZLENEN)


def cizgi(k="-", c=None):
    if _cms:
        return _cms.cizgi_satiri(_cms.tema()) + "\n`a"
    return "`a"


def kutu(sol, sag="", yaz=print, c=None):
    if _cms:
        for x in _cms.baslik_satirlari(_cms.tema(), sol, sag):
            yaz(x)
    else:
        yaz(f"`c`!{sol}`! {sag}")
        yaz("`a")


def ust(yaz=print, resim=None, sayfa=None):
    pass


def _acil(yaz=print):
    if not _cms:
        return
    try:
        s = _cms.Sayfa(_cms.ayarlar())
        s.acil()
        for x in s.satirlar:
            yaz(x)
    except Exception:
        pass


def ana(t, sayfa="", yaz=print):
    yaz("`a")
    kutu(buyuk(t), time.strftime("%H:%M"), yaz)
    _acil(yaz)
    yaz("")


def baslik(t, ikon="", yaz=print):
    yaz("`a")
    yaz(f"`F{KEHRIBAR}`!{(ikon + ' ') if ikon else ''}{buyuk(t)}`!`f")


def satir(ad, deger, ikon="", yaz=print, w=10):
    pad = NB * max(1, w - len(ad))
    yaz(f"{(ikon + ' ') if ikon else ''}`F{SOLUK}{ad}{pad}`f`F{YAZI}{deger}`f")


def soluk(t, yaz=print):
    for s in textwrap.wrap(str(t), W) or [""]:
        yaz(f"`F{SOLUK}{s}`f")


def metin(t, yaz=print, c=None):
    for s in textwrap.wrap(str(t), W):
        yaz(f"`F{c}{s}`f" if c else s)


def ne_zaman(z):
    """Bugünse 14:05, dünse dün 14:05, daha eskiyse 23.12 14:05."""
    if not z:
        return ""
    t, n = time.localtime(z), time.localtime()
    if t[:3] == n[:3]:
        return time.strftime("%H:%M", t)
    if t[:3] == time.localtime(time.mktime(n[:3] + (12, 0, 0, 0, 0, -1)) - 86400)[:3]:
        return time.strftime("dün %H:%M", t)
    return time.strftime("%d.%m %H:%M", t)


def uyari(sayfa, yaz=print, z=None, eski=False):
    """İnternet yoksa ya da veri tazelenemediyse (eski=True) son verinin zamanını yazar."""
    net = acik(sayfa)
    if net and not eski:
        return
    if not z:
        try:
            z = os.path.getmtime(os.path.join(ST, "cache", ONBELLEK.get(sayfa, "")))
        except Exception:
            z = 0
    yaz(f"`F{KEHRIBAR}📴 {'Şu an alınamadı' if net else 'İnternet yok'} · son veri {ne_zaman(z) or 'bilinmiyor'}`f")
    yaz("")


def yenile(sayfa, yaz=print):
    if os.environ.get("AFO_WEB"):
        return
    yaz("")
    yaz(f"`F{YESIL}`[↻ Yenile`:/page/{sayfa}.mu]`f")


def menu(aktif="", yaz=print):
    yaz("`a")
    if aktif in ("oku", "uyari-oku"):
        yaz("")
        if aktif == "oku":
            yaz(f"📰 `F{YESIL}`[Haberler`:/page/haber.mu]`f")
        else:
            yaz(f"⚠️ `F{YESIL}`[Uyarılar`:/page/uyari.mu]`f")
        yaz("")
    if _cms:
        s = _cms.Sayfa(_cms.ayarlar())
        s.alt()
        for x in s.satirlar:
            yaz(x)
    else:
        yaz("")
        yaz("`[Ana menü`:/page/index.mu]")


def onbellek(c):
    try:
        return _cms.onbellek(c) if _cms else c
    except Exception:
        return c


def yasla(metin_, w=None):
    return textwrap.wrap(metin_, w or W)


# eski uyumluluk
def canli():
    return False


def parca(sayfa, sure, acik_mi):
    return f"`{{{NODE}:/page/{sayfa}`{sure if acik_mi else 0}}}"


def dugme(sayfa, acik_mi):
    return ""


def liste(yaz=print):
    pass
