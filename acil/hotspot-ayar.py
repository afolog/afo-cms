#!/usr/bin/env python3
"""Ev Wi-Fi'ının ad ve şifresini netplan'ın ürettiği dosyadan okuyup hotspot ayarlarını yazar.
Kullanım (kur-acil.sh çağırır): hotspot-ayar.py ARAYUZ SUNUCU_IP T3_IP [T3_MAC]"""
import os, re, subprocess, sys

HEDEF = os.environ.get("ACIL_HEDEF", "/etc/acil-hotspot")
WPA = os.environ.get("ACIL_WPA", "/run/netplan/wpa-{}.conf")


def metin(v):
    """wpa_supplicant değeri: "abc", P"abc" (kaçışlı) ya da onaltılık."""
    if v.startswith('P"') and v.endswith('"'):
        return re.sub(rb'\\(["\\])', rb"\1", v[2:-1].encode())
    if v.startswith('"') and v.endswith('"'):
        return v[1:-1].encode()
    return bytes.fromhex(v)


def aglar(yol):
    out = []
    for blok in re.findall(r"network=\{\n(.*?)\n\}", open(yol, encoding="utf-8").read(), re.S):
        a = dict(l.strip().split("=", 1) for l in blok.splitlines() if "=" in l)
        if "ssid" in a and "psk" in a:
            out.append((metin(a["ssid"]), a["psk"]))
    return out


def bagli(arayuz):
    try:
        o = subprocess.run(["iw", "dev", arayuz, "link"], capture_output=True, text=True).stdout
        return re.search(r"^\s*SSID: (.*)$", o, re.M).group(1).encode()
    except Exception:
        return None


def yaz(ad, icerik):
    p = os.path.join(HEDEF, ad)
    with open(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(icerik)
    os.chmod(p, 0o600)


def main():
    arayuz, ip, t3_ip = sys.argv[1:4]
    t3_mac = sys.argv[4] if len(sys.argv) > 4 else ""
    try:
        liste = aglar(WPA.format(arayuz))
    except OSError as e:
        sys.exit(f"Netplan Wi-Fi ayarı okunamadı: {e}")
    if not liste:
        sys.exit("Netplan'da şifreli ev Wi-Fi'ı bulunamadı")
    simdiki = bagli(arayuz)
    ssid, psk = next((x for x in liste if x[0] == simdiki), liste[0])
    anahtar = f"wpa_psk={psk}" if re.fullmatch(r"[0-9a-fA-F]{64}", psk) else f"wpa_passphrase={metin(psk).decode()}"
    os.makedirs(HEDEF, mode=0o700, exist_ok=True)
    yaz("hostapd.conf", f"""# kur-acil.sh yazar, elle düzenleme
interface={arayuz}
driver=nl80211
ssid2={ssid.hex()}
utf8_ssid=1
hw_mode=g
channel=6
ieee80211n=1
wmm_enabled=1
auth_algs=1
wpa=2
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
{anahtar}
""")
    ag = ip.rsplit(".", 1)[0]
    yaz("dnsmasq.conf", f"""# kur-acil.sh yazar, elle düzenleme
interface={arayuz}
except-interface=lo
bind-dynamic
no-resolv
no-hosts
address=/afo/{ip}
dhcp-authoritative
dhcp-range={ag}.100,{ag}.199,255.255.255.0,12h
dhcp-option=option:router,{ip}
dhcp-option=option:dns-server,{ip}
dhcp-leasefile=/run/acil-hotspot.leases
""" + (f"dhcp-host={t3_mac},{t3_ip}\n" if t3_mac else ""))
    print(f'Hotspot hazır: ad "{ssid.decode("utf-8", "replace")}" (ev Wi-Fi\'ı ile aynı), 2.4 GHz, sunucu {ip}')


main()
