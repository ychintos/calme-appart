from __future__ import annotations

import io
import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv
from PIL import Image, ImageOps

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

PIXABAY_API_KEY = (os.getenv("PIXABAY_API_KEY", "") or os.getenv("PIXABAY_API_KEY", "")).strip()
POSTS_DIR = BASE_DIR / "content" / "posts"
MEDIA_DIR = BASE_DIR / "content" / "media"
IMAGES_CACHE_DIR = MEDIA_DIR / "images"
MANIFEST_FILE = MEDIA_DIR / "manifest.json"
HTTP_HEADERS = {"User-Agent": "CalmeAppartSite/1.0 (+https://ychintos.github.io/calme-appart/)"}

CATEGORY_QUERIES = {
    "solutions-locataires": (
        "modern living room",
        "Salon d’appartement calme et lumineux à l’aménagement épuré",
    ),
    "isolation-portes-fenetres": (
        "window curtains room",
        "Fenêtre d’appartement équipée de rideaux épais laissant passer la lumière naturelle",
    ),
    "murs-plafonds-sols": (
        "wooden floor rug",
        "Pièce d’appartement avec parquet et tapis épais favorisant le confort acoustique",
    ),
    "acoustique-teletravail": (
        "home office desk",
        "Bureau de télétravail épuré dans un appartement calme",
    ),
    "equipements-mesure": (
        "headphones desk",
        "Casque audio minimaliste posé sur un bureau moderne",
    ),
}

KEYWORD_QUERY_RULES = [
    (("porte", "entree", "paliere"), "wooden door interior", "Porte d’entrée en bois dans un appartement moderne"),
    (("rideau", "rideaux", "fenetre", "volet", "vitrage", "rue"), "window curtains", "Rideaux épais installés devant une fenêtre d’appartement"),
    (("teletravail", "bureau", "visioconference", "micro", "clavier", "chaise"), "minimalist home office", "Poste de télétravail sobre et organisé dans une pièce calme"),
    (("tapis", "parquet", "sol", "pas", "voisin"), "living room rug", "Salon minimaliste doté d’un tapis dense sur parquet"),
    (("lave-linge", "vibration", "refrigerateur", "cuisine", "canalisation"), "modern kitchen interior", "Intérieur d’appartement moderne et épuré"),
    (("casque", "bouchon", "sommeil", "bruit-rose", "bruit-brun", "basses"), "headphones minimalist", "Casque audio à réduction de bruit dans un coin calme"),
    (("sonometre", "mesurer", "decibel", "diagnostic", "visite"), "modern apartment interior", "Intérieur d’appartement contemporain lumineux"),
    (("panneau", "tasseaux", "mousse", "echo", "reverberation", "salon", "bibliotheque", "mur"), "wood interior wall", "Mur d’intérieur moderne habillé de bois et de matériaux absorbants"),
]


def load_manifest() -> dict:
    if MANIFEST_FILE.exists():
        try:
            return json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"items": {}}


def save_manifest(manifest: dict) -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_FILE.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def pixabay_search(query: str, per_page: int = 12, min_width: int = 1200) -> list[dict]:
    if not PIXABAY_API_KEY:
        raise RuntimeError("PIXABAY_API_KEY est absente dans .env.")

    url = "https://pixabay.com/api/"
    params = {
        "key": PIXABAY_API_KEY,
        "q": query[:95],
        "image_type": "photo",
        "orientation": "horizontal",
        "safesearch": "true",
        "per_page": per_page,
    }
    if min_width > 0:
        params["min_width"] = min_width

    for attempt in range(3):
        resp = requests.get(url, params=params, headers=HTTP_HEADERS, timeout=30)
        if resp.status_code in (400, 401, 403):
            raise RuntimeError(
                f"Cle API Pixabay refusee ({resp.status_code}) : {resp.text[:200]}. Verifiez votre cle sur https://pixabay.com/api/docs/"
            )
        if resp.status_code == 429:
            time.sleep(10 * (attempt + 1))
            continue
        resp.raise_for_status()
        return resp.json().get("hits", [])
    return []


def download_and_optimize(photo: dict, key: str, sizes: list[tuple[str, int, int]], alt_fr: str) -> dict:
    IMAGES_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    src_url = photo.get("largeImageURL") or photo.get("webformatURL")
    if not src_url:
        raise RuntimeError(f"Aucune URL image exploitable pour {key}")

    resp = requests.get(src_url, headers=HTTP_HEADERS, timeout=45)
    resp.raise_for_status()

    img = Image.open(io.BytesIO(resp.content))
    img = ImageOps.exif_transpose(img).convert("RGB")

    generated_files = {}
    for suffix, target_w, target_h in sizes:
        filename = f"{key}{suffix}.webp"
        out_path = IMAGES_CACHE_DIR / filename
        cropped = ImageOps.fit(img, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        cropped.save(out_path, format="WEBP", quality=82, method=6)
        generated_files[suffix or "main"] = {
            "filename": filename,
            "width": target_w,
            "height": target_h,
        }

    user_name = str(photo.get("user") or "Contributeur Pixabay").strip()
    user_id = photo.get("user_id")
    author_url = f"https://pixabay.com/users/{user_name}-{user_id}/" if user_id else "https://pixabay.com/"

    return {
        "pexels_id": photo.get("id"),
        "photographer": user_name,
        "photographer_url": author_url,
        "pexels_url": photo.get("pageURL", "https://pixabay.com/"),
        "alt": alt_fr,
        "files": generated_files,
    }


def pick_unused_photo(photos: list[dict], used_ids: set[int]) -> dict | None:
    for p in photos:
        pid = p.get("id")
        if pid and pid not in used_ids:
            return p
    return photos[0] if photos else None


def query_for_article(art: dict) -> tuple[str, str]:
    slug = str(art.get("slug", "")).lower()
    title = str(art.get("title", "")).strip()
    for triggers, q, alt_prefix in KEYWORD_QUERY_RULES:
        if any(t in slug for t in triggers):
            return q, f"{alt_prefix} — illustration pour « {title} »"
    cat = art.get("category", "solutions-locataires")
    q, alt_base = CATEGORY_QUERIES.get(cat, CATEGORY_QUERIES["solutions-locataires"])
    return q, f"{alt_base} — {title}"


def ensure_image(manifest: dict, used_ids: set[int], key: str, query: str, alt_fr: str, sizes: list[tuple[str, int, int]]) -> None:
    existing = manifest["items"].get(key)
    if existing:
        all_present = all((IMAGES_CACHE_DIR / info["filename"]).exists() for info in existing.get("files", {}).values())
        if all_present:
            if existing.get("pexels_id"):
                used_ids.add(existing["pexels_id"])
            return

    print(f"  [PIXABAY] Recherche photo pour '{key}' ({query})...")
    photos = pixabay_search(query, min_width=1200)
    if not photos:
        photos = pixabay_search(query, min_width=0)
    if not photos:
        photos = pixabay_search("modern apartment interior", min_width=0)
    chosen = pick_unused_photo(photos, used_ids)
    if not chosen:
        raise RuntimeError(f"Aucune photo Pixabay trouvee pour '{key}'.")

    entry = download_and_optimize(chosen, key, sizes, alt_fr)
    manifest["items"][key] = entry
    if entry.get("pexels_id"):
        used_ids.add(entry["pexels_id"])
    save_manifest(manifest)
    time.sleep(0.6)


def main() -> None:
    manifest = load_manifest()
    used_ids: set[int] = {
        v.get("pexels_id") for v in manifest.get("items", {}).values() if v.get("pexels_id")
    }

    ensure_image(
        manifest,
        used_ids,
        "hero-home",
        "minimalist living room",
        "Intérieur d’appartement minimaliste et lumineux évoquant le calme acoustique",
        [("", 1600, 960), ("-sm", 800, 480)],
    )

    for cat_slug, (q, alt_fr) in CATEGORY_QUERIES.items():
        ensure_image(
            manifest,
            used_ids,
            f"cat-{cat_slug}",
            q,
            alt_fr,
            [("", 1200, 720), ("-card", 640, 384)],
        )

    if POSTS_DIR.exists():
        for path in sorted(POSTS_DIR.glob("*.json")):
            try:
                art = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if art.get("status") != "published":
                continue
            slug = art["slug"]
            q, alt_fr = query_for_article(art)
            ensure_image(
                manifest,
                used_ids,
                f"post-{slug}",
                q,
                alt_fr,
                [("", 1200, 720), ("-card", 640, 384)],
            )

    print(f"[OK] {len(manifest['items'])} photo(s) Pixabay optimisee(s) en WebP dans {IMAGES_CACHE_DIR}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[ERREUR PIXABAY] {exc}", file=sys.stderr)
        sys.exit(1)