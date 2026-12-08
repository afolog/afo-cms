# afocms-modul (Afo CMS tarafından yönetilir; güncellemede yenilenir)
# Linux kurulum rehberi: node sayfası (kurulum.mu) ve panelin /indir sayfası aynı içeriği kullanır.
# Öğeler: ("h", başlık) ("p", metin) ("k", komut) ("blok", [satırlar]) ("dosya", paket-id)

LORA = {"frekans": "869525000", "bant": "250000", "sf": "9", "cr": "5", "guc": "14"}

REHBER = [
    ("h", "1. İnternetsiz kurulum"),
    ("p", "Bu node'daki Linux paketi Reticulum, LXMF ve NomadNet'i bağımlılıklarıyla birlikte içerir. "
          "Dosya büyük; Wi-Fi'de indir."),
    ("dosya", "linux"),
    ("k", "tar xzf afo-reticulum-linux.tar.gz"),
    ("k", "sh afo-reticulum-linux/kur.sh"),
    ("p", "pip yüklü değilse de çalışır. Sonra yeni bir terminal aç."),

    ("h", "2. İnternet varsa"),
    ("k", "sudo apt install python3-pip"),
    ("k", "pip install --user --break-system-packages rns lxmf nomadnet"),

    ("h", "3. RNode ile LoRa"),
    ("p", "RNode'u USB'ye tak. Önce seri port izni ver, oturumu kapatıp aç:"),
    ("k", "sudo usermod -aG dialout $USER"),
    ("p", "Portu bul:"),
    ("k", "ls /dev/ttyACM* /dev/ttyUSB*"),
    ("p", "rnsd'yi bir kez çalıştırıp Ctrl+C ile kapat; ayar dosyası oluşur:"),
    ("k", "rnsd"),
    ("k", "nano ~/.reticulum/config"),
    ("p", "[interfaces] bölümünün altına ekle (port senin bulduğun olsun):"),
    ("blok", ["[[Afo LoRa]]",
              "  type = RNodeInterface",
              "  enabled = yes",
              "  port = /dev/ttyACM0",
              f"  frequency = {LORA['frekans']}",
              f"  bandwidth = {LORA['bant']}",
              f"  spreadingfactor = {LORA['sf']}",
              f"  codingrate = {LORA['cr']}",
              f"  txpower = {LORA['guc']}"]),

    ("h", "4. Çalıştır"),
    ("k", "nomadnet"),
    ("p", "NomadNet kendi Reticulum'unu başlatır. Network sekmesinde Afo Node görünür. "
          "Arayüzleri görmek için ikinci bir terminalde:"),
    ("k", "rnstatus"),

    ("h", "5. Masaüstü uygulaması"),
    ("p", "MeshChat (mesaj + NomadNet tarayıcı, pencereli):"),
    ("dosya", "meshchat"),
    ("k", "chmod +x *MeshChat*.AppImage"),
    ("k", "./*MeshChat*.AppImage"),
]
