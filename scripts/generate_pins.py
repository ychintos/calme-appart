from __future__ import annotations

import html
import json
import os
import textwrap
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

POSTS_DIR = BASE_DIR / "content" / "posts"
MEDIA_DIR = BASE_DIR / "content" / "media" / "images"
MANIFEST_FILE = BASE_DIR / "content" / "media" / "manifest.json"
DOCS_DIR = BASE_DIR / "docs"
PINS_DIR = DOCS_DIR / "assets" / "pins"

SITE_NAME = os.getenv("SITE_NAME", "CalmeAppart").strip()
SITE_URL = os.getenv("SITE_URL", "https://ychintos.github.io/calme-appart").strip().rstrip("/")
INDEXNOW_KEY = os.getenv("INDEXNOW_KEY", "").strip()

PIN_W, PIN_H = 1000, 1500


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    win_fonts = Path(os.environ.get("WINDIR", "C:\\Windows")) / "Fonts"
    candidates = (
        ["segoeuib.ttf", "arialbd.ttf", "calibrib.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "calibri.ttf", "DejaVuSans.ttf"]
    )
    for fname in candidates:
        fpath = win_fonts / fname
        if fpath.exists():
            try:
                return ImageFont.truetype(str(fpath), size)
            except Exception:
                pass
    return ImageFont.load_default()


def create_pin_image(bg_path: Path | None, badge: str, title: str, subtitle: str, out_path: Path) -> None:
    if bg_path and bg_path.exists():
        base = Image.open(bg_path).convert("RGB")
        canvas = ImageOps.fit(base, (PIN_W, PIN_H), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    else:
        canvas = Image.new("RGB", (PIN_W, PIN_H), (20, 32, 42))

    # Degrade sombre progressif pour une lisibilite parfaite
    overlay = Image.new("RGBA", (PIN_W, PIN_H), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for y in range(PIN_H):
        ratio = y / float(PIN_H)
        if ratio < 0.35:
            alpha = int(55 + ratio * 120)
        else:
            alpha = int(min(238, 95 + (ratio - 0.35) * 235))
        odraw.line([(0, y), (PIN_W, y)], fill=(12, 16, 20, alpha))

    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(canvas)

    f_badge = load_font(30, bold=True)
    f_title = load_font(62, bold=True)
    f_sub = load_font(34, bold=False)
    f_brand = load_font(30, bold=True)

    # Bandeau marque en haut
    draw.rounded_rectangle([(64, 64), (360, 128)], radius=32, fill=(27, 82, 104))
    draw.text((96, 78), SITE_NAME.upper(), font=f_brand, fill=(255, 255, 255))

    # Badge categorie
    badge_txt = badge.upper()[:34]
    y_cursor = 720
    draw.text((68, y_cursor), badge_txt, font=f_badge, fill=(135, 206, 232))
    y_cursor += 58

    # Titre multi-lignes
    wrapped_title = textwrap.wrap(title, width=24)[:5]
    for line in wrapped_title:
        draw.text((68, y_cursor), line, font=f_title, fill=(255, 255, 255))
        y_cursor += 76

    # Sous-titre court
    y_cursor += 20
    wrapped_sub = textwrap.wrap(subtitle, width=42)[:3]
    for line in wrapped_sub:
        draw.text((68, y_cursor), line, font=f_sub, fill=(225, 230, 235))
        y_cursor += 46

    # Bouton visuel d'appel a l'action en bas
    cta_y = PIN_H - 140
    draw.rounded_rectangle([(68, cta_y), (580, cta_y + 72)], radius=36, fill=(255, 255, 255))
    draw.text((104, cta_y + 18), "Lire le guide complet  ->", font=f_badge, fill=(18, 22, 26))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="JPEG", quality=88, optimize=True)


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    PINS_DIR.mkdir(parents=True, exist_ok=True)

    # S'assurer que le fichier cle IndexNow est toujours present a la racine de docs/
    if INDEXNOW_KEY:
        (DOCS_DIR / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")

    manifest = {}
    if MANIFEST_FILE.exists():
        try:
            manifest = json.loads(MANIFEST_FILE.read_text(encoding="utf-8")).get("items", {})
        except Exception:
            pass

    def find_bg(key: str, fallback: str = "hero-home") -> Path | None:
        entry = manifest.get(key) or manifest.get(fallback)
        if not entry:
            return None
        info = entry.get("files", {}).get("main") or next(iter(entry.get("files", {}).values()), None)
        if not info:
            return None
        p = MEDIA_DIR / info["filename"]
        return p if p.exists() else None

    rss_items = []
    now_rfc = format_datetime(datetime.now(timezone.utc))

    # 1. Epingle pour chaque article publie
    if POSTS_DIR.exists():
        posts = []
        for p in POSTS_DIR.glob("*.json"):
            try:
                art = json.loads(p.read_text(encoding="utf-8"))
                if art.get("status") == "published":
                    posts.append(art)
            except Exception:
                continue
        posts.sort(key=lambda x: x.get("published_at", ""), reverse=True)

        for art in posts[:30]:
            slug = art["slug"]
            pin_file = PINS_DIR / f"{slug}.jpg"
            bg = find_bg(f"post-{slug}", fallback=f"cat-{art.get('category', 'solutions-locataires')}")
            create_pin_image(
                bg,
                art.get("category_label", "Acoustique appartement"),
                art["title"],
                art.get("summary", ""),
                pin_file,
            )
            link = f"{SITE_URL}/articles/{slug}.html"
            img_url = f"{SITE_URL}/assets/pins/{slug}.jpg"
            img_size = pin_file.stat().st_size
            try:
                pub_dt = datetime.strptime(art.get("published_at", ""), "%Y-%m-%d").replace(tzinfo=timezone.utc)
                pub_rfc = format_datetime(pub_dt)
            except Exception:
                pub_rfc = now_rfc

            rss_items.append(
                f"""    <item>
      <title>{html.escape(art['title'])}</title>
      <link>{html.escape(link)}</link>
      <guid isPermaLink="true">{html.escape(link)}</guid>
      <pubDate>{html.escape(pub_rfc)}</pubDate>
      <description>{html.escape(art.get('summary', art['title']))}</description>
      <enclosure url="{html.escape(img_url)}" length="{img_size}" type="image/jpeg"/>
      <media:content url="{html.escape(img_url)}" medium="image" type="image/jpeg" width="{PIN_W}" height="{PIN_H}"/>
    </item>"""
            )

    # 2. Epingle permanente pour l'outil interactif de diagnostic acoustique
    diag_pin = PINS_DIR / "diagnostic-bruit-appartement.jpg"
    create_pin_image(
        find_bg("hero-home"),
        "Outil gratuit locataires",
        "Quel type de bruit subissez-vous en appartement ?",
        "Faites le diagnostic en 10 secondes et obtenez un plan d'action realiste selon votre budget.",
        diag_pin,
    )
    diag_link = f"{SITE_URL}/#diagnostic"
    diag_img = f"{SITE_URL}/assets/pins/diagnostic-bruit-appartement.jpg"
    rss_items.append(
        f"""    <item>
      <title>Diagnostic acoustique gratuit : quelle solution contre le bruit en appartement ?</title>
      <link>{html.escape(diag_link)}</link>
      <guid isPermaLink="true">{html.escape(diag_link)}</guid>
      <pubDate>{html.escape(now_rfc)}</pubDate>
      <description>Selectionnez votre bruit (voisin, porte, rue, echo teletravail) et votre budget pour obtenir des gestes concrets sans travaux.</description>
      <enclosure url="{html.escape(diag_img)}" length="{diag_pin.stat().st_size}" type="image/jpeg"/>
      <media:content url="{html.escape(diag_img)}" medium="image" type="image/jpeg" width="{PIN_W}" height="{PIN_H}"/>
    </item>"""
    )

    rss_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{html.escape(SITE_NAME)} - Guides acoustique appartement</title>
    <link>{html.escape(SITE_URL + '/')}</link>
    <atom:link href="{html.escape(SITE_URL + '/pinterest-rss.xml')}" rel="self" type="application/rss+xml"/>
    <description>Solutions concretes et sans travaux contre le bruit en appartement.</description>
    <language>fr-FR</language>
    <lastBuildDate>{html.escape(now_rfc)}</lastBuildDate>
{"".join(rss_items)}
  </channel>
</rss>
"""
    (DOCS_DIR / "pinterest-rss.xml").write_text(rss_xml, encoding="utf-8")
    print(f"[OK] {len(rss_items)} epingle(s) Pinterest 1000x1500 et docs/pinterest-rss.xml generes.")


if __name__ == "__main__":
    main()