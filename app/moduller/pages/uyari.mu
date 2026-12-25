#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
# Veriyi panel toplar (uyarilar.py → cache/uyari.json); sayfa ağa çıkmaz, internet kesilince de son bilgiyi gösterir.
import sys, os, json, time, textwrap
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
P, simdi = print, time.time()
RENK = {"red": ("🔴", "f44", "Kırmızı"), "orange": ("🟠", "fa0", "Turuncu"), "yellow": ("🟡", "ee3", "Sarı")}
ESKI = {"mgm": 2 * 3600, "ates": 4 * 3600, "yerel": 12 * 3600, "saglik": 12 * 3600, "dso": 24 * 3600}
try:
    veri = json.load(open(os.path.join(ST, "cache", "uyari.json"), encoding="utf-8"))
except Exception:
    veri = {}


def bolum(ad, baslik, ikon):
    """Başlığı yazar; veri hiç gelmediyse None, geldiyse listeyi döndürür."""
    e = veri.get(ad) or {}
    afo.baslik(baslik, ikon)
    if not e.get("z"):
        afo.soluk("Henüz veri yok")
        P("")
        return None
    if simdi - e["z"] > ESKI[ad]:
        P(f"`F{afo.KEHRIBAR}📴 Son veri {afo.ne_zaman(e['z'])}`f")
    return e["l"]


def madde(ikon, t, alt):
    s = textwrap.wrap(t, afo.W - 3)
    P(f"{ikon} `!{s[0]}`!")
    for x in s[1:]:
        P(f"   `!{x}`!")
    P(f"   {alt}")


def an(z):
    return time.strftime("%d.%m %H:%M", time.localtime(z))


P("#!c=0")
afo.ana("Uyarılar", "uyari")

l = bolum("mgm", "Hava Uyarısı", "🌩️")
if l is not None:
    l = [x for x in l if x["e"] > simdi]
    biz, komsu = [x for x in l if x["biz"]], [x for x in l if not x["biz"]]
    for x in biz:
        ik, c, ad = RENK[x["s"]]
        P(f"{ik} `F{c}`!{ad} uyarı: {', '.join(x['h']) or 'Hava olayı'}`!`f")
        P(f"   `F{afo.SOLUK}{an(x['b'])} → {an(x['e'])}`f")
        afo.metin(x["m"])
        P("")
    if not biz:
        P("✅ Karahallı için uyarı yok")
    for x in komsu:
        ik, c, ad = RENK[x["s"]]
        for i, s in enumerate(textwrap.wrap(f"{', '.join(x['ilce'])}: {', '.join(x['h']).lower()}", afo.W - 3)):
            P(f"{ik if not i else '  '} {s}")
    if not biz or komsu:
        P("")

l = bolum("ates", "Yakında Yangın", "🔥")
if l is not None:
    l = [x for x in l if simdi - x["z"] < 30 * 3600]
    for x in l[:5]:
        yer = f"{x['yer']} yakını" if x["ykm"] <= 6 else f"En yakın yer {x['yer']}, {x['ykm']} km"
        madde("🔥", f"{x['km']} km {x['yon']}", f"`F{afo.SOLUK}{yer} · {afo.ne_zaman(x['z'])}`f")
    if len(l) > 5:
        afo.soluk(f"… ve {len(l) - 5} yer daha")
    if l:
        afo.soluk("Uydu sıcak nokta gördü. Anız ateşi ya da fabrika bacası da olabilir. Yangın görürsen 112.")
    else:
        P("✅ 50 km içinde yangın görünmüyor")
        afo.soluk("Uydu günde birkaç kez geçer")
    P("")

for ad, bas, ik, imge, bos in (("yerel", "Karahallı ve Uşak", "🏛️", "📌", "Son 30 günde duyuru yok"),
                               ("saglik", "Sağlık Uyarıları", "🩺", "🩺", "Sağlık Bakanlığı'ndan yeni uyarı yok")):
    l = bolum(ad, bas, ik)
    if l is None:
        continue
    for x in l:
        madde(imge, x["b"], f"`F{afo.SOLUK}{x['k']} · {time.strftime('%d.%m', time.localtime(x['z']))}`f")
    if not l:
        P(f"✅ {bos}" if ad == "saglik" else bos)
    P("")

l = bolum("dso", "Dünyada Salgın", "🦠")
if l is not None:
    for x in l:
        madde("🦠", x["h"] + (f" · {x['u']}" if x.get("u") else ""),
              f"`F{afo.SOLUK}{time.strftime('%d.%m', time.localtime(x['z']))}`f  `F{afo.YESIL}`[Oku »`:/page/us/{x['n']:02d}.mu]`f")
    afo.soluk("Kaynak: Dünya Sağlık Örgütü")
afo.yenile("uyari")
afo.menu("uyari")
