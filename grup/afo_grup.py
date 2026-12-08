#!/usr/bin/env python3
"""Afo Grup — LXMF grup sohbeti botu.

Columba / Sideband / MeshChat'te normal bir kişi gibi görünür ("Afo Grup").
Ona yazılan mesaj, gönderenin adıyla tüm üyelere iletilir.
İlk mesajı atan otomatik üye olur.

Komutlar:  /yardim  /uyeler  /ad Yeni Ad  /ayril
Ulaşılamayan üyeye mesaj sunucudaki Afo Relay'e (propagation node) bırakılır;
telefon senkron yapınca alır.

Çalıştırma: rnsd paylaşımlı örneği açıkken, afo kullanıcısıyla (systemd: afo-grup).
"""
import os, sys, json, time, threading, argparse
import RNS
import LXMF

AD = "Afo Grup"
KOK = os.path.expanduser("~/.afo-grup")
UYE_F = os.path.join(KOK, "uyeler.json")
KIMLIK_F = os.path.join(KOK, "kimlik")
NOMAD_KIMLIK = os.path.expanduser("~/.nomadnetwork/storage/identity")
DUYURU_ARALIK = 30 * 60          # 30 dk'da bir duyuru
MAKS_UZUNLUK = 600               # LoRa'yı korumak için
DAKIKA_SINIR = 6                 # kişi başı dakikada en fazla mesaj

YARDIM = (f"📢 {AD}\n"
          "Buraya yazdığın her mesaj gruptaki herkese gider.\n\n"
          "/uyeler  → üye listesi\n"
          "/ad Ali  → gruptaki adını değiştir\n"
          "/ayril   → gruptan çık (tekrar yazınca geri girersin)\n"
          "/yardim  → bu mesaj")

kilit = threading.Lock()
uyeler = {}          # hash_hex -> {"ad": str, "katilma": ts, "son": ts}
hiz = {}             # hash_hex -> [zamanlar]
router = None
kaynak = None
relay = None


def kaydet():
    tmp = UYE_F + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(uyeler, f, ensure_ascii=False, indent=1)
    os.replace(tmp, UYE_F)


def kisa(h):
    return h[:6]


def duyurulan_ad(hh):
    try:
        return LXMF.display_name_from_app_data(RNS.Identity.recall_app_data(bytes.fromhex(hh)))
    except Exception:
        return None


def ad(hh):
    u = uyeler.get(hh, {})
    return u.get("ad") or duyurulan_ad(hh) or kisa(hh)


def gonder(hh, metin, baslik=""):
    h = bytes.fromhex(hh)
    kimlik = RNS.Identity.recall(h)
    if kimlik is None:
        RNS.Transport.request_path(h)
        # yol gelince tekrar dene; gelmezse relay'e bırak
        def sonra():
            for _ in range(20):
                time.sleep(3)
                if RNS.Identity.recall(h):
                    gonder(hh, metin, baslik)
                    return
            RNS.log(f"{kisa(hh)} kimliği bilinmiyor, mesaj atlanıyor", RNS.LOG_WARNING)
        threading.Thread(target=sonra, daemon=True).start()
        return
    hedef = RNS.Destination(kimlik, RNS.Destination.OUT, RNS.Destination.SINGLE, "lxmf", "delivery")
    m = LXMF.LXMessage(hedef, kaynak, metin, baslik, desired_method=LXMF.LXMessage.OPPORTUNISTIC)

    def olmadi(msg):
        if relay and msg.desired_method != LXMF.LXMessage.PROPAGATED:
            m2 = LXMF.LXMessage(hedef, kaynak, metin, baslik, desired_method=LXMF.LXMessage.PROPAGATED)
            router.handle_outbound(m2)
            RNS.log(f"{kisa(hh)} ulaşılamadı, Afo Relay'e bırakıldı", RNS.LOG_NOTICE)
    m.register_failed_callback(olmadi)
    router.handle_outbound(m)


def herkese(metin, haric=None):
    with kilit:
        hedefler = [h for h in uyeler if h != haric]
    for h in hedefler:
        gonder(h, metin)


def gelen(mesaj):
    hh = RNS.hexrep(mesaj.source_hash, delimit=False)
    metin = (mesaj.content_as_string() or "").strip()
    if not metin:
        return
    simdi = time.time()
    yeni = False
    with kilit:
        if hh not in uyeler:
            uyeler[hh] = {"ad": None, "katilma": int(simdi), "son": int(simdi)}
            yeni = True
        uyeler[hh]["son"] = int(simdi)
        l = [t for t in hiz.get(hh, []) if simdi - t < 60]
        l.append(simdi)
        hiz[hh] = l
        kaydet()
    if len(hiz[hh]) > DAKIKA_SINIR:
        if len(hiz[hh]) == DAKIKA_SINIR + 1:
            gonder(hh, "⏳ Çok hızlı yazıyorsun; LoRa'yı tıkamamak için 1 dk bekle.")
        return

    if yeni:
        isim = uyeler[hh].get("ad") or duyurulan_ad(hh)
        gonder(hh, (f"👋 Hoş geldin {isim}!" if isim else "👋 Hoş geldin!") + "\n\n" + YARDIM)
        herkese(f"➕ {ad(hh)} gruba katıldı.", haric=hh)
        if metin.lower() in ("/yardim", "/yardım", "/katil", "/katıl", "merhaba"):
            return

    k = metin.lower()
    if k in ("/yardim", "/yardım", "/help"):
        gonder(hh, YARDIM)
    elif k in ("/uyeler", "/üyeler"):
        with kilit:
            l = sorted(uyeler, key=lambda x: -uyeler[x].get("son", 0))
        gonder(hh, f"👥 {len(l)} üye\n" + "\n".join("• " + ad(x) for x in l))
    elif k.startswith("/ad"):
        yeni_ad = " ".join(metin[3:].split())[:24]
        if not yeni_ad:
            gonder(hh, f"Adın: {ad(hh)}\nDeğiştirmek için: /ad Yeni Ad")
            return
        eski = ad(hh)
        with kilit:
            uyeler[hh]["ad"] = yeni_ad
            kaydet()
        gonder(hh, f"✅ Adın artık: {yeni_ad}")
        herkese(f"✏️ {eski} → {yeni_ad}", haric=hh)
    elif k in ("/ayril", "/ayrıl", "/cik", "/çık"):
        a = ad(hh)
        with kilit:
            uyeler.pop(hh, None)
            kaydet()
        gonder(hh, "👋 Gruptan çıktın. Tekrar yazarsan geri girersin.")
        herkese(f"➖ {a} gruptan ayrıldı.")
    elif k.startswith("/"):
        gonder(hh, "Bilinmeyen komut.\n\n" + YARDIM)
    else:
        if len(metin) > MAKS_UZUNLUK:
            metin = metin[:MAKS_UZUNLUK] + "…"
        herkese(f"{ad(hh)}: {metin}", haric=hh)


def main():
    global router, kaynak, relay, uyeler
    p = argparse.ArgumentParser()
    p.add_argument("--duyur", action="store_true", help="hemen duyuru yap ve çık")
    a = p.parse_args()
    os.makedirs(KOK, exist_ok=True)
    os.chmod(KOK, 0o700)
    try:
        uyeler = json.load(open(UYE_F, encoding="utf-8"))
    except Exception:
        uyeler = {}

    RNS.Reticulum(require_shared_instance=True, loglevel=RNS.LOG_NOTICE)
    if os.path.isfile(KIMLIK_F):
        kimlik = RNS.Identity.from_file(KIMLIK_F)
    else:
        kimlik = RNS.Identity()
        kimlik.to_file(KIMLIK_F)

    router = LXMF.LXMRouter(storagepath=os.path.join(KOK, "lxmf"))
    kaynak = router.register_delivery_identity(kimlik, display_name=AD)
    router.register_delivery_callback(gelen)

    # Sunucudaki Afo Relay (NomadNet'in propagation node'u)
    try:
        nk = RNS.Identity.from_file(NOMAD_KIMLIK)
        relay = RNS.Destination.hash(nk, "lxmf", "propagation")
        router.set_outbound_propagation_node(relay)
        RNS.log(f"Afo Relay: {RNS.prettyhexrep(relay)}", RNS.LOG_NOTICE)
    except Exception as e:
        relay = None
        RNS.log(f"Afo Relay bulunamadı ({e}); ulaşılamayan üyelere mesaj bırakılamaz", RNS.LOG_WARNING)

    RNS.log(f"{AD} adresi: {RNS.prettyhexrep(kaynak.hash)} · {len(uyeler)} üye", RNS.LOG_NOTICE)
    with open(os.path.join(KOK, "adres.txt"), "w") as f:
        f.write(RNS.hexrep(kaynak.hash, delimit=False) + "\n")
    router.announce(kaynak.hash)
    if a.duyur:
        time.sleep(3)
        return
    while True:
        time.sleep(DUYURU_ARALIK)
        router.announce(kaynak.hash)


if __name__ == "__main__":
    main()
