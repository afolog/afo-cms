"""Paket deposu: GitHub sürümlerini ve PyPI paketlerini sunucuda tutar.

Dosyalar  : <storage>/files/paketler/<kaynak-id>/<dosya>   (NomadNet :/file/paketler/...)
Kaynaklar : <storage>/cms/paket-kaynak.json  (panelden düzenlenir)
Durum     : <storage>/cms/paketler.json      (sürüm, dosyalar, son kontrol)
Her gün (ayar: paket_aralik saat) kontrol eder; yeni sürüm inince eskisini siler.
İnternet yoksa eldekiler kalır.
"""
import os, re, json, time, hashlib, threading, urllib.request, urllib.error

DATA = os.environ.get("CMS_DATA", "/data")
CMS = os.path.join(DATA, "cms")
KOK = os.path.join(DATA, "files", "paketler")
KAYNAK_F = os.path.join(CMS, "paket-kaynak.json")
DURUM_F = os.path.join(CMS, "paketler.json")
UA = {"User-Agent": "afo-cms-paket/1.0", "Accept": "application/vnd.github+json"}

VARSAYILAN_KAYNAK = [
    {"id": "columba", "ad": "Columba (Android)", "tur": "github", "repo": "torlando-tech/columba",
     "filtre": r"official-rns-py-(arm64-v8a|armeabi-v7a)-no-sentry\.apk$", "beta": True, "acik": True},
    {"id": "sideband", "ad": "Sideband (Android · Linux · Windows)", "tur": "github", "repo": "markqvist/Sideband",
     "filtre": r"(arm64[-_]v8a.*\.apk|\.whl|\.exe|\.zip)$", "beta": False, "acik": True},
    {"id": "meshchat", "ad": "MeshChat (Windows · Linux)", "tur": "github", "repo": "liamcottle/reticulum-meshchat",
     "filtre": r"(\.exe|\.AppImage)$", "beta": False, "acik": True},
    {"id": "rnode", "ad": "RNode firmware", "tur": "github", "repo": "markqvist/RNode_Firmware",
     "filtre": r"\.zip$", "beta": False, "acik": True},
    {"id": "kiwix", "ad": "Kiwix (çevrimdışı Vikipedi, Android)", "tur": "github", "repo": "kiwix/kiwix-android",
     "filtre": r"\.apk$", "beta": False, "acik": True},
    {"id": "organicmaps", "ad": "Organic Maps (çevrimdışı harita, Android)", "tur": "github", "repo": "organicmaps/organicmaps",
     "filtre": r"\.apk$", "beta": False, "acik": True},
    {"id": "rns", "ad": "Reticulum (rns)", "tur": "pypi", "repo": "rns", "filtre": "", "beta": False, "acik": True},
    {"id": "lxmf", "ad": "LXMF", "tur": "pypi", "repo": "lxmf", "filtre": "", "beta": False, "acik": True},
    {"id": "nomadnet", "ad": "NomadNet", "tur": "pypi", "repo": "nomadnet", "filtre": "", "beta": False, "acik": True},
    # Linux internetsiz kurulum için gerekenler (saf Python; cryptography yoksa RNS kendi şifrelemesini kullanır)
    {"id": "pyserial", "ad": "pyserial", "tur": "pypi", "repo": "pyserial", "filtre": r"none-any\.whl$", "beta": False, "acik": True, "grup": "linux"},
    {"id": "urwid", "ad": "urwid", "tur": "pypi", "repo": "urwid", "filtre": r"none-any\.whl$", "beta": False, "acik": True, "grup": "linux"},
    {"id": "wcwidth", "ad": "wcwidth", "tur": "pypi", "repo": "wcwidth", "filtre": r"py3-none-any\.whl$", "beta": False, "acik": True, "grup": "linux"},
    {"id": "qrcode", "ad": "qrcode", "tur": "pypi", "repo": "qrcode", "filtre": r"none-any\.whl$", "beta": False, "acik": True, "grup": "linux"},
    {"id": "typing-extensions", "ad": "typing_extensions", "tur": "pypi", "repo": "typing-extensions", "filtre": r"none-any\.whl$", "beta": False, "acik": True, "grup": "linux"},
]
LINUX_PAKET = ("rns", "lxmf", "nomadnet", "pyserial", "urwid", "wcwidth", "qrcode", "typing-extensions")
SILINEN_F = os.path.join(CMS, "paket-silinen.json")

_kilit = threading.Lock()
_calisiyor = {"durum": False, "simdi": ""}


def _oku(yol, v):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return v


def _yaz(yol, veri):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    tmp = yol + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    os.replace(tmp, yol)


def kaynaklar():
    k = _oku(KAYNAK_F, None)
    if k is None:
        k = json.loads(json.dumps(VARSAYILAN_KAYNAK))
        _yaz(KAYNAK_F, k)
        return k
    # sonradan eklenen varsayılanlar (silinmedikçe)
    silinen = set(_oku(SILINEN_F, []) or [])
    var = {x["id"] for x in k}
    yeni = [json.loads(json.dumps(x)) for x in VARSAYILAN_KAYNAK if x["id"] not in var and x["id"] not in silinen]
    if yeni:
        k += yeni
        _yaz(KAYNAK_F, k)
    return k


def kaynak_sil(id_):
    _yaz(KAYNAK_F, [x for x in kaynaklar() if x["id"] != id_])
    s = set(_oku(SILINEN_F, []) or [])
    s.add(id_)
    _yaz(SILINEN_F, sorted(s))


def kaynak_kaydet(k):
    _yaz(KAYNAK_F, k)


def durum():
    return _oku(DURUM_F, {}) or {}


def _durum_guncelle(id_, **v):
    d = durum()
    d.setdefault("k", {}).setdefault(id_, {}).update(v)
    _yaz(DURUM_F, d)


def calisiyor():
    return dict(_calisiyor)


def _json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def _github(k):
    if k.get("beta"):
        l = _json(f"https://api.github.com/repos/{k['repo']}/releases?per_page=10")
        l = [r for r in l if not r.get("draft")]
        rel = l[0] if l else None
    else:
        rel = _json(f"https://api.github.com/repos/{k['repo']}/releases/latest")
    if not rel:
        raise RuntimeError("sürüm yok")
    rx = re.compile(k.get("filtre") or ".", re.I)
    dosyalar = []
    for a in rel.get("assets", []):
        if rx.search(a["name"]):
            ozet = (a.get("digest") or "")
            dosyalar.append({"ad": a["name"], "boyut": a["size"], "url": a["browser_download_url"],
                             "sha256": ozet.split(":", 1)[1] if ozet.startswith("sha256:") else ""})
    return {"surum": rel.get("tag_name") or rel.get("name"), "tarih": (rel.get("published_at") or "")[:10],
            "beta": bool(rel.get("prerelease")), "sayfa": rel.get("html_url", ""), "dosyalar": dosyalar}


def _pypi(k):
    d = _json(f"https://pypi.org/pypi/{k['repo']}/json")
    rx = re.compile(k.get("filtre") or r"\.whl$", re.I)
    dosyalar = [{"ad": u["filename"], "boyut": u["size"], "url": u["url"],
                 "sha256": u.get("digests", {}).get("sha256", "")}
                for u in d.get("urls", []) if rx.search(u["filename"])]
    t = (d.get("urls") or [{}])[0].get("upload_time", "")[:10]
    return {"surum": d["info"]["version"], "tarih": t, "beta": False,
            "sayfa": f"https://pypi.org/project/{k['repo']}/", "dosyalar": dosyalar}


def _indir(url, hedef, boyut, sha):
    part = hedef + ".part"
    h = hashlib.sha256()
    n = 0
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]}), timeout=60) as r, \
            open(part, "wb") as f:
        while True:
            b = r.read(1 << 16)
            if not b:
                break
            f.write(b)
            h.update(b)
            n += len(b)
            _calisiyor["simdi"] = f"{os.path.basename(hedef)} · {n // 1048576} / {boyut // 1048576} MB"
    if boyut and n != boyut:
        os.remove(part)
        raise RuntimeError(f"eksik indi ({n}/{boyut})")
    if sha and h.hexdigest() != sha:
        os.remove(part)
        raise RuntimeError("sha256 tutmadı")
    os.replace(part, hedef)
    return h.hexdigest()


def kaynak_isle(k):
    meta = _github(k) if k["tur"] == "github" else _pypi(k)
    klasor = os.path.join(KOK, k["id"])
    os.makedirs(klasor, exist_ok=True)
    eski = durum().get("k", {}).get(k["id"], {})
    eski_sha = {x["ad"]: x.get("sha256", "") for x in eski.get("dosyalar", [])}
    tut = []
    for x in meta["dosyalar"]:
        p = os.path.join(klasor, x["ad"])
        if os.path.isfile(p) and os.path.getsize(p) == x["boyut"] and (not x["sha256"] or eski_sha.get(x["ad"]) == x["sha256"]):
            x["sha256"] = x["sha256"] or eski_sha.get(x["ad"], "")
        else:
            x["sha256"] = _indir(x["url"], p, x["boyut"], x["sha256"])
        tut.append(x["ad"])
    for f in os.listdir(klasor):      # eski sürüm dosyaları
        if f.endswith(".allowed"):
            continue
        if f not in tut:
            try:
                os.remove(os.path.join(klasor, f))
            except OSError:
                pass
    for x in meta["dosyalar"]:
        x.pop("url", None)
    _durum_guncelle(k["id"], surum=meta["surum"], tarih=meta["tarih"], beta=meta["beta"], sayfa=meta["sayfa"],
                    dosyalar=meta["dosyalar"], hata="", kontrol=int(time.time()))


KUR_SH = r"""#!/bin/sh
# Afo Node · Reticulum + LXMF + NomadNet internetsiz kurulum (Linux)
# Kullanım:  sh kur.sh
set -e
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "python3 gerekli"; exit 1; }
if python3 -m pip --version >/dev/null 2>&1; then
  python3 -m pip install --user --no-index --no-deps --force-reinstall *.whl 2>/dev/null \
    || python3 -m pip install --user --break-system-packages --no-index --no-deps --force-reinstall *.whl
else
  echo "pip yok: dosyalar ~/.local/share/afo-reticulum içine açılıyor"
  python3 - <<'PY'
import zipfile, glob, os, configparser
kok = os.path.expanduser("~/.local/share/afo-reticulum/lib")
kutu = os.path.expanduser("~/.local/bin")
os.makedirs(kok, exist_ok=True); os.makedirs(kutu, exist_ok=True)
for w in glob.glob("*.whl"):
    z = zipfile.ZipFile(w); z.extractall(kok)
    for n in z.namelist():
        if n.endswith(".dist-info/entry_points.txt"):
            c = configparser.ConfigParser(); c.read_string(z.read(n).decode())
            for ad, hedef in (c["console_scripts"].items() if c.has_section("console_scripts") else []):
                mod, fn = hedef.split(":")
                p = os.path.join(kutu, ad)
                open(p, "w").write('#!/bin/sh\nPYTHONPATH="%s${PYTHONPATH:+:$PYTHONPATH}" exec python3 -c "import sys;sys.argv[0]=\'%s\';from %s import %s as m;sys.exit(m())" "$@"\n' % (kok, ad, mod, fn))
                os.chmod(p, 0o755)
PY
fi
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.profile"; export PATH="$HOME/.local/bin:$PATH";; esac
echo
echo "Kuruldu. Yeni terminal aç ya da:  export PATH=\"\$HOME/.local/bin:\$PATH\""
echo "Dene:  rnsd --version   ·   nomadnet"
"""


def linux_paketi():
    """rns/lxmf/nomadnet + bağımlılık whl'lerini tek tar.gz yapar (internetsiz kurulum)."""
    import tarfile, io as _io
    st = durum().get("k", {})
    dosyalar, surumler = [], []
    for i in LINUX_PAKET:
        for x in st.get(i, {}).get("dosyalar", []):
            p = os.path.join(KOK, i, x["ad"])
            if os.path.isfile(p):
                dosyalar.append(p)
        if i in ("rns", "lxmf", "nomadnet") and st.get(i, {}).get("surum"):
            surumler.append(f"{i} {st[i]['surum']}")
    if not any(os.path.basename(p).startswith("rns-") for p in dosyalar):
        return
    klasor = os.path.join(KOK, "linux")
    os.makedirs(klasor, exist_ok=True)
    ad = "afo-reticulum-linux.tar.gz"
    hedef = os.path.join(klasor, ad)
    imza = "|".join(sorted(os.path.basename(p) for p in dosyalar))
    eski = st.get("linux", {})
    if eski.get("imza") != imza or not os.path.isfile(hedef):
        tmp = hedef + ".part"
        with tarfile.open(tmp, "w:gz") as t:
            for p in dosyalar:
                t.add(p, arcname="afo-reticulum-linux/" + os.path.basename(p))
            b = KUR_SH.encode()
            ti = tarfile.TarInfo("afo-reticulum-linux/kur.sh"); ti.size = len(b); ti.mode = 0o755; ti.mtime = int(time.time())
            t.addfile(ti, _io.BytesIO(b))
        os.replace(tmp, hedef)
    _durum_guncelle("linux", surum=" · ".join(surumler), tarih=time.strftime("%Y-%m-%d"), beta=False, imza=imza,
                    dosyalar=[{"ad": ad, "boyut": os.path.getsize(hedef), "sha256": ""}], hata="", kontrol=int(time.time()))


IZIN_BETIK = os.path.join(DATA, "lib", "paket_izin.py")


def izin_baglari():
    """Her paket dosyasının yanına <dosya>.allowed → lib/paket_izin.py bağı.
    NomadNet bu betiği çalıştırıp sadece izinli kimliklere dosyayı verir."""
    if not os.path.isdir(KOK):
        return
    for kok, _, fs in os.walk(KOK):
        for f in fs:
            p = os.path.join(kok, f)
            if f.endswith(".allowed"):
                if not os.path.exists(p[:-8]):
                    os.remove(p)
                continue
            if f.endswith(".part"):
                continue
            a = p + ".allowed"
            hedef = os.path.relpath(IZIN_BETIK, kok)
            if os.path.islink(a) and os.readlink(a) == hedef:
                continue
            try:
                if os.path.lexists(a):
                    os.remove(a)
                os.symlink(hedef, a)
            except OSError:
                pass


def kontrol(sadece=None):
    """Tüm açık kaynakları kontrol et (ya da tek birini)."""
    if not _kilit.acquire(blocking=False):
        return False
    _calisiyor["durum"] = True
    try:
        hepsi = kaynaklar()
        acik_idler = {k["id"] for k in hepsi if k.get("acik")}
        for k in hepsi:
            if sadece and k["id"] != sadece:
                continue
            if not k.get("acik"):
                continue
            _calisiyor["simdi"] = k["ad"]
            try:
                kaynak_isle(k)
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                _durum_guncelle(k["id"], hata=f"Bağlanamadı ({getattr(e, 'reason', e)}) · eldeki sürüm duruyor")
            except Exception as e:
                _durum_guncelle(k["id"], hata=str(e)[:200])
        if not sadece:
            # kapatılan / silinen kaynakların dosyaları
            if os.path.isdir(KOK):
                for d in os.listdir(KOK):
                    if d not in acik_idler and d != "linux":
                        import shutil
                        shutil.rmtree(os.path.join(KOK, d), ignore_errors=True)
            d = durum()
            d["k"] = {i: v for i, v in d.get("k", {}).items() if i in acik_idler or i == "linux"}
            d["son"] = int(time.time())
            _yaz(DURUM_F, d)
        try:
            linux_paketi()
        except Exception as e:
            _durum_guncelle("linux", hata=str(e)[:200])
        izin_baglari()
        return True
    finally:
        _calisiyor.update(durum=False, simdi="")
        _kilit.release()


def arkaplan(saat_al):
    """Panel açıkken: açılıştan 2 dk sonra, sonra her `saat_al()` saatte bir kontrol."""
    def dongu():
        time.sleep(120)
        while True:
            try:
                saat = max(1, float(saat_al() or 24))
                if time.time() - durum().get("son", 0) >= saat * 3600:
                    kontrol()
            except Exception:
                pass
            time.sleep(300)
    threading.Thread(target=dongu, daemon=True, name="paket").start()


def toplam():
    n = 0
    for kok, _, fs in os.walk(KOK):
        for f in fs:
            if f.endswith(".allowed"):
                continue
            try:
                n += os.path.getsize(os.path.join(kok, f))
            except OSError:
                pass
    return n
