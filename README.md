# SporTakip — Türkiye Spor Federasyonları Faaliyet & Hatırlatma Paneli (63 Federasyon)

Bu paket, **SporTakip** web uygulamasını GitHub Pages ile ücretsiz yayınlamak ve `sportakip_scraper.py` betiğini GitHub Actions ile günde 1 kez otomatik çalıştırmak için hazırlanmıştır.

## Paket İçeriği
- `index.html`: 63 tanımlı federasyon (8 kategori filtresi + 18 özel logosuz branş görseli), giriş bilgilendirme penceresi, hazır Google ulaşım/otel aramaları, Google Takvim / `.ics`, WhatsApp/Telegram paylaşımı, yanıp sönen eski faaliyetler butonu ve canlı JSON okuma.
- `federations.json`: 63 federasyonun kategori ve resmi URL listesi (temiz JSON dökümü).
- `activities.json`: Yıllık faaliyet takvimi başlangıç verileri.
- `changes.json`: `sportakip_scraper.py` tarafından günlük güncellenen son duyuru ve PDF değişiklikleri.
- `sportakip_scraper.py`: 63 federasyon için 70 URL tanımı içeren Python betiği (68 URL otomatik taranır; TBF’nin 2 URL’si 403 güvenlik duvarı nedeniyle manuel takipte kalır; `robots.txt` kontrolü, 30 saniye zaman aşımı ve 1 tekrar deneme uygulanır).
- `requirements.txt`: Gerekli Python paketleri (`requests`, `beautifulsoup4`).
- `.github/workflows/daily-check.yml`: Her sabah Türkiye saati 08:30'da otomatik kontrol çalıştıran GitHub Actions ayarı.

## Güncelleme (Mevcut Depo İçin)
1. ZIP içindeki `index.html`, `federations.json`, `sportakip_scraper.py` ve `README.md` dosyalarını mevcut `umitsivri/sportakip` deponuza yükleyin (mevcut `state.json` ve `changes.json` dosyalarınız korunabilir).
2. **Actions → SporTakip Gunluk Kontrol → Run workflow** diyerek 63 federasyonlu yeni taramayı çalıştırın.
3. Telegram bildirimi için **Settings → Secrets and variables → Actions** altına `TELEGRAM_BOT_TOKEN` ve `TELEGRAM_CHAT_ID` ekleyin.
