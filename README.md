# SporTakip — Türkiye Spor Federasyonları Faaliyet & Hatırlatma Paneli (63 Federasyon)

Bu paket, **SporTakip** web uygulamasını GitHub Pages ile ücretsiz yayınlamak ve `sportakip_scraper.py` betiğini GitHub Actions ile ayda iki kez (ayın 1'i ve 16'sı, 08:30 TRT; yaklaşık 15 gün arayla) otomatik çalıştırmak için hazırlanmıştır.

## Paket İçeriği
- `index.html`: Hafif ana sayfa (63 federasyon görseli ayrı `assets/img/` klasöründe; yaklaşık 163 KB), PWA/ana ekrana ekleme desteği, toplu `.ics` indirme, kişisel tercih yedekleme/geri yükleme, GitHub Issue ile hatalı bilgi bildirimi, geri sayım etiketleri, son tarama tarihi ve canlı JSON okuma.
- `manifest.json` ve `assets/icon-192.png` / `assets/icon-512.png`: Telefonda ana ekrana ekleme için PWA yapılandırması ve uygulama ikonları.
- `assets/img/`: 63 federasyon için optimize edilmiş JPG görseller.
- `federations.json`: 63 federasyonun kategori ve resmi URL listesi (temiz JSON dökümü).
- `activities.json`: 12 federasyondan 64 doğrulanmış gerçek 2027 faaliyeti; U15 ve U18 Okçuluk Ligi kayıtları resmî fikstür ve talimatlarla karşılaştırılmıştır.
- `changes.json`: `sportakip_scraper.py` tarafından her otomatik veya elle başlatılan tarama sonrasında güncellenen duyuru ve PDF değişiklikleri.
- `sportakip_scraper.py`: 63 federasyon için 72 hedef tanımı içerir; U15 ve U18 Okçuluk Ligi portalları da izlenir. TBF'nin 2 hedefi ile Kick Boks'un 403 engeli nedeniyle 1 hedef manuel takiptedir. Diğer hedeflerde `robots.txt` kontrolü, 30 saniye zaman aşımı ve 1 tekrar deneme uygulanır.
- `sportakip_pr_updater.py`: Yeni duyuru ve PDF bağlantılarından 2027+ tarihli faaliyetleri aday olarak çıkarır; `activities.json` değişikliklerini yalnızca inceleme için PR'a hazırlar.
- `requirements.txt`: Gerekli Python paketleri (`requests`, `beautifulsoup4`, `pypdf`).
- `.github/workflows/daily-check.yml`: Her ayın 1'i ve 16'sında Türkiye saati 08:30'da (UTC 05:30) otomatik kontrol çalıştırır. Etkinlik önerisi için isteğe bağlı PR akışı da içerir.

## Güncelleme (Mevcut Depo İçin)
1. Paket güncellemelerini mevcut `umitsivri/sportakip` deposuna aktarırken yalnızca değişen dosyaları güncelleyin. TİESF ve TOSSFED için düzeltilmiş bağlantıları içeren `federations.json` dosyasını eski paket sürümüyle ezmeyin.
2. Zamanlamalı kontrol **Actions → SporTakip 15 Gunluk Kontrol** altında görünür; aynı bölümden **Run workflow** ile elle başlatılabilir.
3. Telegram bildirimi için **Settings → Secrets and variables → Actions** altına `TELEGRAM_BOT_TOKEN` ve `TELEGRAM_CHAT_ID` ekleyin.
4. Yarı otomatik faaliyet önerilerini açmak için **Settings → Secrets and variables → Actions** altında `GEMINI_API_KEY` secret'ını tanımlayın. Anahtar yoksa PR adımı atlanır; anahtar varsa çıkarılan faaliyetler ana dala yazılmadan PR'da incelenmek üzere sunulur. PR'ı birleştirmeden önce etkinliği resmi kaynakta doğrulayın.
5. PR oluşturma izni için **Settings → Actions → General → Workflow permissions** bölümünde GitHub Actions'ın Pull Request oluşturmasına izin verin.

## Telegram Kanalı ve GitHub Desteği
- Telegram duyuru kanalına [katılın](https://t.me/+ohcIFqnF7VQxYmVk).
- Projeyi yararlı bulduysanız [GitHub'da yıldızlayın](https://github.com/umitsivri/sportakip).
- Telegram özetleri için `TELEGRAM_BOT_TOKEN` (@BotFather'dan alınan token) ve `TELEGRAM_CHAT_ID` secret'larını ekleyin. Botu özel kanala yönetici olarak ekleyin; `TELEGRAM_CHAT_ID`, `-100...` ile başlayan sayısal kanal ID'sidir ve kanaldaki bir mesajı `@userinfobot` hesabına ileterek bulunabilir.
- Tarama özeti yeni değişiklik olmasa da gönderilir; hedef/yeni/atlanan/hata sayıları, en fazla 12 yeni bağlantı, canlı site ve GitHub yıldız bağlantısı bulunur.
