#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
import sys, os, json, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
SEHIR = "Uşak"
LAT, LON = 38.68, 29.41
CACHE = os.path.join(ST, "cache", "hava.json")
URL = ("https://api.open-meteo.com/v1/forecast"
       f"?latitude={LAT}&longitude={LON}&timezone=auto&forecast_days=3"
       "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m"
       "&daily=temperature_2m_max,temperature_2m_min,weather_code")
GUN = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
NB = afo.NB


def veri():
    try:
        if time.time() - os.path.getmtime(CACHE) < 600 or not afo.acik("hava"):
            return json.load(open(CACHE)), False
    except Exception:
        pass
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "AfoNode/1.0"})
        d = json.load(urllib.request.urlopen(req, timeout=6))
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(d, open(CACHE, "w"))
        return d, False
    except Exception:
        try:
            return json.load(open(CACHE)), True
        except Exception:
            return None, True


def durum(c):
    if c == 0: return "☀️", "Açık"
    if c == 1: return "🌤️", "Az bulutlu"
    if c == 2: return "⛅", "Parçalı bulutlu"
    if c == 3: return "☁️", "Kapalı"
    if c in (45, 48): return "🌫️", "Sisli"
    if 51 <= c <= 57: return "🌦️", "Çisenti"
    if 61 <= c <= 67: return "🌧️", "Yağmurlu"
    if 71 <= c <= 77: return "🌨️", "Karlı"
    if 80 <= c <= 82: return "🌧️", "Sağanak"
    if c in (85, 86): return "🌨️", "Kar sağanağı"
    if c >= 95: return "⛈️", "Fırtına"
    return "❔", "?"


d, eski = veri()
P = print
P("#!c=0")
afo.uyari("hava")
afo.ana("Hava Durumu", "hava")
P(f"`F{afo.SOLUK}📍 {SEHIR}`f")
P("")
if not d:
    P(f"`F{afo.KEHRIBAR}Veri alınamadı`f")
else:
    c = d["current"]
    ik, ad = durum(c["weather_code"])
    P(f"{ik} `F{afo.YESIL}`!{c['temperature_2m']:.0f}°C`!`f `!{ad}`!")
    P("")
    afo.satir("Hissedilen", f"{c['apparent_temperature']:.0f}°C", "🌡️")
    afo.satir("Nem", f"%{c['relative_humidity_2m']:.0f}", "💧")
    afo.satir("Rüzgar", f"{c['wind_speed_10m']:.0f} km/s", "💨")
    P("")
    afo.baslik("3 gün", "📅")
    dl = d["daily"]
    for i, t in enumerate(dl["time"]):
        gun = "Bugün" if i == 0 else GUN[time.strptime(t, "%Y-%m-%d").tm_wday]
        ik, ad = durum(dl["weather_code"][i])
        sic = f"{dl['temperature_2m_min'][i]:.0f}/{dl['temperature_2m_max'][i]:.0f}°C"
        P(f"{ik} `!{gun}`!{NB * (6 - len(gun))}`F{afo.YESIL}{sic}`f{NB * max(1, 9 - len(sic))}`F{afo.SOLUK}{ad}`f")
    P("")
    try:
        olcum = afo.ne_zaman(time.mktime(time.strptime(c["time"], "%Y-%m-%dT%H:%M")))
    except Exception:
        olcum = c.get("time", "")[-5:]
    P(f"`F{afo.SOLUK}🕒 Ölçüm {olcum}" + (" · eski veri" if eski else "") + "`f")
afo.yenile("hava")
afo.menu("hava")
