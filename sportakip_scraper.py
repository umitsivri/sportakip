#!/usr/bin/env python3
"""
SporTakip — Günlük Faaliyet Programı & Duyuru Kontrol Betiği (Adım 2)

Amaç:
- 12 spor federasyonunun faaliyet programı ve kurs/duyuru alt sayfalarını
  günde 1 kez nazik aralıklarla (robots.txt kontrollü) tarar.
- Her sayfadaki ilgili başlık ve alt bağlantıları (PDF / duyuru / reglaman)
  önceki tarama (`state.json`) ile karşılaştırarak YENİ veya DEĞİŞEN kayıtları yakalar.
- Sonuçları `changes.json` dosyasına yazar ve isteğe bağlı olarak Telegram botuyla
  günlük özet mesajı gönderir.

Kurulum:
    pip install requests beautifulsoup4

Kullanım:
    python sportakip_scraper.py

İsteğe bağlı Telegram bildirimi (ortam değişkenleri):
    export TELEGRAM_BOT_TOKEN="123456:ABC..."
    export TELEGRAM_CHAT_ID="-100..."
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

# --- Ayarlar ---
USER_AGENT = "SporTakipMonitor/1.0 (+https://example.com/bilgilendirme; iletisim@example.com)"
REQUEST_TIMEOUT = 15
DELAY_BETWEEN_SITES_SEC = 3.0
STATE_FILE = Path("state.json")
CHANGES_FILE = Path("changes.json")

# İzlenecek federasyon alt sayfaları (doğrulanmış URL'ler)
TARGETS = [
    {"id": "atletizm", "short": "TAF", "name": "Türkiye Atletizm Federasyonu", "kind": "program", "url": "https://taf.org.tr/ova_doc/faaliyet-takvimi/"},
    {"id": "yuzme", "short": "TYF", "name": "Türkiye Yüzme Federasyonu", "kind": "program", "url": "https://www.tyf.gov.tr/haber/2025-2026-sezonu-yuzme-faaliyet-takvimi-yayinda.html"},
    {"id": "basketbol", "short": "TBF", "name": "Türkiye Basketbol Federasyonu", "kind": "program", "url": "https://www.tbf.org.tr/faaliyetler"},
    {"id": "basketbol", "short": "TBF", "name": "Türkiye Basketbol Federasyonu", "kind": "egitim", "url": "https://www.tbf.org.tr/egitim-kurulu/haberler"},
    {"id": "voleybol", "short": "TVF", "name": "Türkiye Voleybol Federasyonu", "kind": "program", "url": "https://tvf.org.tr/milli-takim-faaliyet-programi"},
    {"id": "voleybol", "short": "TVF", "name": "Türkiye Voleybol Federasyonu", "kind": "duyuru", "url": "https://tvf.org.tr/icerikler/duyurular"},
    {"id": "taekwondo", "short": "TTF", "name": "Türkiye Taekwondo Federasyonu", "kind": "program", "url": "https://www.turkiyetaekwondofed.gov.tr/faaliyet-takvimi/"},
    {"id": "gures", "short": "TGF", "name": "Türkiye Güreş Federasyonu", "kind": "program", "url": "https://tgf.tr/faaliyet-programi"},
    {"id": "judo", "short": "TJF", "name": "Türkiye Judo Federasyonu", "kind": "duyuru", "url": "https://judo.org.tr/duyurular"},
    {"id": "karate", "short": "TKF", "name": "Türkiye Karate Federasyonu", "kind": "program", "url": "https://www.karate.gov.tr/faaliyetler.php"},
    {"id": "karate", "short": "TKF", "name": "Türkiye Karate Federasyonu", "kind": "egitim", "url": "https://karate.gov.tr/kurslar_takvim.php"},
    {"id": "cimnastik", "short": "TCF", "name": "Türkiye Cimnastik Federasyonu", "kind": "program", "url": "https://www.tcf.gov.tr/faaliyetler/"},
    {"id": "cimnastik", "short": "TCF", "name": "Türkiye Cimnastik Federasyonu", "kind": "egitim", "url": "https://www.tcf.gov.tr/kurslar/"},
    {"id": "tenis", "short": "TTenF", "name": "Türkiye Tenis Federasyonu", "kind": "duyuru", "url": "https://www.ttf.org.tr/tr/duyurular/performans-duyurulari"},
    {"id": "tenis", "short": "TTenF", "name": "Türkiye Tenis Federasyonu", "kind": "egitim", "url": "https://www.ttf.org.tr/tr/duyurular/antrenor-duyurulari"},
    {"id": "bisiklet", "short": "TBF*", "name": "Türkiye Bisiklet Federasyonu", "kind": "program", "url": "https://bisiklet.org.tr/2026-yili-faaliyet-takvimi-yayinlandi/"},
    {"id": "okculuk", "short": "TOF", "name": "Türkiye Okçuluk Federasyonu", "kind": "program", "url": "https://www.okculuk.org.tr/faaliyet-programi/"},
]

KEYWORDS_RE = re.compile(
    r"(faaliyet|takvim|program|kurs|seminer|eğitim|egitim|antrenör|antrenor|hakem|"
    r"şampiyona|sampiyona|reglaman|seçme|secme|vize|\.pdf$)",
    re.IGNORECASE,
)


def is_allowed_by_robots(url: str, session: requests.Session) -> bool:
    """Hedef sitenin robots.txt kuralını kontrol eder (ulaşılamazsa nazikçe devam eder)."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = RobotFileParser()
    try:
        resp = session.get(robots_url, timeout=8)
        if resp.status_code == 200:
            rp.parse(resp.text.splitlines())
            return rp.can_fetch(USER_AGENT, url)
    except requests.RequestException:
        pass
    return True


def extract_relevant_links(base_url: str, html: str) -> list[dict]:
    """Sayfadaki faaliyet, kurs, seminer ve PDF bağlantılarını temizleyip döndürür."""
    soup = BeautifulSoup(html, "html.parser")
    seen: set[str] = set()
    items: list[dict] = []

    for a in soup.find_all("a", href=True):
        href_raw = a["href"].strip()
        if not href_raw or href_raw.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue

        full_url = urljoin(base_url, href_raw)
        title = " ".join(a.get_text(" ", strip=True).split())
        if len(title) < 6 and not full_url.lower().endswith(".pdf"):
            continue

        if KEYWORDS_RE.search(title) or KEYWORDS_RE.search(full_url):
            if full_url not in seen:
                seen.add(full_url)
                items.append({
                    "title": title[:160] or full_url.rsplit("/", 1)[-1],
                    "detailUrl": full_url,
                    "isPdf": full_url.lower().endswith(".pdf"),
                })

    return items[:100]


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def send_telegram_summary(changes: list[dict]) -> None:
    """TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID tanımlıysa özet mesaj gönderir."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id or not changes:
        return

    lines = ["SporTakip — Yeni Değişiklik Özeti", ""]
    for ch in changes[:15]:
        lines.append(f"[{ch['short']}] {ch['title']}\n{ch['detailUrl']}")
    text = "\n\n".join(lines)[:4000]

    api_url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        requests.post(
            api_url,
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
            timeout=10,
        )
    except requests.RequestException as exc:
        print(f"[Telegram] Gönderilemedi: {exc}")


def run_check() -> None:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"})

    prev_state = load_state()
    new_state: dict = {}
    changes: list[dict] = []
    errors: list[dict] = []
    checked_at = datetime.now(timezone.utc).isoformat()

    for idx, target in enumerate(TARGETS):
        key = f"{target['id']}:{target['kind']}:{target['url']}"
        url = target["url"]
        print(f"[{idx + 1}/{len(TARGETS)}] Kontrol: {target['short']} ({target['kind']}) -> {url}")

        if not is_allowed_by_robots(url, session):
            print(f"  [Atlandı] robots.txt izin vermedi: {url}")
            continue

        try:
            resp = session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or "utf-8"

            links = extract_relevant_links(url, resp.text)
            signature = sha256_text(json.dumps(links, ensure_ascii=False, sort_keys=True))

            old_entry = prev_state.get(key, {})
            old_urls = {x["detailUrl"] for x in old_entry.get("links", [])}

            for item in links:
                if old_entry and item["detailUrl"] not in old_urls:
                    changes.append({
                        "fedId": target["id"],
                        "short": target["short"],
                        "kind": target["kind"],
                        "changeType": "NEW_LINK",
                        "title": item["title"],
                        "detailUrl": item["detailUrl"],
                        "isPdf": item["isPdf"],
                        "detectedAt": checked_at,
                    })

            new_state[key] = {
                "checkedAt": checked_at,
                "signature": signature,
                "linkCount": len(links),
                "links": links,
            }
            print(f"  OK — {len(links)} ilgili bağlantı bulundu.")
        except requests.RequestException as exc:
            print(f"  [Hata] {exc}")
            errors.append({"short": target["short"], "url": url, "error": str(exc)})
            if key in prev_state:
                new_state[key] = prev_state[key]

        time.sleep(DELAY_BETWEEN_SITES_SEC)

    save_json(STATE_FILE, new_state)
    save_json(CHANGES_FILE, {
        "checkedAt": checked_at,
        "totalTargets": len(TARGETS),
        "newChanges": changes,
        "errors": errors,
    })

    print(f"\nTamamlandı: {len(changes)} yeni değişiklik, {len(errors)} erişim hatası.")
    send_telegram_summary(changes)


if __name__ == "__main__":
    run_check()
