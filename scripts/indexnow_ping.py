from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DOCS_DIR = BASE_DIR / "docs"
SITE_URL = os.getenv("SITE_URL", "https://ychintos.github.io/calme-appart").strip().rstrip("/")
INDEXNOW_KEY = os.getenv("INDEXNOW_KEY", "").strip()


def main() -> None:
    if not INDEXNOW_KEY:
        print("[WARN] INDEXNOW_KEY absente dans .env, ping ignore.")
        return

    parsed = urlparse(SITE_URL)
    host = parsed.netloc
    key_location = f"{SITE_URL}/{INDEXNOW_KEY}.txt"

    urls = [f"{SITE_URL}/"]
    sitemap_path = DOCS_DIR / "sitemap.xml"
    if sitemap_path.exists():
        try:
            tree = ET.parse(sitemap_path)
            root = tree.getroot()
            for loc in root.iter():
                if loc.tag.endswith("loc") and loc.text:
                    u = loc.text.strip()
                    if u not in urls:
                        urls.append(u)
        except Exception:
            pass

    payload = {
        "host": host,
        "key": INDEXNOW_KEY,
        "keyLocation": key_location,
        "urlList": urls[:50],
    }

    try:
        resp = requests.post(
            "https://api.indexnow.org/indexnow",
            json=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=20,
        )
        if resp.status_code in (200, 202):
            print(f"[OK] IndexNow notifie avec succes ({len(urls)} URLs envoyees a Bing/Qwant/DuckDuckGo).")
        else:
            print(f"[INFO] Reponse IndexNow HTTP {resp.status_code} (normal si le fichier cle vient tout juste d'etre pousse sur GitHub Pages).")
    except Exception as exc:
        print(f"[WARN] Ping IndexNow ignore ({exc}).")


if __name__ == "__main__":
    main()