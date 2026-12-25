# Afo CMS — NomadNet sayfa paneli

Bir NomadNet node'unun sayfalarını tarayıcıdan yönetmek için küçük bir CMS (site `rns.afo`, panel `rns.afo/admin`).

- Yazılar (tarih elle seçilir, "Tüm yazılar" listesi otomatik), sabit sayfalar
- Dosya adı ve klasör senin; ad değişince eski adrese "taşındı" sayfası kalır
- Micron araç çubuğu, canlı önizleme (micron-parser-js), Markdown → micron çevirici
- Sürüm geçmişi (son 20), silinenler `cms/yedek`'e gider
- Uyarılar: MGM hava uyarısı, uydudan yakındaki yangın (NASA FIRMS), kaymakamlık/valilik ve sağlık duyuruları, DSÖ salgın bildirimleri (yerelde Türkçeye çevrilir). Rapor: `docker exec rns-cms python uyarilar.py`
- Site: node sayfalarının tamamı tarayıcıdan da açılır (`site_web.py` micron çıktısını HTML'e çevirir)
- Ana sayfa: SYS durum satırları, son yazılar, düzenlenebilir menü
- Acil durum bandı (duyuru / uyarı / acil), tek tıkla yayın
- Ziyaretçi defteri (eski `defter.json` ile uyumlu) ve moderasyon
- Resim yükleme: otomatik küçültme + WebP, LoRa süresi tahmini
- Hava, piyasa gibi mevcut betik sayfalara dokunmaz; menüden bağlanır

## Nasıl çalışır

Panel içeriği `~/.nomadnetwork/storage/cms/` içinde JSON olarak tutar. Her yayındaki
sayfa için `pages/` altına küçük bir çalıştırılabilir `.mu` dosyası yazar; NomadNet
sayfayı istediğinde bu dosya `cms/afocms.py`'yi çağırır (yalnız standart Python).
Panel kapalı olsa bile sayfalar çalışır.

## Kurulum (afo-server)

```bash
sudo git clone https://github.com/afolog/afo-cms /opt/rns-cms
cd /opt/rns-cms && sudo ./kur.sh
```

Betik: sayfaları yedekler, eski menüyü okur, şifre üretir (`.env`), NomadNet'e
`page_refresh_interval = 1` ekler, Caddy'ye `rns.afo` bloğunu ekler ve konteyneri kurar.

Güncelleme: `cd /opt/rns-cms && sudo ./guncelle.sh`

Şifreyi görmek: `sudo grep CMS_SIFRE /opt/rns-cms/.env`

## Geri dönüş

`~/nomad-sayfa-yedek-*.tgz` içinde kurulum öncesi `pages/` var:

```bash
cd ~/.nomadnetwork/storage && tar xzf ~/nomad-sayfa-yedek-TARIH.tgz && sudo systemctl restart nomadnet
```
