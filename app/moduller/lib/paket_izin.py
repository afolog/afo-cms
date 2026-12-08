#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
# NomadNet paket dosyalarının .allowed betiği: süresi dolmamış indirme izinlerinin kimliklerini yazar.
#  - "hizli": Paketler sayfasını Wi-Fi/TCP'den (kimliğiyle) açan, 30 dk
#  - "yonetici": node yönetim sayfasından şifreyle izin alan, 3 saat (LoRa'dan da)
import os, json, time
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
F = os.path.join(ST, "cms", "paket-izin.json")


def oku():
    try:
        d = json.load(open(F))
    except Exception:
        return {}
    simdi = time.time()
    return {k: v for k, v in d.items() if isinstance(v, dict) and v.get("bitis", 0) > simdi and len(k) == 32}


def ver(kimlik, tur, saniye):
    d = oku()
    eski = d.get(kimlik)
    bitis = time.time() + saniye
    if eski and eski.get("tur") == "yonetici" and tur == "hizli":
        return eski                      # yönetici izni daha güçlü, bozma
    d[kimlik] = {"tur": tur, "bitis": max(bitis, eski["bitis"]) if eski and eski.get("tur") == tur else bitis}
    tmp = F + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f)
    os.replace(tmp, F)
    return d[kimlik]


def al(kimlik, tur=None):
    d = oku()
    if tur is None:
        d.pop(kimlik, None)
    elif d.get(kimlik, {}).get("tur") == tur:
        d.pop(kimlik)
    tmp = F + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f)
    os.replace(tmp, F)


if __name__ == "__main__":
    for k in oku():
        print(k)
