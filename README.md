# SporTakip — Türkiye Spor Federasyonları Faaliyet & Hatırlatma Paneli (18 Federasyon)

Bu paket, **SporTakip** web uygulamasını GitHub Pages ile ücretsiz yayınlamak, `activities.json` dosyasından yıllık takvimi kolayca güncellemek ve `sportakip_scraper.py` betiğini GitHub Actions ile günde 1 kez otomatik çalıştırmak için hazırlanmıştır.

## Paket İçeriği
- `index.html`: 18 federasyon ve 18 özel logosuz branş görseli gömülü web uygulaması (`activities.json` ve `changes.json` dosyalarını otomatik okur; boş `newChanges` listesini de canlı bağlantı sayar).
- `activities.json`: Yıllık faaliyet takvimi verileri (34 başlangıç kaydı).
- `changes.json`: `sportakip_scraper.py` tarafından günlük güncellenen son duyuru ve PDF değişiklikleri.
- `sportakip_scraper.py`: 25 alt sayfayı `robots.txt` kontrollü tarayan Python betiği (`timeout=30`, 1 nazik tekrar deneme; TBF 403 güvenlik duvarı nedeniyle manuel takip olarak atlanır).
- `requirements.txt`: Gerekli Python paketleri (`requests`, `beautifulsoup4`).
- `.github/workflows/daily-check.yml`: Her sabah Türkiye saati 08:30'da otomatik kontrol çalıştıran GitHub Actions ayarı.

## Güncelleme (Mevcut Depo İçin)
1. ZIP içindeki `index.html`, `activities.json`, `sportakip_scraper.py` ve `README.md` dosyalarını mevcut `umitsivri/sportakip` deponuza yükleyip eski dosyaların üzerine yazın. (`.github/workflows/daily-check.yml` ve `state.json` zaten depoda olduğu için koruyabilirsiniz.)
2. **Actions → SporTakip Gunluk Kontrol → Run workflow** diyerek yeni eklenen 6 federasyonu ve Bisiklet zaman aşımı iyileştirmesini test edin.
3. Telegram bildirimi için **Settings → Secrets and variables → Actions** altına `TELEGRAM_BOT_TOKEN` ve `TELEGRAM_CHAT_ID` ekleyin.
