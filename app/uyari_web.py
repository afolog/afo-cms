"""Sitedeki Uyarılar sayfası: https://rns.afo/uyari  (veri: uyarilar.py → cache/uyari.json, çerçeve: site_web.kabuk)"""
import math, time
from html import escape as e

import uyarilar as U

RENK = {"red": "Kırmızı", "orange": "Turuncu", "yellow": "Sarı"}
ESKI = {"mgm": 2, "ates": 4, "yerel": 12, "saglik": 12, "dso": 24}      # saat
AYLAR = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()

CSS = """
section{border-top:1px solid var(--cizgi);padding-top:20px;margin-top:22px}section h2{margin:0 0 10px}main ul{list-style:none;margin:0;padding:0}
.durum{border-radius:12px;padding:18px 16px;background:var(--iyi-z);color:var(--iyi)}.durum b{display:block;font-size:1.3rem;line-height:1.25}
.durum p{margin:6px 0 0;color:var(--yazi)}.durum p.s{font-weight:600}
.red{background:var(--red-z);color:var(--red)}.orange{background:var(--orange-z);color:var(--orange)}.yellow{background:var(--yellow-z);color:var(--yellow)}
.durum+.durum{margin-top:10px}.komsu{margin:10px 2px 0;color:var(--soluk)}
main li{padding:10px 0;border-top:1px solid var(--cizgi)}main li:first-child{border-top:0;padding-top:0}main li:last-child{padding-bottom:0}
small,.not{color:var(--soluk);font-size:.875rem}.not{margin:12px 0 0}li small{display:block}li a{white-space:normal}li small a{white-space:nowrap}
summary{cursor:pointer;font-weight:600}details{margin:0}summary{color:var(--yazi)}details p{margin:8px 0}summary small{font-weight:400;padding-left:1.1em}
.eski{color:var(--orange);font-size:.875rem;margin:0 0 10px}.bos{margin:0;color:var(--iyi)}
.yangin{display:grid;gap:16px}@media(min-width:560px){.yangin{grid-template-columns:260px 1fr;align-items:start}}
svg{width:100%;max-width:300px;margin:auto;display:block}svg text{fill:var(--soluk);font:9px ui-monospace,monospace;text-anchor:middle}
svg .halka{fill:none;stroke:var(--soluk);opacity:.45}svg .yer{fill:var(--soluk)}svg .ates{fill:var(--red);stroke:var(--zemin);stroke-width:2}svg .biz{fill:var(--link)}svg .bt{fill:var(--yazi);font-weight:600}
svg .k{fill:var(--b);font-weight:700;font-size:12px}svg .bak{fill:var(--yazi);display:none}svg.acik .bak{display:block}
#pusula{display:block;margin:10px auto 0;padding:8px 14px;background:none;color:var(--link);border:1px solid var(--soluk);font-weight:400}#pusula[hidden]{display:none}#pusula-not{text-align:center}
.ok{display:inline-block;margin-left:.7em;color:var(--red);font-size:1.25em;line-height:1}.ok[hidden]{display:none}
.kaynak{margin:26px 0 0;color:var(--soluk);font-size:.87rem}
"""


def an(z):
    t, n = time.localtime(z), time.localtime()
    fark = (time.mktime(n[:3] + (12, 0, 0, 0, 0, -1)) - time.mktime(t[:3] + (12, 0, 0, 0, 0, -1))) / 86400
    gun = {0: "bugün", 1: "dün", -1: "yarın"}.get(round(fark), f"{t.tm_mday} {AYLAR[t.tm_mon - 1]}")
    return f"{gun} {t.tm_hour:02d}:{t.tm_min:02d}"


def gun(z):
    t = time.localtime(z)
    return f"{t.tm_mday} {AYLAR[t.tm_mon - 1]}"


def link(u, yazi):
    return f'<a href="{e(u)}" rel="noopener noreferrer">{e(yazi)}</a>' if str(u).startswith(("https://", "http://")) else e(yazi)


def eski(d, ad):
    z = (d.get(ad) or {}).get("z") or 0
    if not z:
        return '<p class="eski">Henüz veri gelmedi.</p>'
    return f'<p class="eski">Yenilenemedi, son veri: {an(z)}</p>' if time.time() - z > ESKI[ad] * 3600 else ""


def hava(d):
    z = (d.get("mgm") or {}).get("z") or 0
    l = [x for x in (d.get("mgm") or {}).get("l", []) if x["e"] > time.time()]
    out = [f'<div class="durum {x["s"]}"><b>{RENK[x["s"]]} uyarı: {e(", ".join(x["h"]) or "Hava olayı")}</b>'
           f'<p class="s">{an(x["b"])} – {an(x["e"])}</p><p>{e(x["m"])}</p></div>' for x in l if x["biz"]]
    if not out and z:
        out = ['<div class="durum"><b>Karahallı için hava uyarısı yok</b></div>']
    komsu = "".join(f'<p class="komsu">{RENK[x["s"]]} uyarı, {e(", ".join(x["ilce"]))}: {e(", ".join(x["h"]).lower())}, {an(x["e"])} saatine kadar</p>'
                    for x in l if not x["biz"])
    return eski(d, "mgm") + "".join(out) + komsu


def aci(a, b):
    """Karahallı'dan noktaya yön: kuzeyden saat yönünde derece."""
    return round(math.degrees(math.atan2((b - U.LON) * math.cos(math.radians(U.LAT)), a - U.LAT)) % 360)


def harita(l):
    """Karahallı merkezli, 50 km yarıçaplı kroki. #don grubunu telefonun pusulası çevirir (static/pusula.js)."""
    R = 128
    xy = lambda a, b: (150 + (b - U.LON) * 111.32 * math.cos(math.radians(U.LAT)) * R / U.KM, 150 - (a - U.LAT) * 110.9 * R / U.KM)
    yaz = lambda x, y, t, dy=-5, c="": f'<text{c} data-x="{x:.1f}" data-y="{y:.1f}" x="{x:.1f}" y="{y + dy:.1f}">{t}</text>'
    s = ['<svg id="kroki" viewBox="4 0 292 296" role="img" aria-label="Karahallı çevresinde 50 km içindeki sıcak noktalar">',
         '<path class="bak" d="M150 3l7 13h-14z"/>']
    s += [f'<circle class="halka" cx="150" cy="150" r="{R * k / 50:.0f}"/><text x="150" y="{150 + R * k / 50 + 11:.0f}">{k} km</text>' for k in (25, 50)]
    s.append('<g id="don">' + yaz(150, 26, "K", 3, ' class="k"'))
    for ad in ("Uşak", "Banaz", "Sivaslı", "Ulubey", "Çivril", "Çal", "Güney"):
        x, y = xy(*U.YER[ad])
        s.append(f'<circle class="yer" cx="{x:.1f}" cy="{y:.1f}" r="2"/>' + yaz(x, y, ad))
    for f in l:
        if "a" in f:
            x, y = xy(f["a"], f["b"])
            s.append(f'<circle class="ates" cx="{x:.1f}" cy="{y:.1f}" r="6"/>')
    s.append('</g><circle class="biz" cx="150" cy="150" r="4"/><text class="bt" x="150" y="166">Karahallı</text></svg>')
    return "".join(s)


def yangin(d):
    v = d.get("ates") or {}
    l = [x for x in v.get("l", []) if time.time() - x["z"] < 30 * 3600]
    if not v.get("z"):
        return eski(d, "ates")
    if not l:
        return eski(d, "ates") + '<p class="bos">50 km içinde yangın görünmüyor.</p><p class="not">Uydular günde birkaç kez geçer.</p>'
    li = []
    for x in l:
        yer = f"{x['yer']} yakını" if x["ykm"] <= 6 else f"en yakın yer {x['yer']}, {x['ykm']} km"
        h = f' · <a href="https://www.openstreetmap.org/?mlat={x["a"]}&amp;mlon={x["b"]}#map=13/{x["a"]}/{x["b"]}" rel="noopener noreferrer">Haritada aç</a>' if "a" in x else ""
        ok = f'<span class="ok" data-aci="{aci(x["a"], x["b"])}" aria-hidden="true" hidden>↑</span>' if "a" in x else ""
        li.append(f'<li><b>{x["km"]} km {e(x["yon"])}{ok}</b><small>{e(yer)} · {an(x["z"])}{h}</small></li>')
    return (eski(d, "ates") + f'<div class="yangin"><div>{harita(l)}<button type="button" id="pusula" hidden></button>'
            f'<p class="not" id="pusula-not" hidden>Yukarısı baktığın yön, oklar yangına doğru. Karahallı’dayken doğrudur.</p></div><ul>{"".join(li)}</ul></div>'
            '<p class="not">Uydunun gördüğü sıcak noktalardır. Anız ateşi ya da fabrika bacası da olabilir. Yangın görürsen 112’yi ara.</p><script src="/static/pusula.js" defer></script>')


def duyuru(d, ad, bos):
    l = (d.get(ad) or {}).get("l", [])
    if not l:
        return eski(d, ad) + (f'<p class="bos">{bos}</p>' if (d.get(ad) or {}).get("z") else "")
    return eski(d, ad) + "<ul>" + "".join(f'<li>{link(x["u"], x["b"])}<small>{e(x["k"])} · {gun(x["z"])}</small></li>' for x in l) + "</ul>"


def salgin(d):
    li = []
    for x in (d.get("dso") or {}).get("l", []):
        ad = x["h"] + (f" · {x['u']}" if x.get("u") else "")
        asil = f"https://www.who.int/emergencies/disease-outbreak-news/item/{x['id']}" if "-DON" in x["id"] else "https://www.who.int/emergencies/disease-outbreak-news"
        li.append(f'<li><details><summary>{e(ad)}<small>{gun(x["z"])}</small></summary><p>{e(x.get("m") or "Bu bildirimin özeti yok.")}</p>'
                  f'<p><small>{"Otomatik çeviridir, hata olabilir." if x.get("tr") else "Çeviri henüz yapılamadı."} Aslı: {link(asil, x["o"])}</small></p></details></li>')
    return eski(d, "dso") + (f'<ul>{"".join(li)}</ul>' if li else "")


def govde(d):
    son = max([(d.get(k) or {}).get("z") or 0 for k in U.IS] or [0])
    return f"""<h1>UYARILAR</h1><p class="alt">{"Son güncelleme " + an(son) if son else "Veri bekleniyor"}</p>
{hava(d)}
<section><h2>Yakında yangın</h2>{yangin(d)}</section>
<section><h2>Karahallı ve Uşak duyuruları</h2>{duyuru(d, "yerel", "Son 30 günde duyuru yok.")}</section>
<section><h2>Sağlık uyarıları</h2>{duyuru(d, "saglik", "Sağlık Bakanlığı’ndan yeni uyarı yok.")}</section>
<section><h2>Dünyada salgın</h2>{salgin(d)}</section>
<p class="kaynak">Resmî site değildir, bilgiler gecikebilir. Acil durumda 112.<br>Kaynaklar: Meteoroloji Genel Müdürlüğü, NASA FIRMS, Uşak Valiliği, Karahallı Kaymakamlığı, Sağlık Bakanlığı, Dünya Sağlık Örgütü.</p>"""
