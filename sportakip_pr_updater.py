#!/usr/bin/env python3
"""
SporTakip — Yarı Otomatik activities.json Pull Request Öneri Betiği

Amaç:
- 15 günlük taramada `changes.json` içine düşen yeni HTML/PDF bağlantılarını okur.
- `GEMINI_API_KEY` GitHub Actions secret'ı tanımlıysa, metinden yalnızca açıkça yazan
  tarihli 2027+ etkinlikleri çıkarıp `activities.json` dosyasına ekler.
- `GEMINI_API_KEY` tanımlı değilse hiçbir hata vermeden sessizce çıkar.
- Canlı siteyi doğrudan değiştirmez; GitHub Actions bu değişikliği onayınıza
  sunulan bir Pull Request olarak açar.
"""

from __future__ import annotations

import io
import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

CHANGES_FILE = Path("changes.json")
ACTIVITIES_FILE = Path("activities.json")
MAX_LINKS_PER_RUN = 8
REQUEST_TIMEOUT = 30
GEMINI_MODEL = "gemini-3.5-flash-lite"
ALLOWED_TYPES = {"Şampiyona", "Seçme / Eleme", "Kamp", "Kurs / Seminer"}
ALLOWED_STATUSES = {"Yaklaşan", "Başvuruya Açık"}


def set_has_changes(value: bool) -> None:
    output_path = os.getenv("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"has_changes={'true' if value else 'false'}\n")


def parse_iso_date(value: Any) -> date | None:
    text = str(value or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def fetch_text(url: str, is_pdf: bool = False) -> str:
    import requests

    resp = requests.get(
        url,
        timeout=REQUEST_TIMEOUT,
        headers={"User-Agent": "SporTakipMonitor/1.2 (+https://umitsivri.github.io/sportakip/)"},
    )
    resp.raise_for_status()
    content_type = resp.headers.get("Content-Type", "").lower()
    if is_pdf or "pdf" in content_type or url.lower().endswith(".pdf"):
        if PdfReader is None:
            return ""
        reader = PdfReader(io.BytesIO(resp.content))
        parts = []
        for page in reader.pages[:6]:
            txt = page.extract_text() or ""
            if txt.strip():
                parts.append(txt)
        return "\n".join(parts)[:12000]
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:12000]


def extract_events_with_gemini(api_key: str, fed_id: str, url: str, page_text: str) -> list[dict[str, Any]]:
    import requests

    if not page_text.strip():
        return []
    prompt = f"""
Aşağıdaki resmi Türkiye spor federasyonu duyuru/takvim metninden SADECE açıkça başlangıç ve bitiş tarihi (YYYY-AA-GG formatında, 2027 veya sonrası) yazan gerçek spor faaliyetlerini JSON dizisi olarak çıkar.
Tarihi belirsiz veya tahmini olan hiçbir şeyi ekleme; uygun kayıt yoksa [] döndür.

Alanlar:
- title (string)
- start (YYYY-MM-DD)
- end (YYYY-MM-DD)
- deadline (opsiyonel, YYYY-MM-DD)
- city (şehir adı veya "Belirlenecek")
- venue (opsiyonel, salon/tesis adı)
- category (ör. "Büyükler", "Gençler", "Yıldızlar", "Antrenör / Hakem", "Para Spor", "Genel")
- type ("Şampiyona" | "Seçme / Eleme" | "Kamp" | "Kurs / Seminer")
- status ("Yaklaşan" | "Başvuruya Açık")

Kaynak URL: {url}
Metin:
{page_text}
""".strip()

    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
    }
    resp = requests.post(endpoint, json=payload, timeout=45)
    resp.raise_for_status()
    data = resp.json()
    raw = data["candidates"][0]["content"]["parts"][0]["text"]
    items = json.loads(raw)
    if not isinstance(items, list):
        return []

    cleaned = []
    for item in items:
        if not isinstance(item, dict):
            continue
        start = str(item.get("start", "")).strip()
        end = str(item.get("end", start)).strip()
        title = str(item.get("title", "")).strip()
        start_date = parse_iso_date(start)
        end_date = parse_iso_date(end)
        if not title or not start_date or not end_date or end_date < start_date:
            continue
        if start_date.year < 2027:
            continue
        event_type = str(item.get("type", "Şampiyona")).strip()
        status = str(item.get("status", "Yaklaşan")).strip()
        entry: dict[str, Any] = {
            "fedId": fed_id,
            "title": title,
            "start": start,
            "end": end,
            "city": str(item.get("city", "Belirlenecek")).strip() or "Belirlenecek",
            "category": str(item.get("category", "Genel")).strip() or "Genel",
            "type": event_type if event_type in ALLOWED_TYPES else "Şampiyona",
            "status": status if status in ALLOWED_STATUSES else "Yaklaşan",
            "detailUrl": url,
            "note": "Otomatik PR önerisi — onaylamadan önce resmi duyuruyla doğrulayın.",
        }
        deadline = str(item.get("deadline", "")).strip()
        if parse_iso_date(deadline):
            entry["deadline"] = deadline
        venue = str(item.get("venue", "")).strip()
        if venue:
            entry["venue"] = venue
        cleaned.append(entry)
    return cleaned


def main() -> None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("GEMINI_API_KEY tanimli degil; otomatik PR adimi atlandi.")
        set_has_changes(False)
        return
    if not CHANGES_FILE.exists() or not ACTIVITIES_FILE.exists():
        print("changes.json veya activities.json bulunamadi; atlandi.")
        set_has_changes(False)
        return

    changes = json.loads(CHANGES_FILE.read_text(encoding="utf-8"))
    new_changes = changes.get("newChanges", [])
    if not new_changes:
        print("Yeni degisiklik yok; PR onerisi olusturulmayacak.")
        set_has_changes(False)
        return

    activities: list[dict[str, Any]] = json.loads(ACTIVITIES_FILE.read_text(encoding="utf-8"))
    existing_keys = {
        (a.get("fedId", ""), a.get("title", "").lower().strip(), a.get("start", ""))
        for a in activities
    }

    added = 0
    for ch in new_changes[:MAX_LINKS_PER_RUN]:
        url = ch.get("detailUrl", "").strip()
        fed_id = ch.get("fedId", "").strip()
        if not url or not fed_id:
            continue
        try:
            text = fetch_text(url, is_pdf=bool(ch.get("isPdf")))
            extracted = extract_events_with_gemini(api_key, fed_id, url, text)
        except Exception as exc:
            print(f"[UYARI] {fed_id} ({url}) islenemedi: {exc}")
            continue
        for ev in extracted:
            key = (ev["fedId"], ev["title"].lower().strip(), ev["start"])
            if key in existing_keys:
                continue
            ev["id"] = f"auto_{ev['fedId']}_{ev['start'].replace('-', '')}_{len(activities)+1}"
            activities.append(ev)
            existing_keys.add(key)
            added += 1

    if added == 0:
        print("Yeni tarihli etkinlik bulunamadi.")
        set_has_changes(False)
        return

    activities.sort(key=lambda x: (x.get("start", ""), x.get("fedId", "")))
    ACTIVITIES_FILE.write_text(json.dumps(activities, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    set_has_changes(True)
    print(f"{added} yeni etkinlik activities.json icin PR onerisi olarak yazildi.")


if __name__ == "__main__":
    main()
