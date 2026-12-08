#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
P = print
P(f"#!c={afo.onbellek(3600)}")
afo.ana("LoRa ayarları")
P(f"`F{afo.SOLUK}RNode'unu bu değerlere getir:`f")
P("")
afo.satir("Frekans", "869.525 MHz", "📻")
afo.satir("Bant", "250 kHz", "📏")
afo.satir("SF", "9", "🔢")
afo.satir("CR", "4/5", "🧮")
afo.satir("Güç", "en fazla 22 dBm", "⚡")
P("")
afo.metin("⏱️ Hız yaklaşık 3.5 kbps. Bu bantta yayın süresi sınırı %10.")
afo.menu("ag")
