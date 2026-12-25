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
        yazi("Henüz veri yok", afo.SOLUK)
        P("")
        return None
    if simdi - e["z"] > ESKI[ad]:
        P(f"{GIR}`F{afo.KEHRIBAR}📴 Son veri {afo.ne_zaman(e['z'])}`f")
    return e["l"]


GIR = afo.NB * 2                  # başlığın altındaki maddelerin girintisi
YAZI = GIR + afo.NB * 3           # ikonun sağındaki yazı sütunu: alt satır ve notlar da burada başlar


def madde(ikon, t, alt="", kalin=True, renk=""):
    k = "`!" if kalin else ""
    ac, kapa = (f"`F{renk}", "`f") if renk else ("", "")
    for i, x in enumerate(textwrap.wrap(t, afo.W - 5)):
        P(f"{YAZI if i else GIR + ikon + ' '}{ac}{k}{x}{k}{kapa}")
    if alt:
        P(f"{YAZI}{alt}")


def yazi(t, renk=""):
    for x in textwrap.wrap(t, afo.W - 5):
        P(f"{YAZI}`F{renk}{x}`f" if renk else YAZI + x)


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
        madde(ik, f"{ad} uyarı: {', '.join(x['h']) or 'Hava olayı'}", f"`F{afo.SOLUK}{an(x['b'])} → {an(x['e'])}`f", renk=c)
        yazi(x["m"])
        P("")
    if not biz:
        madde("✅", "Karahallı için uyarı yok", kalin=False)
    for x in komsu:
        ik, c, ad = RENK[x["s"]]
        madde(ik, f"{', '.join(x['ilce'])}: {', '.join(x['h']).lower()}", kalin=False)
    if not biz or komsu:
        P("")

l = bolum("ates", "Yakında Yangın", "🔥")
if l is not None:
    l = [x for x in l if simdi - x["z"] < 30 * 3600]
    for x in l[:5]:
        yer = f"{x['yer']} yakını" if x["ykm"] <= 6 else f"En yakın yer {x['yer']}, {x['ykm']} km"
        madde("🔥", f"{x['km']} km {x['yon']}", f"`F{afo.SOLUK}{yer} · {afo.ne_zaman(x['z'])}`f")
    if len(l) > 5:
        yazi(f"… ve {len(l) - 5} yer daha", afo.SOLUK)
    if l:
        P("")
        yazi("Uydu sıcak nokta gördü. Anız ateşi ya da fabrika bacası da olabilir. Yangın görürsen 112.", afo.SOLUK)
    else:
        madde("✅", "50 km içinde yangın görünmüyor", kalin=False)
        yazi("Uydu günde birkaç kez geçer", afo.SOLUK)
    P("")

for ad, bas, ik, imge, bos in (("yerel", "Karahallı ve Uşak", "🏛️", "📌", "Son 30 günde duyuru yok"),
                               ("saglik", "Sağlık Uyarıları", "🩺", "🩺", "Sağlık Bakanlığı'ndan yeni uyarı yok")):
    l = bolum(ad, bas, ik)
    if l is None:
        continue
    for x in l:
        madde(imge, x["b"], f"`F{afo.SOLUK}{x['k']} · {time.strftime('%d.%m', time.localtime(x['z']))}`f")
    if not l:
        madde("✅", bos, kalin=False)
    P("")

l = bolum("dso", "Dünyada Salgın", "🦠")
if l is not None:
    for x in l:
        madde("🦠", x["h"] + (f" · {x['u']}" if x.get("u") else ""),
              f"`F{afo.SOLUK}{time.strftime('%d.%m', time.localtime(x['z']))}`f  `F{afo.YESIL}`[Oku »`:/page/us/{x['n']:02d}.mu]`f")
    P("")
    yazi("Kaynak: Dünya Sağlık Örgütü", afo.SOLUK)
afo.yenile("uyari")
afo.menu("uyari")
