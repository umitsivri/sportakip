# SporTakip — Türkiye Spor Federasyonları Faaliyet & Hatırlatma Paneli

Bu paket, **SporTakip** web uygulamasını GitHub Pages ile ücretsiz yayınlamak, `activities.json` dosyasından yıllık takvimi kolayca güncellemek ve `sportakip_scraper.py` betiğini GitHub Actions ile günde 1 kez otomatik çalıştırmak için hazırlanmıştır.

## Paket İçeriği
- `index.html`: Tek dosyalık SporTakip web uygulaması. Açıldığında aynı klasördeki `activities.json` ve `changes.json` dosyalarını otomatik okur; bulunamazsa içindeki örnek verilerle çalışmaya devam eder.
- `activities.json`: Onaylı yıllık faaliyet takvimi verileri (`index.html` koduna dokunmadan bu dosyadan yeni yarışma/kurs ekleyebilirsiniz).
- `changes.json`: `sportakip_scraper.py` tarafından her gün güncellenen son duyuru ve PDF değişiklikleri (`index.html` içindeki **Son Program Değişiklikleri** alanına otomatik yansır).
- `sportakip_scraper.py`: 12 federasyonun faaliyet programı ve kurs/duyuru alt sayfalarını `robots.txt` kontrollü tarayan Python betiği.
- `requirements.txt`: Gerekli Python paketleri (`requests`, `beautifulsoup4`).
- `.github/workflows/daily-check.yml`: Her sabah Türkiye saati 08:30'da otomatik kontrol çalıştıran GitHub Actions ayarı.

## Kurulum (3 Adım)
1. GitHub'da yeni bir depo oluşturun (ör. `sportakip`) ve bu klasördeki **tüm dosyaları** (gizli `.github` klasörü dâhil) deponun ana dizinine yükleyin.
2. **Settings → Pages** menüsünden **Branch: `main` / `/ (root)`** seçip **Save** deyin. Siteniz 1–2 dakika içinde yayına girer.
3. Telegram bildirimi için `@BotFather` ile bir bot açıp **Settings → Secrets and variables → Actions** altına iki anahtar ekleyin:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`

## Günlük Güncelleme Nasıl Çalışır?
- **Otomatik kısım:** Bot her sabah `changes.json` dosyasını güncellediğinde yeni yakalanan duyuru/PDF linkleri hem Telegram'a düşer hem de sitedeki **Son Program Değişiklikleri** bölümünde doğrudan tıklanabilir olarak görünür.
- **Takvim düzenleme:** Kesinleşen yeni yarışma/kursları doğrudan `activities.json` dosyasını GitHub'da düzenleyerek ekleyebilirsiniz; kaydettiğiniz anda site otomatik güncellenir.
- **İlk test:** **Actions → SporTakip Gunluk Kontrol → Run workflow** butonundan elle başlatabilirsiniz.

> **Not:** Bu uygulama bağımsız bir bilgilendirme aracıdır; T.C. Gençlik ve Spor Bakanlığı, SHGM veya herhangi bir spor federasyonu ile resmi bağı yoktur.
