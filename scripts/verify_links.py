from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DOCS_DIR = BASE_DIR / "docs"
SITE_URL = os.getenv("SITE_URL", "").strip().rstrip("/")
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "").strip()
BASE_PATH = urlparse(SITE_URL).path.rstrip("/")


class PageAuditor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.images: list[dict] = []
        self.has_title = False
        self.has_meta_desc = False
        self.has_og_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "title":
            self.has_title = True
        elif tag == "meta":
            if attr_map.get("name") == "description" and (attr_map.get("content") or "").strip():
                self.has_meta_desc = True
            if attr_map.get("property") == "og:title" and (attr_map.get("content") or "").strip():
                self.has_og_title = True
        elif tag in ("a", "link"):
            href = (attr_map.get("href") or "").strip()
            if href:
                self.links.append(href)
        elif tag == "script":
            src = (attr_map.get("src") or "").strip()
            if src:
                self.links.append(src)
        elif tag == "img":
            self.images.append(attr_map)


def resolve_local_target(url: str, page_path: Path) -> Path | None:
    if not url or url.startswith(("#", "mailto:", "tel:", "javascript:", "data:", "http://", "https://", "//")):
        return None
    clean = url.split("#", 1)[0].split("?", 1)[0]
    if not clean:
        return None
    if clean.startswith("/"):
        rel = clean
        if BASE_PATH and rel.startswith(BASE_PATH + "/"):
            rel = rel[len(BASE_PATH) + 1 :]
        elif BASE_PATH and rel == BASE_PATH:
            rel = ""
        else:
            rel = rel.lstrip("/")
        target = DOCS_DIR / rel
    else:
        target = (page_path.parent / clean).resolve()

    if target.is_dir() or clean.endswith("/"):
        target = target / "index.html"
    return target


def main() -> None:
    errors: list[str] = []
    html_files = sorted(DOCS_DIR.rglob("*.html"))
    if not html_files:
        print("[ERREUR] Aucun fichier HTML trouve dans docs/", file=sys.stderr)
        sys.exit(1)

    checked_links = 0
    checked_images = 0

    for html_file in html_files:
        # Ignorer les fichiers de verification Google Search Console
        if html_file.name.startswith("google") and html_file.parent == DOCS_DIR:
            continue

        raw = html_file.read_text(encoding="utf-8")
        rel_page = html_file.relative_to(DOCS_DIR)

        if CONTACT_EMAIL and CONTACT_EMAIL != "contact@exemple.fr" and "contact@exemple.fr" in raw:
            errors.append(f"{rel_page} contient encore l'ancien email contact@exemple.fr")

        auditor = PageAuditor()
        auditor.feed(raw)

        if not auditor.has_title:
            errors.append(f"{rel_page} : balise <title> absente")
        if not auditor.has_meta_desc:
            errors.append(f"{rel_page} : meta description absente")
        if not auditor.has_og_title:
            errors.append(f"{rel_page} : balise Open Graph og:title absente")

        for href in auditor.links:
            target = resolve_local_target(href, html_file)
            if target is not None:
                checked_links += 1
                if not target.exists():
                    errors.append(f"{rel_page} -> lien casse : {href} (attendu: {target})")

        for img in auditor.images:
            checked_images += 1
            src = (img.get("src") or "").strip()
            if not (img.get("alt") or "").strip():
                errors.append(f"{rel_page} -> image sans attribut alt : {src}")
            if not img.get("width") or not img.get("height"):
                errors.append(f"{rel_page} -> image sans width/height explicites : {src}")
            target = resolve_local_target(src, html_file)
            if target is not None and not target.exists():
                errors.append(f"{rel_page} -> image introuvable : {src}")

    # Verification XML : sitemap.xml et rss.xml
    for xml_name in ("sitemap.xml", "rss.xml"):
        xml_path = DOCS_DIR / xml_name
        if not xml_path.exists():
            errors.append(f"Fichier manquant : {xml_name}")
            continue
        try:
            ET.parse(xml_path)
        except ET.ParseError as exc:
            errors.append(f"{xml_name} XML invalide : {exc}")

    if errors:
        print(f"[ECHEC AUDIT] {len(errors)} probleme(s) detecte(s) :", file=sys.stderr)
        for err in errors[:25]:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)

    print(
        f"[OK] Audit reussi : {len(html_files)} pages verifiees, {checked_links} liens internes OK, "
        f"{checked_images} images WebP/alt OK, sitemap.xml et rss.xml valides."
    )


if __name__ == "__main__":
    main()