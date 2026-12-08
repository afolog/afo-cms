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
     "filtre": r"(arm64-v8a.*\.apk|\.whl|\.exe|\.zip)$", "beta": False, "acik": True},
    {"id": "meshchat", "ad": "MeshChat (Windows · Linux)", "tur": "github", "repo": "liamcottle/reticulum-meshchat",
     "filtre": r"(\.exe|\.AppImage)$", "beta": False, "acik": True},
    {"id": "rnode", "ad": "RNode firmware", "tur": "github", "repo": "markqvist/RNode_Firmware",
     "filtre": r"\.zip$", "beta": False, "acik": True},
    {"id": "rns", "ad": "Reticulum (rns)", "tur": "pypi", "repo": "rns", "filtre": "", "beta": False, "acik": True},
    {"id": "lxmf", "ad": "LXMF", "tur": "pypi", "repo": "lxmf", "filtre": "", "beta": False, "acik": True},
    {"id": "nomadnet", "ad": "NomadNet", "tur": "pypi", "repo": "nomadnet", "filtre": "", "beta": False, "acik": True},
]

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
        if f not in tut:
            try:
                os.remove(os.path.join(klasor, f))
            except OSError:
                pass
    for x in meta["dosyalar"]:
        x.pop("url", None)
    _durum_guncelle(k["id"], surum=meta["surum"], tarih=meta["tarih"], beta=meta["beta"], sayfa=meta["sayfa"],
                    dosyalar=meta["dosyalar"], hata="", kontrol=int(time.time()))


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
                    if d not in acik_idler:
                        import shutil
                        shutil.rmtree(os.path.join(KOK, d), ignore_errors=True)
            d = durum()
            d["k"] = {i: v for i, v in d.get("k", {}).items() if i in acik_idler}
            d["son"] = int(time.time())
            _yaz(DURUM_F, d)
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
            try:
                n += os.path.getsize(os.path.join(kok, f))
            except OSError:
                pass
    return n
