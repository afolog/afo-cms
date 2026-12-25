#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
# Paketler: sunucuda tutulan APK / program / firmware dosyaları.
# Ziyaretçinin bağlantısı (LoRa mı, Wi-Fi/TCP mi) node'un yönlendirme tablosundan bulunur;
# LoRa'dan gelene sadece küçük dosyalar açılır.
import os, sys, json, time, re, hashlib, threading, io, contextlib
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
P = print

YAVAS_BPS = 300  # bit hızı bilinmezse LoRa için ~300 B/sn


def baglanti():
    """('hizli'|'lora'|'?', arayüz adı, bayt/sn)"""
    rid = os.environ.get("remote_identity", "")
    if not re.fullmatch(r"[0-9a-f]{32}", rid):
        return "?", "", 0
    nh = hashlib.sha256(b"lxmf.delivery").digest()[:10]
    hedef = hashlib.sha256(nh + bytes.fromhex(rid)).digest()[:16]
    sonuc = ["?", "", 0]

    def bul():
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                import RNS
                r = RNS.Reticulum(loglevel=-1, require_shared_instance=True)
                ad = r.get_next_hop_if_name(hedef)
                if not ad or ad == "None":
                    return
                hiz = 0
                try:
                    for i in r.get_interface_stats().get("interfaces", []):
                        if i.get("name") == ad:
                            hiz = i.get("bitrate") or 0
                except Exception:
                    pass
            k = ad.lower()
            yavas = any(x in k for x in ("rnode", "kiss", "serial", "ax25", "weave", "lora", "ble", "bluetooth")) \
                or (0 < hiz < 100_000)
            sonuc[:] = ["lora" if yavas else "hizli", ad, (hiz / 8 * 0.55) if (yavas and hiz) else 0]
        except Exception:
            pass

    t = threading.Thread(target=bul, daemon=True)
    t.start()
    t.join(8)
    return tuple(sonuc)


def boyut(n):
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, n // 1024)} KB"


def sure(n, bps):
    s = n / (bps or YAVAS_BPS)
    if s < 90:
        return f"~{int(s)} sn"
    if s < 5400:
        return f"~{round(s / 60)} dk"
    return f"~{s / 3600:.0f} sa"


def kisalt(ad, surum, w):
    a = ad
    for x in ("-official-rns-py", "-no-sentry", "-py3-none-any", "rnode_firmware_", "rnode-firmware-"):
        a = a.replace(x, "")
    v = str(surum or "").lstrip("vV")
    if v:
        a = a.replace("-" + v, "").replace("_" + v, "")
    a = re.sub(r"[-_]{2,}", "-", a).replace("`", "").replace("]", ")")
    return a if len(a) <= w else a[:w - 1] + "…"


P("#!c=0")
afo.ana("Paketler")

WEB = bool(os.environ.get("AFO_WEB"))      # rns.afo sitesi: tarayıcı, hep hızlı
tur, arayuz, bps = ("hizli", "", 0) if WEB else baglanti()
rid = os.environ.get("remote_identity", "")
import paket_izin
izin = paket_izin.oku().get(rid) if rid else None
if tur == "hizli" and rid:
    izin = paket_izin.ver(rid, "hizli", 30 * 60)
elif tur != "hizli" and izin and izin.get("tur") == "hizli":
    paket_izin.al(rid, "hizli")          # Wi-Fi'den LoRa'ya geçti
    izin = None
acik = bool(izin) or WEB

if izin and izin.get("tur") == "yonetici":
    P(f"🔑 `F{afo.YESIL}`!Yönetici izni`!`f `F{afo.SOLUK}{time.strftime('%H:%M', time.localtime(izin['bitis']))}'e kadar`f")
    afo.soluk("LoRa'dan da indirebilirsin; büyük dosya kanalı saatlerce meşgul eder.")
elif WEB:
    afo.soluk("İnternet olmasa da buradan indirilir.")
    P(f"📚 `F{afo.YESIL}`[Çevrimdışı Vikipedi ve sağlık rehberleri`/indir#kiwix]`f")
elif tur == "hizli":
    P(f"⚡ `F{afo.YESIL}`!Hızlı bağlantı`!`f `F{afo.SOLUK}(Wi-Fi / TCP)`f")
    afo.soluk("Tüm dosyalar indirilebilir.")
elif tur == "lora":
    P(f"🐢 `F{afo.KEHRIBAR}`!LoRa bağlantısı`!`f")
    afo.soluk("LoRa'dan indirme kapalı; kanal saatlerce dolar. Wi-Fi'de ya da telefondan telefona (Quick Share) al.")
else:
    P(f"❔ `F{afo.KEHRIBAR}`!Bağlantın bilinmiyor`!`f")
    afo.soluk("Wi-Fi'deysen parmak izi düğmesiyle kimliğini gönderip yenile; indirme açılır.")
P("")

d = {}
try:
    d = json.load(open(os.path.join(ST, "cms", "paketler.json"), encoding="utf-8"))
except Exception:
    pass
try:
    kaynak = json.load(open(os.path.join(ST, "cms", "paket-kaynak.json"), encoding="utf-8"))
except Exception:
    kaynak = []

yok = True
w = max(12, afo.W - 14)


def dosya_yaz(id_, x, surum):
    et = kisalt(x["ad"], surum, w)
    yol = f":/file/paketler/{id_}/{x['ad']}"
    if acik:
        ek = f" · {sure(x['boyut'], bps)}" if tur != "hizli" else ""
        P(f"`F{afo.YESIL}`[⬇ {et}`{yol}]`f")
        P(f"`F{afo.SOLUK}   {boyut(x['boyut'])}{ek}`f")
    else:
        P(f"`F{afo.SOLUK}📄 {et.replace('.', chr(0x2024))}`f")  # nokta yerine ․ : Columba adres sanıp link yapmasın
        P(f"`F{afo.SOLUK}   {boyut(x['boyut'])}`f")
    P("")


lx = d.get("k", {}).get("linux", {})
if lx.get("dosyalar"):
    yok = False
    P(f"`F{afo.KEHRIBAR}`!🐧 LİNUX KURULUM PAKETİ`!`f")
    afo.soluk(lx.get("surum", "") + " · bağımlılıklar dahil, internetsiz kurulur")
    for x in lx["dosyalar"]:
        dosya_yaz("linux", x, "")
P(f"🐧 `F{afo.YESIL}`[Linux kurulum rehberi`:/page/kurulum.mu]`f")
P("")
for k in kaynak:
    if k.get("grup") == "linux":
        continue
    st = d.get("k", {}).get(k.get("id"), {})
    dosyalar = st.get("dosyalar") or []
    if not k.get("acik") or not dosyalar:
        continue
    yok = False
    P(f"`F{afo.KEHRIBAR}`!📦 {afo.buyuk(k.get('ad', k['id']))}`!`f")
    s = str(st.get("surum") or "?") + (" beta" if st.get("beta") and "beta" not in str(st.get("surum")).lower() else "")
    t = str(st.get("tarih") or "")
    if len(t) == 10:
        t = f"{t[8:10]}.{t[5:7]}.{t[:4]}"
    afo.satir("Sürüm", f"{s} · {t}" if t else s, "🏷️", w=7)
    for x in dosyalar:
        dosya_yaz(k["id"], x, st.get("surum"))

if yok:
    afo.soluk("Henüz paket yok. Sunucu internete bağlanınca indirir.")
    P("")
son = d.get("son")
if son:
    afo.soluk("Son kontrol: " + time.strftime("%d.%m.%Y %H:%M", time.localtime(son)))
afo.yenile("paket")
afo.menu("paket")
sys.stdout.flush()
os._exit(0)
