#!/usr/bin/env python3
# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
ST = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ST, "lib"))
import afo
P = print
P(f"#!c={afo.onbellek(3600)}")
afo.ana("Hakkında")
afo.metin("🛰️ Afo Node, Karahallı'da 7/24 açık bir Reticulum node'u. İnternet olmasa da LoRa üzerinden ulaşılabilir.")
P("")
afo.metin("📨 Mesajları bekletip iletir, paket taşır ve bu sayfaları yayınlar.")
P("")
afo.baslik("Nasıl bağlanırım?", "🔌")
afo.metin("1️⃣ RNode'unu LoRa ayarları sayfasındaki değerlere getir.")
afo.metin("2️⃣ Columba ya da Sideband ile bu node'u aç.")
P("")
P(f"📻 `F{afo.YESIL}`[LoRa ayarları`:/page/ag.mu]`f")
afo.menu("hakkinda")
