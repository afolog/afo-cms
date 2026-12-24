"""İnternet sayfalarının kaynaklarına ulaşılıyor mu? 5 dakikada bir bakar, storage/cache/saglik.json yazar.
Ana sayfadaki İnternet satırı ve menüde gizleme bunu okur (afocms.internet_durum / sayfa_acik)."""
import json, os, threading, time, urllib.request

F = os.path.join(os.environ.get("CMS_DATA", "/data"), "cache", "saglik.json")
ARALIK, TEKRAR = 300, 20
KAYNAK = {      # sayfa: herhangi biri açılırsa sayfa çalışır (moduller/pages ile aynı kaynaklar)
    "hava": ["https://api.open-meteo.com/v1/forecast?latitude=38.68&longitude=29.41&current=temperature_2m"],
    "piyasa": ["https://www.tcmb.gov.tr/kurlar/today.xml", "https://finans.truncgil.com/today.json"],
    "deprem": ["https://deprem.afad.gov.tr/apiv2/event/filter?start={g}T00:00:00&end={g}T00:01:00&limit=1",
               "http://www.koeri.boun.edu.tr/scripts/lst0.asp"],
    "haber": ["https://feeds.bbci.co.uk/turkce/rss.xml", "https://rss.dw.com/rdf/rss-tur-all",
              "https://www.ntv.com.tr/gundem.rss"],
}


def acilir(url):
    url = url.replace("{g}", time.strftime("%Y-%m-%d", time.gmtime()))
    try:
        r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AfoNode"})
        with urllib.request.urlopen(r, timeout=8) as y:
            y.read(1)
        return True
    except Exception:
        return False


def bak(sayfalar):
    d = {}
    ip = [threading.Thread(target=lambda s=s: d.__setitem__(s, any(acilir(u) for u in KAYNAK[s])), daemon=True)
          for s in sayfalar]
    for t in ip:
        t.start()
    for t in ip:
        t.join(40)
    return {s: d.get(s, False) for s in sayfalar}


def kontrol():
    d = bak(KAYNAK)
    kapali = [s for s in d if not d[s]]
    if kapali:                      # anlık takılmada menü oynamasın: kapalı görünene bir daha bak
        time.sleep(TEKRAR)
        d.update(bak(kapali))
    d["z"] = time.time()
    os.makedirs(os.path.dirname(F), exist_ok=True)
    with open(F + ".tmp", "w") as f:
        json.dump(d, f)
    os.replace(F + ".tmp", F)
    return d


def baslat():
    def dongu():
        while True:
            try:
                kontrol()
            except Exception as e:
                print("sağlık kontrolü:", e, flush=True)
            time.sleep(ARALIK)
    threading.Thread(target=dongu, daemon=True, name="saglik").start()
