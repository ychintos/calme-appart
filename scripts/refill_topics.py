from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

TOPICS_FILE = BASE_DIR / "config" / "topics_queue.json"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
AI_MODEL = os.getenv("AI_MODEL", "gemini-2.5-flash").strip()

VALID_CATEGORIES = {
    "solutions-locataires": "Solutions locataires",
    "isolation-portes-fenetres": "Portes et fenetres",
    "murs-plafonds-sols": "Murs, plafonds et sols",
    "acoustique-teletravail": "Teletravail et echo",
    "equipements-mesure": "Equipements et mesure",
}
VALID_PRODUCT_TYPES = {"rideaux", "joints", "panneaux", "tapis", "casques", "sonometres"}


def slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    norm = norm.lower()
    norm = re.sub(r"[^a-z0-9]+", "-", norm).strip("-")
    return norm[:75].rstrip("-")


def call_gemini_json(prompt: str, max_retries: int = 3) -> dict | list:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY absente dans .env.")

    models_to_try = []
    for m in (AI_MODEL, "gemini-2.5-flash", "gemini-2.5-flash-lite"):
        if m and m not in models_to_try:
            models_to_try.append(m)

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY,
    }
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.7,
            "responseMimeType": "application/json",
        },
    }

    delays = [5, 15, 30]
    last_error = None

    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        for attempt in range(max_retries):
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=90)
                if resp.status_code == 404:
                    last_error = f"Modele {model_name} introuvable"
                    break
                if resp.status_code in (400, 401, 403):
                    raise RuntimeError(f"Erreur API Gemini ({resp.status_code}) : {resp.text[:250]}")
                if resp.status_code in (429, 500, 502, 503, 504):
                    time.sleep(delays[min(attempt, len(delays) - 1)])
                    continue
                resp.raise_for_status()
                data = resp.json()
                parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                raw_text = "".join(p.get("text", "") for p in parts).strip()
                raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
                raw_text = re.sub(r"\s*```$", "", raw_text)
                return json.loads(raw_text, strict=False)
            except (requests.RequestException, json.JSONDecodeError) as exc:
                last_error = exc
                if attempt < max_retries - 1:
                    time.sleep(delays[min(attempt, len(delays) - 1)])
                else:
                    break

    raise RuntimeError(f"Echec Gemini lors du renouvellement de sujets : {last_error}")


def refill_if_needed(min_pending: int = 5, batch_size: int = 12) -> int:
    if not TOPICS_FILE.exists():
        print("[WARN] config/topics_queue.json introuvable.")
        return 0

    with open(TOPICS_FILE, "r", encoding="utf-8") as f:
        topics = json.load(f)

    pending_count = sum(1 for t in topics if t.get("status") == "pending")
    if pending_count >= min_pending:
        print(f"[INFO] Stock de sujets suffisant ({pending_count} en attente, seuil={min_pending}).")
        return 0

    if not GEMINI_API_KEY:
        print("[WARN] Impossible de recharger les sujets : GEMINI_API_KEY absente.")
        return 0

    existing_slugs = {t.get("slug", "") for t in topics}
    existing_titles = [t.get("title_idea", "") for t in topics[-40:]]
    next_id = max((int(t.get("id", 0)) for t in topics), default=0) + 1

    prompt = f"""Tu es un stratege SEO francophone specialise en acoustique domestique et reduction du bruit en appartement.
Propose exactement {batch_size} NOUVEAUX sujets d'articles pratiques a forte intention de recherche (locataires, teletravail, bruits de voisinage, equipements mesurables).

Ne repete AUCUN des sujets existants suivants :
{json.dumps(existing_titles, ensure_ascii=False)}

Categories autorisees (cle exacte) :
{json.dumps(list(VALID_CATEGORIES.keys()), ensure_ascii=False)}

Types de produits autorises (1 a 3 cles par sujet) :
["rideaux", "joints", "panneaux", "tapis", "casques", "sonometres"]

Retourne STRICTEMENT un objet JSON valide de cette forme :
{{
  "topics": [
    {{
      "slug": "slug-court-en-minuscules-sans-accents",
      "title_idea": "Titre precis et utile en francais",
      "category": "solutions-locataires",
      "target_keyword": "requete principale tapee sur google",
      "product_types": ["joints", "rideaux"]
    }}
  ]
}}"""

    print(f"[REFILL] Stock bas ({pending_count} sujet(s) restant(s)). Generation de {batch_size} nouveaux sujets...")
    res = call_gemini_json(prompt)
    raw_topics = res.get("topics", []) if isinstance(res, dict) else res
    if not isinstance(raw_topics, list):
        print("[WARN] Reponse inattendue de Gemini pour les nouveaux sujets.")
        return 0

    added = 0
    for item in raw_topics:
        if not isinstance(item, dict):
            continue
        title_idea = str(item.get("title_idea", "")).strip()
        raw_slug = str(item.get("slug", "")).strip() or title_idea
        clean_slug = slugify(raw_slug)
        if not title_idea or not clean_slug or clean_slug in existing_slugs:
            continue

        cat = str(item.get("category", "")).strip()
        if cat not in VALID_CATEGORIES:
            cat = "solutions-locataires"

        ptypes = [p for p in item.get("product_types", []) if p in VALID_PRODUCT_TYPES]
        if not ptypes:
            ptypes = ["panneaux"]

        kw = str(item.get("target_keyword", "")).strip() or title_idea.lower()[:60]

        topics.append({
            "id": next_id,
            "slug": clean_slug,
            "title_idea": title_idea,
            "category": cat,
            "category_label": VALID_CATEGORIES[cat],
            "target_keyword": kw,
            "product_types": ptypes[:3],
            "status": "pending",
        })
        existing_slugs.add(clean_slug)
        next_id += 1
        added += 1

    if added > 0:
        with open(TOPICS_FILE, "w", encoding="utf-8") as f:
            json.dump(topics, f, ensure_ascii=False, indent=2)
        print(f"[OK] {added} nouveau(x) sujet(s) ajoute(s) dans config/topics_queue.json.")
    else:
        print("[WARN] Aucun sujet valide ajoute.")
    return added


def main() -> None:
    parser = argparse.ArgumentParser(description="Recharge automatiquement la file de sujets")
    parser.add_argument("--min-pending", type=int, default=5)
    parser.add_argument("--batch", type=int, default=12)
    args = parser.parse_args()
    refill_if_needed(min_pending=args.min_pending, batch_size=args.batch)


if __name__ == "__main__":
    main()