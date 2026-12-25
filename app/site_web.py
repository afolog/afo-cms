"""rns.afo: NomadNet node'undaki sayfaların web hâli (girişsiz). Sayfa betiği AFO_WEB=1 ile çalıştırılır,
micron çıktısı HTML'e çevrilir. Yönetim paneli /admin'dedir."""
import hashlib, os, re, subprocess, sys, threading, time
from html import escape as e
from urllib.parse import quote, unquote, urlencode

import afocms

MODULLER = {"hava", "piyasa", "deprem", "haber", "oku", "uyari", "ag", "hakkinda", "paket", "kurulum"}
YUVALAR = re.compile(r"(hb|us)/\d\d")
SIRA = threading.BoundedSemaphore(4)

# ---------------- renk ----------------


def _rgb(h):
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def _isik(c):
    k = [x / 255 / 12.92 if x / 255 <= .03928 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * k[0] + .7152 * k[1] + .0722 * k[2]


def okunur(h, zemin="0b0f0b", oran=5.0):
    """Koyu zeminde zor seçilen renkleri (ör. koyu yeşil 080) okunana kadar açar."""
    c, z = _rgb(h), _isik(_rgb(zemin))
    for _ in range(20):
        a, b = sorted((_isik(c), z), reverse=True)
        if (a + .05) / (b + .05) >= oran:
            break
        c = [min(255, round(x + (255 - x) * .12)) for x in c]
    return "#%02x%02x%02x" % tuple(c)


# ---------------- micron → HTML ----------------

def adres(u):
    """Micron link hedefini site adresine çevirir; web'de karşılığı yoksa None."""
    u = u.strip()
    u = u.removeprefix(afocms.NODE)
    if u.startswith(("https://", "http://", "#", "/indir")):
        return u
    if u.startswith(":/page/") and u.endswith(".mu"):
        y = u[7:-3]
        if y.split("/", 1)[0] in afocms.KIPLER:
            y = y.split("/", 1)[1]
        return "/" if y == "index" else "/" + quote(y)
    if u.startswith(":/media/"):
        return "/media/" + quote(u[8:])
    if u.startswith(":/file/paketler/"):
        return "/paket/" + quote(u[16:])
    return None


class Micron:
    def __init__(self):
        self.sifirla()
        self.out, self.duz, self.tablo, self.katli, self.form, self.derin = [], None, None, False, False, 0
        self.baslik = ""

    def sifirla(self):
        self.f = self.b = None
        self.kalin = self.italik = self.alti = False
        self.hiza = "a"

    def yazi(self, t):
        if not t:
            return ""
        s = []
        if self.f:
            s.append("color:" + (okunur(self.f, self.b) if self.b else okunur(self.f, oran=6)))
        if self.b:
            s.append("background:#%02x%02x%02x" % tuple(_rgb(self.b)))
        if self.alti:
            s.append("text-decoration:underline")
        t = e(t)
        if self.italik:
            t = f"<i>{t}</i>"
        if self.kalin:
            t = f"<b>{t}</b>"
        return f'<span style="{";".join(s)}">{t}</span>' if s else t

    def renk(self, x, i):
        """x[i:]'deki renk kodu → (altı/üç haneli renk, kaç harf)."""
        if x[i:i + 1] == "T" and re.fullmatch(r"[0-9a-fA-F]{6}", x[i + 1:i + 7]):
            return x[i + 1:i + 7], 7
        if m := re.match(r"g(\d\d)", x[i:]):
            return "%02x" % round(int(m[1]) * 2.55) * 3, 3
        if re.fullmatch(r"[0-9a-fA-F]{3}", x[i:i + 3]):
            return x[i:i + 3], 3
        return None, 3

    def link(self, ic):
        p = ic.split("`")
        et, u, alan = (p + ["", ""])[:3] if len(p) > 1 else (p[0], p[0], "")
        h = adres(u)
        if h is None:
            return self.yazi(et or u)
        al = [x for x in alan.split("|") if x]
        var = {"v_" + k: v for k, v in (x.split("=", 1) for x in al if "=" in x)}
        if var and h.startswith("/"):
            h += "?" + urlencode(var)
        if any("=" not in x for x in al):
            self.form = True
            return f'<button formaction="{e(h)}">{e(et or "Gönder")}</button>'
        stil = f' style="color:{okunur(self.f)}"' if self.f else ""
        dis = ' rel="noopener noreferrer" target="_blank"' if h.startswith("http") else ""
        return f'<a href="{e(h)}"{stil}{dis}>{e(et or u)}</a>'

    def alan(self, ic):
        bas, _, deger = ic.partition("`")
        p = bas.split("|")
        en, ad = (p[0], p[1]) if len(p) > 1 else ("24", p[0])
        if not re.fullmatch(r"[A-Za-z0-9_]{1,32}", ad) or en[:1] in ("?", "^"):
            return ""
        n = int(re.sub(r"\D", "", en) or 24)
        self.form = True
        tip = "password" if en.startswith("!") else "text"
        ort = f'name="f_{ad}" aria-label="{e(ad)}"'
        if n > 30 and tip == "text":
            return f'<textarea {ort} rows="3" maxlength="500">{e(deger)}</textarea>'
        return f'<input type="{tip}" {ort} size="{min(n, 40)}" maxlength="100" value="{e(deger)}">'

    def resim(self, ic):
        p = ic.split("`")
        h = adres(p[-1]) if len(p) > 1 else None
        if not h or not h.startswith("/media/"):
            return ""
        return f'<figure><img src="{e(h)}" alt="{e(p[0])}" loading="lazy">' + (f"<figcaption>{e(p[0])}</figcaption>" if p[0] else "") + "</figure>"

    def ic(self, x):
        h, t, i = [], "", 0

        def bosalt():
            nonlocal t
            if t:
                h.append(self.yazi(t))
            t = ""
        while i < len(x):
            c = x[i]
            if c == "\\" and i + 1 < len(x):
                t += x[i + 1]
                i += 2
                continue
            if c != "`" or i + 1 >= len(x):
                t += c if c != "`" else ""
                i += 1
                continue
            k = x[i + 1]
            bosalt()
            i += 2
            if k == "!":
                self.kalin = not self.kalin
            elif k == "*":
                self.italik = not self.italik
            elif k == "_":
                self.alti = not self.alti
            elif k == "`":
                self.sifirla()
            elif k in "FB":
                r, n = self.renk(x, i)
                if r:
                    setattr(self, k.lower(), r)
                i += n
            elif k in "fb":
                setattr(self, k, None)
            elif k in "clra":
                self.hiza = k
            elif k in "[<(":
                son = x.find({"[": "]", "<": ">", "(": ")"}[k], i)
                if son < 0:
                    continue
                h.append({"[": self.link, "<": self.alan, "(": self.resim}[k](x[i:son]))
                i = son + 1
        bosalt()
        return "".join(h)

    def katla_kapat(self):
        if self.katli:
            self.out.append("</details>")
            self.katli = False

    def satir(self, x):
        if x.strip() == "`=":
            if self.duz is None:
                self.duz = []
            else:
                self.out.append(f"<pre>{e(chr(10).join(self.duz))}</pre>")
                self.duz = None
            return
        if self.duz is not None:
            self.duz.append(x)
            return
        if x.startswith("`t"):
            if self.tablo is None:
                self.tablo = []
            else:
                self.tablo_yaz()
            return
        if self.tablo is not None:
            self.tablo.append(x)
            return
        if x.startswith("\x01"):                       # sayfa başlığı (afocms.baslik_satirlari, web)
            b, alt = (x[1:].split("\x01") + [""])[:2]
            self.baslik = self.baslik or b
            self.out.append(f"<h1>{e(b)}</h1>" + (f'<p class="alt">{e(alt)}</p>' if alt else ""))
            return
        if x.startswith("#") or x.startswith("`{"):
            return
        if x.startswith("-"):
            self.out.append("<hr>")
            return
        if x.startswith("<"):
            self.derin, x = 0, x[1:]
            self.katla_kapat()
            if not x:
                return
        if x.startswith("`->") or x.startswith(">"):
            self.katla_kapat()
            kat = x.startswith("`->")
            b = x[2:] if kat else x
            n = len(b) - len(b.lstrip(">"))
            b, self.derin = b.lstrip(">").strip(), n
            if kat:
                self.out.append(f"<details><summary>{self.ic(b)}</summary>")
                self.katli = True
            elif b:
                self.out.append(f"<h{min(4, n + 1)}>{self.ic(b)}</h{min(4, n + 1)}>")
            return
        h = self.ic(x)
        if not h.strip():
            if self.out and self.out[-1] != '<div class="g"></div>' and x.strip("`aclr") == "":
                self.out.append('<div class="g"></div>')
            return
        bos = re.match("[ \u00a0]*", re.sub(r"^<span[^>]*>", "", h)).end()
        sinif = {"c": " c", "r": " r"}.get(self.hiza, "")
        # girintili satır alta kayınca aynı sütunda sürsün; ikonla başlayan maddede yazı ikonun sağında kalsın
        ilk = re.sub("<[^>]+>", "", h).lstrip()[:1]
        g = bos + (3 if afocms.genislik(ilk) == 2 else 2 if ilk == "•" else 0)
        stil = f' style="padding-left:{g}ch;text-indent:-{g}ch"' if g and not sinif and "<input" not in h and "<textarea" not in h else ""
        self.out.append(f'<div class="s{sinif}"{stil}>{h}</div>')

    def tablo_yaz(self):
        sat = [[c.strip() for c in s.strip().strip("|").split("|")] for s in self.tablo if s.strip()]
        self.tablo = None
        sat = [s for s in sat if not all(re.fullmatch(r":?-+:?", c or "-") for c in s)]
        if sat:
            self.out.append('<div class="tablo"><table>' + "".join(
                "<tr>" + "".join(f"<{t}>{self.ic(c)}</{t}>" for c in s) + "</tr>"
                for i, s in enumerate(sat) for t in ("th" if i == 0 else "td",)) + "</table></div>")

    def cevir(self, metin):
        for x in metin.split("\n"):
            self.satir(x.rstrip("\r"))
        if self.duz is not None:
            self.satir("`=")
        if self.tablo is not None:
            self.tablo_yaz()
        self.katla_kapat()
        h = "\n".join(self.out)
        return f'<form method="post">{h}</form>' if self.form else h


# ---------------- sayfa ----------------

def ad(hedef):
    h = adres(str(hedef)) or ""
    return "index" if h == "/" else unquote(h[1:]) if h.startswith("/") else ""


def gizli(a):
    return {a.get("yonetim_yol", "yonetim"), "yonetim", "sinyal"}      # sinyal: ziyaretçinin LoRa paketini ölçer


def yayinlanir(yol, a, dizin):
    if yol in gizli(a):
        return False
    if yol in MODULLER or YUVALAR.fullmatch(yol) or yol in ("index", a.get("yazilar_yol"), a.get("defter_yol")):
        return True
    return any(x.get("durum") == "yayinda" and (x.get("yol") == yol or yol in (x.get("eski_yollar") or [])) for x in dizin) \
        or any(ad(m.get("hedef")) == yol for m in a.get("menu") or [])


def calistir(p, ortam):
    """Sayfa betiğinin micron çıktısı; düz .mu ise dosyanın kendisi."""
    if not os.access(p, os.X_OK):
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read()
    env = {"PATH": os.environ.get("PATH", ""), "HOME": "/tmp", "TZ": os.environ.get("TZ", "Europe/Istanbul"), "AFO_WEB": "1", **ortam}
    with SIRA:
        return subprocess.run([sys.executable, p], capture_output=True, timeout=45, env=env, stdin=subprocess.DEVNULL).stdout.decode("utf-8", "replace")


def ortam(args, form, ip):
    """Adresteki ?v_x= ve formdaki f_x → NomadNet'in var_x / field_x değişkenleri."""
    o = {"link_id": hashlib.sha256(("web" + ip).encode()).hexdigest()[:32]}
    for d, on, yeni, n in ((args, "v_", "var_", 100), (form, "f_", "field_", 600)):
        for k in d:
            if re.fullmatch(on + r"[A-Za-z0-9_]{1,32}", k):
                o[yeni + k[2:]] = d[k].replace("\0", "")[:n]
    return o


CSS = """
:root{color-scheme:dark;--zemin:#0b0f0b;--kart:#121812;--cizgi:#26332a;--yazi:#dfe5df;--soluk:SOLUK;--v:VURGU;--link:VURGU;--b:BASLIK;
--iyi:#7bd8a5;--iyi-z:#12261b;--red:#ff9c93;--red-z:#3b1613;--orange:#ffb775;--orange-z:#38210c;--yellow:#f0d265;--yellow-z:#2f280c}
*{box-sizing:border-box}html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--zemin);color:var(--yazi);font:15px/1.6 ui-monospace,"DejaVu Sans Mono","Roboto Mono",Menlo,Consolas,monospace}
a{color:var(--link);text-underline-offset:4px;text-decoration-thickness:1px}a:focus-visible,button:focus-visible,summary:focus-visible{outline:2px solid var(--b);outline-offset:3px}
.ust{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:0 16px;border-bottom:1px solid var(--cizgi)}
.ust a{display:block;padding:14px 0;text-decoration:none;font-weight:700}.ust a+a{font-weight:400}
.govde{max-width:1060px;margin:auto;padding:0 16px}main{min-width:0;max-width:44rem;padding:26px 0 36px}
h1{color:var(--v);font-size:1.45rem;line-height:1.25;margin:0 0 20px}.alt{color:var(--soluk);margin:-14px 0 20px}
h2,h3,h4{color:var(--b);line-height:1.35;margin:28px 0 8px}h2{font-size:1.1rem}h3,h4{font-size:1rem}
.s{overflow-wrap:anywhere;white-space:pre-wrap}.s a{padding:3px 0}.c{text-align:center}.r{text-align:right}.g{height:.85em}
hr{border:0;border-top:1px solid var(--cizgi);margin:18px 0}pre{overflow-x:auto;background:var(--kart);border:1px solid var(--cizgi);border-radius:6px;padding:12px;margin:10px 0}
figure{margin:14px 0;text-indent:0}img{max-width:100%;height:auto;border-radius:6px}figcaption{color:var(--soluk);font-size:.9rem}
.tablo{overflow-x:auto}table{border-collapse:collapse}td,th{border:1px solid var(--cizgi);padding:6px 10px;text-align:left}th{color:var(--b)}
input,textarea{font:inherit;font-size:16px;color:var(--yazi);background:var(--kart);border:1px solid var(--soluk);border-radius:6px;padding:9px 11px;width:100%;max-width:32rem;display:block;margin:4px 0 10px}
input[size]{width:auto;max-width:100%}button{font:inherit;font-weight:700;background:var(--v);color:#0b0f0b;border:0;border-radius:6px;padding:10px 18px;cursor:pointer}
details{margin:12px 0}summary{cursor:pointer;color:var(--b);font-weight:700}
nav h2{margin:0 0 8px;font-size:1rem}nav{border-top:1px solid var(--cizgi);padding:22px 0 10px}nav ul{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:0 14px}
nav li a{display:flex;gap:9px;padding:10px 0;text-decoration:none;color:var(--yazi);line-height:1.35}nav li a:hover{color:var(--v)}nav a[aria-current]{color:var(--v);font-weight:700}nav span{flex:none;width:1.5em}
footer{border-top:1px solid var(--cizgi);color:var(--soluk);padding:16px 0 30px;font-size:.87rem;display:flex;flex-wrap:wrap;gap:6px 24px;justify-content:space-between}
@media(min-width:860px){.iki{display:grid;grid-template-columns:230px 1fr;gap:44px}nav{order:-1;border:0;padding:26px 0}nav ul{grid-template-columns:1fr}.ust a+a{display:none}.ust{padding:0 max(16px,calc((100vw - 1028px)/2))}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
"""


def kabuk(a, yol, baslik, govde, css="", yenile=0):
    t = afocms.TEMALAR.get(a.get("tema"), afocms.TEMALAR["yesil"])
    stil = CSS.replace("SOLUK", okunur(t["s"], oran=6)).replace("VURGU", okunur(t["v"])).replace("BASLIK", okunur(t["b"])) + css
    li = []
    for m in [{"etiket": "Ana Sayfa", "hedef": ":/page/index.mu"}] + (a.get("menu") or []):
        h, n = adres(str(m.get("hedef", ""))), ad(m.get("hedef", ""))
        if not h or n in gizli(a) or not afocms.sayfa_acik(m["hedef"]):
            continue
        sec = ' aria-current="page"' if n == yol else ""
        ik = "🏠" if n == "index" else afocms.ikon(m)
        li.append(f'<li><a href="{e(h)}"{sec}>' + (f"<span aria-hidden=\"true\">{e(ik)}</span>" if ik else "") + f"{e(afocms.buyuk_bas(m.get('etiket', '?')))}</a></li>")
    site = a.get("baslik") or "Afo Node"
    bas = f"{baslik} · {site}" if baslik and yol != "index" else site
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(bas)}</title>{f'<meta http-equiv="refresh" content="{yenile}">' if yenile else ''}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230b0f0b'/%3E%3Cpath d='M16 27V15M9 13a9 9 0 0 1 14 0M5 9a14 14 0 0 1 22 0' fill='none' stroke='%233f3' stroke-width='3' stroke-linecap='round'/%3E%3C/svg%3E">
<style>{stil}</style></head><body><header class="ust"><a href="/">{e(site)}</a><a href="#menu">Menü</a></header>
<div class="govde"><div class="iki"><main>
{govde}
</main><nav id="menu" aria-label="Menü"><h2>Menü</h2><ul>{"".join(li)}</ul></nav></div>
<footer><span>{e(a.get("alt_baslik") or "")}</span><a href="/admin">Yönetim</a></footer></div></body></html>"""


def acil(a):
    s = afocms.Sayfa({**a, "genislik": 4000})
    s.acil()
    return Micron().cevir("\n".join(s.satirlar)) if s.satirlar else ""


def goster(yol, a, dizin, o):
    """→ (html, durum kodu)"""
    p = os.path.realpath(os.path.join(afocms.PAGES, yol + ".mu"))
    if not yayinlanir(yol, a, dizin) or not p.startswith(os.path.realpath(afocms.PAGES) + os.sep) or not os.path.isfile(p):
        return kabuk(a, yol, "Sayfa bulunamadı", '<h1>Sayfa bulunamadı</h1><p>Bu adreste bir sayfa yok ya da kaldırılmış.</p><p><a href="/">Ana sayfaya dön</a></p>'), 404
    try:
        m = Micron()
        g = m.cevir(calistir(p, o))
        if not g.strip():
            raise RuntimeError("boş çıktı")
    except Exception as h:
        print("site:", yol, repr(h)[:200], flush=True)
        return kabuk(a, yol, "Sayfa açılamadı", '<h1>Sayfa açılamadı</h1><p>Bir dakika sonra yeniden dene.</p>'), 502
    return kabuk(a, yol, afocms.buyuk_bas(m.baslik.replace("I", "ı").replace("İ", "i").lower()), g), 200
