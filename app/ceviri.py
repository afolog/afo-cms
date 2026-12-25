"""İngilizce → Türkçe çeviri, internetsiz çalışır. Model bir kez iner (/ceviri), sonra hep yereldedir.
Ayrı süreçte koşar: iş bitince bellek geri verilir.   echo '["Hello."]' | python ceviri.py"""
import json, os, re, shutil, subprocess, sys, time, unicodedata, urllib.request, zipfile

KOK = os.environ.get("CEVIRI_KOK", "/ceviri")
BUYUK = "https://object.pouta.csc.fi/Tatoeba-MT-models/eng-tur/opusTCv20210807+bt_transformer-big_2022-02-25.zip"
KUCUK = "https://argos-net.com/v1/translate-en_tr-1_5.argosmodel"


def indir(url, hedef):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AfoNode"})
    with urllib.request.urlopen(r, timeout=60) as y, open(hedef, "wb") as f:
        shutil.copyfileobj(y, f, 1 << 20)


def bul(kok, *son):
    for k, _, fs in os.walk(kok):
        for f in sorted(fs):
            if f in son or any(s.startswith("*") and f.endswith(s[1:]) for s in son):
                return os.path.join(k, f)


def ac(url, gecici):
    os.makedirs(gecici, exist_ok=True)
    z = os.path.join(gecici, "m.zip")
    try:
        indir(url, z)
    except Exception:
        if "+" not in url:
            raise
        indir(url.replace("+", "%2B"), z)
    with zipfile.ZipFile(z) as a:
        a.extractall(gecici)
    os.remove(z)


def sozluk_duzelt(p):
    """SentencePiece .vocab (parça<TAB>puan) ise Marian yml biçimine (parça: sıra) çevirir."""
    with open(p, encoding="utf-8") as f:
        sat = [s for s in f.read().split("\n") if s]
    if not all("\t" in s for s in sat[:50]):
        return
    with open(p, "w", encoding="utf-8") as f:
        for i, s in enumerate(sat):
            f.write(json.dumps(s.split("\t")[0], ensure_ascii=False) + f": {i}\n")


def kur_buyuk(hedef, g):
    import yaml
    from ctranslate2.converters import OpusMTConverter
    ac(BUYUK, g)
    d = os.path.dirname(bul(g, "decoder.yml"))
    for v in set(yaml.safe_load(open(os.path.join(d, "decoder.yml"), encoding="utf-8"))["vocabs"]):
        sozluk_duzelt(os.path.join(d, v))
    OpusMTConverter(d).convert(hedef, quantization="int8", force=True)
    shutil.copy(bul(d, "source.spm"), os.path.join(hedef, "source.spm"))
    shutil.copy(bul(d, "target.spm"), os.path.join(hedef, "target.spm"))


def kur_kucuk(hedef, g):
    ac(KUCUK, g)
    shutil.copytree(os.path.dirname(bul(g, "model.bin")), hedef)
    spm = bul(g, "sentencepiece.model")
    shutil.copy(spm, os.path.join(hedef, "source.spm"))
    shutil.copy(spm, os.path.join(hedef, "target.spm"))


def model():
    for ad in ("buyuk", "kucuk"):
        d = os.path.join(KOK, ad)
        if os.path.exists(os.path.join(d, "tamam")):
            return d
    hata = os.path.join(KOK, "hata")         # kurulamadıysa yüzlerce MB'ı durmadan indirmesin
    if os.path.exists(hata) and time.time() - os.path.getmtime(hata) < 12 * 3600:
        raise RuntimeError("model kurulamamıştı, 12 saatte bir denenir")
    for ad, kur in (("buyuk", kur_buyuk), ("kucuk", kur_kucuk)):
        d, g, y = os.path.join(KOK, ad), os.path.join(KOK, "gecici"), os.path.join(KOK, ad + ".yeni")
        for x in (d, g, y):
            shutil.rmtree(x, ignore_errors=True)
        try:
            kur(y, g)
            dene = cevir(["The hospital is closed today."], y)[0]
            if not re.search("hastane", dene, re.I):
                raise RuntimeError("deneme çevirisi tutmadı: " + dene[:80])
            os.replace(y, d)
            open(os.path.join(d, "tamam"), "w").close()
            return d
        except Exception as e:
            print(f"çeviri modeli ({ad}):", repr(e)[:300], file=sys.stderr, flush=True)
        finally:
            shutil.rmtree(g, ignore_errors=True)
            shutil.rmtree(y, ignore_errors=True)
    open(hata, "w").close()
    raise RuntimeError("çeviri modeli kurulamadı")


def cumleler(t):
    t = " ".join(t.split())
    t = re.sub(r"\b(Dr|Mr|Mrs|vs|No|Fig|approx|e\.g|i\.e|spp|sp|St)\.", lambda m: m.group(1) + "\u2024", t)
    return [c.replace("\u2024", ".") for c in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"(])", t) if c.strip()]


def sade(t):
    """Modelin tanımadığı harfleri (ô, é…) sadeleştirir; yoksa çeviride 'Ctete d'Ivoire' gibi bozuluyor."""
    t = re.sub(r"C[ôo]te d['’]Ivoire", "Ivory Coast", t).replace("Türkiye", "Turkey").replace("’", "'")
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))


EK = {"ya": "ye", "yı": "yü", "yu": "yü", "nun": "nün", "nın": "nün", "da": "de", "dan": "den", "ta": "de", "tan": "den",
      "a": "ye", "ı": "yü", "un": "nün", "ın": "nün", "nda": "nde", "la": "yle", "yla": "yle"}


def turkce(t):
    """WHO → DSÖ, ekleriyle: WHO'ya → DSÖ'ye."""
    return re.sub(r"\bWHO\b(?:'(\w+))?", lambda m: "DSÖ" + (f"'{EK.get(m.group(1), m.group(1))}" if m.group(1) else ""), t)


def cevir(metinler, d):
    import ctranslate2, sentencepiece
    kay, hed = (sentencepiece.SentencePieceProcessor(model_file=os.path.join(d, x + ".spm")) for x in ("source", "target"))
    tr = ctranslate2.Translator(d, device="cpu", compute_type="int8", intra_threads=4)
    parca = [cumleler(m) for m in map(sade, metinler)]
    duz = [kay.encode(c, out_type=str)[:400] for p in parca for c in p]
    son = [hed.decode(r.hypotheses[0]).replace("▁", " ").strip()
           for r in tr.translate_batch(duz, beam_size=4, max_batch_size=8, max_decoding_length=400,
                                       no_repeat_ngram_size=5, replace_unknowns=True)] if duz else []
    out = []
    for p in parca:
        out.append(turkce(" ".join(son[:len(p)])))
        son = son[len(p):]
    return out


def calistir(metinler, sure=3600):
    """Panelden çağrılır. Model yoksa önce onu kurar (ilk seferde birkaç dakika)."""
    r = subprocess.run([sys.executable, os.path.abspath(__file__)], input=json.dumps(metinler), text=True,
                       stdout=subprocess.PIPE, timeout=sure)
    if r.returncode:
        raise RuntimeError(f"çeviri çıkış kodu {r.returncode}")
    return json.loads(r.stdout)


if __name__ == "__main__":
    try:                                    # bellek sıkışırsa sunucu değil bu süreç kapansın
        open("/proc/self/oom_score_adj", "w").write("1000")
    except OSError:
        pass
    os.nice(15)
    m = json.load(sys.stdin)
    print(json.dumps(cevir(m, model()), ensure_ascii=False))
