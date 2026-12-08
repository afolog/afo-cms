# Docker build sırasında micron-parser ve DOMPurify'ı npm'den indirip tarayıcı için hazırlar.
import io, os, sys, tarfile, urllib.request

HEDEF = os.path.join(os.path.dirname(os.path.realpath(__file__)), "static", "vendor")
PAKETLER = {
    "micron-parser": ("1.1.0", "package/index.js", "micron-parser.js"),
    "dompurify": ("3.5.1", "package/dist/purify.min.js", "purify.min.js"),
}
os.makedirs(HEDEF, exist_ok=True)
for ad, (surum, ic, cikti) in PAKETLER.items():
    if os.path.exists(os.path.join(HEDEF, cikti)) and os.path.getsize(os.path.join(HEDEF, cikti)) > 1000:
        print("zaten var:", cikti)
        continue
    url = f"https://registry.npmjs.org/{ad}/-/{ad}-{surum}.tgz"
    veri = urllib.request.urlopen(url, timeout=60).read()
    with tarfile.open(fileobj=io.BytesIO(veri)) as t:
        metin = t.extractfile(ic).read().decode("utf-8")
    if ad == "micron-parser":
        metin = metin.replace("import DOMPurify from 'dompurify';", "")
        metin = metin.replace("export default MicronParser;", "window.MicronParser = MicronParser;")
        if "window.MicronParser" not in metin:
            sys.exit("micron-parser biçimi değişmiş")
    with open(os.path.join(HEDEF, cikti), "w", encoding="utf-8") as f:
        f.write(metin)
    print("tamam:", cikti, len(metin))
