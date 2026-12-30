#!/usr/bin/env python3
"""
SporTakip — Günlük Faaliyet Programı & Duyuru Kontrol Betiği (63 Federasyon)

Amaç:
- Spor federasyonlarının faaliyet programı ve kurs/duyuru alt sayfalarını
  günde 1 kez nazik aralıklarla (robots.txt kontrollü) tarar.
- Zaman aşımı / yavaş sunucu durumlarında 1 kez nazik tekrar deneme yapar.
- Güvenlik duvarı (403) ile otomatik erişimi engelleyen federasyonlar (`autoCheck: False`)
  uygulamada doğrudan resmi bağlantı kartıyla görünmeye devam eder; tarayıcı tarafından atlanır.
- Sonuçları `changes.json` dosyasına yazar ve isteğe bağlı Telegram özeti gönderir.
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
USER_AGENT = "SporTakipMonitor/1.1 (+https://umitsivri.github.io/sportakip/)"
REQUEST_TIMEOUT = 30
MAX_RETRIES = 2  # ilk deneme + 1 nazik tekrar
RETRY_WAIT_SEC = 5.0
DELAY_BETWEEN_SITES_SEC = 3.0
STATE_FILE = Path("state.json")
CHANGES_FILE = Path("changes.json")

# İzlenecek federasyon alt sayfaları (63 federasyon)
TARGETS = [
    {"id": "atletizm", "short": "TAF", "name": "Türkiye Atletizm Federasyonu", "kind": "program", "url": "https://taf.org.tr/ova_doc/faaliyet-takvimi/"},
    {"id": "yuzme", "short": "TYF", "name": "Türkiye Yüzme Federasyonu", "kind": "program", "url": "https://www.tyf.gov.tr/haber/2025-2026-sezonu-yuzme-faaliyet-takvimi-yayinda.html"},
    # TBF (tbf.org.tr) bulut IP / otomatik isteklere 403 döndüğü için manuel takip modunda bırakıldı
    {"id": "basketbol", "short": "TBF", "name": "Türkiye Basketbol Federasyonu", "kind": "program", "url": "https://www.tbf.org.tr/faaliyetler", "autoCheck": False, "note": "403 firewall - manuel takip"},
    {"id": "basketbol", "short": "TBF", "name": "Türkiye Basketbol Federasyonu", "kind": "egitim", "url": "https://www.tbf.org.tr/egitim-kurulu/haberler", "autoCheck": False, "note": "403 firewall - manuel takip"},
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
    {"id": "okculuk", "short": "TOF-U15", "name": "Türkiye U15 Okçuluk Ligi", "kind": "program", "url": "https://lig.okculuk.org.tr/u15/"},
    {"id": "okculuk", "short": "TOF-U18", "name": "Türkiye U18 Okçuluk Ligi", "kind": "program", "url": "https://lig.okculuk.org.tr/u18/"},
    # Yeni eklenen 6 federasyon
    {"id": "masatenisi", "short": "TMTF", "name": "Türkiye Masa Tenisi Federasyonu", "kind": "program", "url": "https://tmtf.gov.tr/takvim"},
    {"id": "masatenisi", "short": "TMTF", "name": "Türkiye Masa Tenisi Federasyonu", "kind": "duyuru", "url": "https://tmtf.gov.tr/yarismalar/faaliyet-programi"},
    {"id": "halter", "short": "THF", "name": "Türkiye Halter Federasyonu", "kind": "program", "url": "https://www.halter.gov.tr/turkiye-halter-federasyonu-2026-faaliyet-programi-duyurusu/"},
    {"id": "boks", "short": "TBoksF", "name": "Türkiye Boks Federasyonu", "kind": "program", "url": "https://www.turkboks.gov.tr/faaliyet-takvimi/"},
    {"id": "boks", "short": "TBoksF", "name": "Türkiye Boks Federasyonu", "kind": "duyuru", "url": "https://www.turkboks.gov.tr/category/duyuru/"},
    {"id": "eskrim", "short": "TEF", "name": "Türkiye Eskrim Federasyonu", "kind": "program", "url": "https://www.eskrim.org.tr/faaliyet-takvimi-40.html"},
    {"id": "badminton", "short": "TBadF", "name": "Türkiye Badminton Federasyonu", "kind": "program", "url": "https://www.badminton.org.tr/faaliyet-takvimi/"},
    {"id": "hentbol", "short": "THentF", "name": "Türkiye Hentbol Federasyonu", "kind": "program", "url": "https://arsiv.thf.org.tr/"},
    # Su & Doğa Sporları
    {"id": "yelken", "short": "TYelF", "name": "Türkiye Yelken Federasyonu", "kind": "program", "url": "https://www.tyf.org.tr/"},
    {"id": "kurek", "short": "TKürek", "name": "Türkiye Kürek Federasyonu", "kind": "program", "url": "https://tkf.gov.tr/"},
    {"id": "kano", "short": "TKano", "name": "Türkiye Kano Federasyonu", "kind": "program", "url": "https://kano.org.tr/"},
    {"id": "sutopu", "short": "TSF*", "name": "Türkiye Sutopu Federasyonu", "kind": "program", "url": "https://sutopu.org.tr/"},
    {"id": "triatlon", "short": "TTF*", "name": "Türkiye Triatlon Federasyonu", "kind": "program", "url": "https://www.triatlon.org.tr/"},
    # Kış Sporları
    {"id": "buzpateni", "short": "TBPF", "name": "Türkiye Buz Pateni Federasyonu", "kind": "program", "url": "https://www.buzpateni.org.tr/"},
    {"id": "buzhokeyi", "short": "TBHF", "name": "Türkiye Buz Hokeyi Federasyonu", "kind": "program", "url": "https://www.tbhf.org.tr/"},
    {"id": "curling", "short": "TCF*", "name": "Türkiye Curling Federasyonu", "kind": "program", "url": "https://www.curling.gov.tr/"},
    # Dövüş & Güç
    {"id": "kickboks", "short": "TKBF", "name": "Türkiye Kick Boks Federasyonu", "kind": "program", "url": "https://www.kickboks.gov.tr/", "autoCheck": False, "note": "403 firewall - manuel takip"},
    {"id": "muaythai", "short": "TMF", "name": "Türkiye Muaythai Federasyonu", "kind": "program", "url": "https://muaythai.gov.tr/"},
    {"id": "wushu", "short": "TWKF", "name": "Türkiye Wushu Kung Fu Federasyonu", "kind": "program", "url": "https://twkf.gov.tr/"},
    # Diğer Olimpik & Hedef / Takım
    {"id": "aticilik", "short": "TAF*", "name": "Türkiye Atıcılık Federasyonu", "kind": "program", "url": "https://www.taf.gov.tr/"},
    {"id": "pentatlon", "short": "TMPF", "name": "Türkiye Modern Pentatlon Federasyonu", "kind": "program", "url": "https://tmpf.org.tr/"},
    {"id": "ragbi", "short": "TRF", "name": "Türkiye Ragbi Federasyonu", "kind": "program", "url": "https://trf.gov.tr/"},
    {"id": "kaykay", "short": "TKayF", "name": "Türkiye Kaykay Federasyonu", "kind": "program", "url": "https://kaykay.org.tr/"},
    {"id": "bocce", "short": "TBBDF", "name": "Türkiye Bocce Bowling ve Dart Federasyonu", "kind": "program", "url": "https://tbbdf.org.tr/"},
    {"id": "bilardo", "short": "TBF**", "name": "Türkiye Bilardo Federasyonu", "kind": "program", "url": "https://www.bilardo.org.tr/"},
    # Zihin, Yaygın & Eğitim
    {"id": "satranc", "short": "TSF", "name": "Türkiye Satranç Federasyonu", "kind": "program", "url": "https://www.tsf.org.tr/"},
    {"id": "his", "short": "HİS", "name": "Herkes İçin Spor Federasyonu", "kind": "program", "url": "https://www.his.gov.tr/"},
    {"id": "tusf", "short": "TÜSF", "name": "Türkiye Üniversite Sporları Federasyonu", "kind": "program", "url": "https://www.tusf.org.tr/"},
    # Para / Engelli Sporlar
    {"id": "tbesf", "short": "TBESF", "name": "Türkiye Bedensel Engelliler Spor Federasyonu", "kind": "program", "url": "https://www.tbesf.org.tr/"},
    {"id": "gesf", "short": "GESF", "name": "Türkiye Görme Engelliler Spor Federasyonu", "kind": "program", "url": "https://www.gesf.org.tr/"},
    {"id": "tiesf", "short": "TİESF", "name": "Türkiye İşitme Engelliler Spor Federasyonu", "kind": "program", "url": "https://tiesf.org.tr/"},
    {"id": "tossfed", "short": "TOSSFED", "name": "Türkiye Özel Sporcular Spor Federasyonu", "kind": "program", "url": "https://tossfed.gov.tr/"},
    # Su & Doğa (ek)
    {"id": "dagcilik", "short": "TDF", "name": "Türkiye Dağcılık Federasyonu", "kind": "program", "url": "https://tdf.tr/"},
    {"id": "oryantiring", "short": "TOF*", "name": "Türkiye Oryantiring Federasyonu", "kind": "program", "url": "https://www.oryantiring.org.tr/"},
    {"id": "tssf", "short": "TSSF", "name": "Türkiye Sualtı Sporları Federasyonu", "kind": "program", "url": "https://www.tssf.gov.tr/"},
    {"id": "izcilik", "short": "TİF", "name": "Türkiye İzcilik Federasyonu", "kind": "program", "url": "https://www.tif.org.tr/"},
    {"id": "havasporlari", "short": "THSF", "name": "Türkiye Hava Sporları Federasyonu", "kind": "program", "url": "https://thsf.org.tr/"},
    # Kış Sporları (ek)
    {"id": "kayak", "short": "TKF*", "name": "Türkiye Kayak Federasyonu", "kind": "program", "url": "https://tkf.org.tr/tr/duyurular"},
    # Dövüş & Güç (ek)
    {"id": "tvgfbf", "short": "TVGFBF", "name": "Türkiye Vücut Geliştirme, Fitness ve Bilek Güreşi Federasyonu", "kind": "program", "url": "https://tvgfbf.gov.tr/duyurular"},
    # Geleneksel Sporlar & Halk Oyunları
    {"id": "atlispor", "short": "TGASDF", "name": "Türkiye Geleneksel Atlı Spor Dalları Federasyonu", "kind": "program", "url": "https://www.tgasdf.gov.tr/"},
    {"id": "gelenekselgures", "short": "TGGF", "name": "Türkiye Geleneksel Güreşler Federasyonu", "kind": "program", "url": "https://tggf.org.tr/"},
    {"id": "gsdf", "short": "GSDF", "name": "Türkiye Geleneksel Spor Dalları Federasyonu", "kind": "program", "url": "https://gsdf.gov.tr/"},
    {"id": "tgtof", "short": "TGTOF", "name": "Türkiye Geleneksel Türk Okçuluk Federasyonu", "kind": "program", "url": "https://tgtof.org.tr/"},
    {"id": "halkoyunlari", "short": "THOF", "name": "Türkiye Halk Oyunları Federasyonu", "kind": "program", "url": "https://www.thof.gov.tr/"},
    # Zihin, Yaygın & Sahne (ek)
    {"id": "bric", "short": "TBF***", "name": "Türkiye Briç Federasyonu", "kind": "program", "url": "https://tbricfed.org.tr/takvim"},
    {"id": "espor", "short": "TESFED", "name": "Türkiye Espor Federasyonu", "kind": "program", "url": "https://tesfed.org.tr/"},
    {"id": "dans", "short": "TDSF", "name": "Türkiye Dans Sporları Federasyonu", "kind": "program", "url": "https://www.tdsf.org.tr/faaliyet-takvimi"},
    # Diğer Branşlar & Motor Sporları (ek)
    {"id": "binicilik", "short": "TBF****", "name": "Türkiye Binicilik Federasyonu", "kind": "program", "url": "https://binicilik.org.tr/"},
    {"id": "golf", "short": "TGF*", "name": "Türkiye Golf Federasyonu", "kind": "program", "url": "https://www.tgf.org.tr/"},
    {"id": "hokey", "short": "THF*", "name": "Türkiye Hokey Federasyonu", "kind": "program", "url": "https://www.turkhokey.gov.tr/"},
    {"id": "gosbf", "short": "GOSBF", "name": "Türkiye Gelişmekte Olan Spor Branşları Federasyonu", "kind": "program", "url": "https://www.gosbf.org.tr/"},
    {"id": "motosiklet", "short": "TMF*", "name": "Türkiye Motosiklet Federasyonu", "kind": "program", "url": "https://www.tmf.org.tr/"},
    {"id": "tosfed", "short": "TOSFED", "name": "Türkiye Otomobil Sporları Federasyonu", "kind": "program", "url": "http://www.tosfed.org.tr/yaris-takvimleri/"},
]

KEYWORDS_RE = re.compile(
    r"(faaliyet|takvim|program|kurs|seminer|eğitim|egitim|antrenör|antrenor|hakem|"
    r"şampiyona|sampiyona|reglaman|seçme|secme|vize|turnuva|\.pdf$)",
    re.IGNORECASE,
)


def is_allowed_by_robots(url: str, session: requests.Session) -> bool:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = RobotFileParser()
    try:
        resp = session.get(robots_url, timeout=10)
        if resp.status_code == 200:
            rp.parse(resp.text.splitlines())
            return rp.can_fetch(USER_AGENT, url)
    except requests.RequestException:
        pass
    return True


def fetch_with_retry(session: requests.Session, url: str) -> requests.Response:
    last_exc: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            return resp
        except (requests.Timeout, requests.ConnectionError) as exc:
            last_exc = exc
            if attempt < MAX_RETRIES:
                print(f"  [Tekrar] Zaman aşımı/bağlantı hatası ({attempt}/{MAX_RETRIES}), {RETRY_WAIT_SEC:.0f} sn bekleniyor...")
                time.sleep(RETRY_WAIT_SEC)
        except requests.RequestException:
            raise
    assert last_exc is not None
    raise last_exc


def extract_relevant_links(base_url: str, html: str) -> list[dict]:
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


def send_telegram_summary(
    changes: list[dict],
    skipped: list[dict] | None = None,
    errors: list[dict] | None = None,
    total_targets: int = 0,
) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return

    skipped_count = len(skipped or [])
    error_count = len(errors or [])
    entries = [
        f"• [{ch['short']}] {ch['title']}\n{ch['detailUrl']}"
        for ch in changes[:12]
    ]

    def build_message(selected_entries: list[str]) -> str:
        lines = [
            "SporTakip — 15 Günlük Tarama Özeti",
            (
                f"Kontrol: {total_targets} adres | Yeni: {len(changes)} | "
                f"Manuel/Atlanan: {skipped_count} | Hata: {error_count}"
            ),
            "",
        ]
        if changes:
            lines.append("Öne çıkan yeni duyuru ve faaliyetler:")
            lines.extend(selected_entries)
            remaining = len(changes) - len(selected_entries)
            if remaining > 0:
                lines.append(f"... ve {remaining} kayıt daha.")
        else:
            lines.append("Bu taramada yeni duyuru veya değişiklik tespit edilmedi.")
        lines.extend([
            "",
            "Canlı takip: https://umitsivri.github.io/sportakip",
            "Destek olmak için GitHub'da yıldızla: https://github.com/umitsivri/sportakip",
        ])
        return "\n".join(lines)

    text = build_message(entries)
    while len(text) > 4000 and entries:
        entries.pop()
        text = build_message(entries)

    api_url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        response = requests.post(
            api_url,
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
            timeout=15,
        )
        response.raise_for_status()
        print("[Telegram] Özet mesajı gönderildi.")
    except requests.RequestException as exc:
        print(f"[Telegram] Gönderilemedi: {exc}")


def run_check() -> None:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"})

    prev_state = load_state()
    new_state: dict = {}
    changes: list[dict] = []
    skipped: list[dict] = []
    errors: list[dict] = []
    checked_at = datetime.now(timezone.utc).isoformat()

    for idx, target in enumerate(TARGETS):
        key = f"{target['id']}:{target['kind']}:{target['url']}"
        url = target["url"]

        if target.get("autoCheck") is False:
            reason = target.get("note", "manuel takip")
            print(f"[{idx + 1}/{len(TARGETS)}] Atlandı (manuel): {target['short']} ({target['kind']}) — {reason}")
            skipped.append({"short": target["short"], "url": url, "reason": reason})
            continue

        print(f"[{idx + 1}/{len(TARGETS)}] Kontrol: {target['short']} ({target['kind']}) -> {url}")

        if not is_allowed_by_robots(url, session):
            print(f"  [Atlandı] robots.txt izin vermedi: {url}")
            skipped.append({"short": target["short"], "url": url, "reason": "robots.txt"})
            continue

        try:
            resp = fetch_with_retry(session, url)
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
        "skipped": skipped,
        "errors": errors,
    })

    print(f"\nTamamlandı: {len(changes)} yeni değişiklik, {len(skipped)} manuel/atlanan, {len(errors)} erişim hatası.")
    send_telegram_summary(changes, skipped=skipped, errors=errors, total_targets=len(TARGETS))


if __name__ == "__main__":
    run_check()
