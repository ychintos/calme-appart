from __future__ import annotations
import sys as _qb_sys
from pathlib import Path as _qb_Path
if str(_qb_Path(__file__).resolve().parent) not in _qb_sys.path:
    _qb_sys.path.insert(0, str(_qb_Path(__file__).resolve().parent))
import quality_boost  # noqa: E402, F401

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

TOPICS_FILE = BASE_DIR / "config" / "topics_queue.json"
POSTS_DIR = BASE_DIR / "content" / "posts"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
AI_MODEL = os.getenv("AI_MODEL", "").strip()
AUTO_PUBLISH = os.getenv("AUTO_PUBLISH", "true").strip().lower() == "true"
ENABLE_AI_REVIEW = os.getenv("ENABLE_AI_REVIEW", "true").strip().lower() == "true"
VALID_PRODUCT_TYPES = {"rideaux", "joints", "panneaux", "tapis", "casques", "sonometres"}

_DISCOVERED_MODELS: list[str] | None = None
_ACTIVE_MODEL: str | None = None


def _model_sort_key(name: str) -> tuple:
    low = name.lower()
    if "flash" in low and "lite" not in low:
        tier = 0
    elif "flash" in low:
        tier = 1
    elif "pro" in low:
        tier = 2
    else:
        tier = 3

    is_latest = 1 if low.endswith("-latest") else 0
    match = re.search(r"gemini-(\d+)(?:\.(\d+))?", low)
    major = int(match.group(1)) if match else 0
    minor = int(match.group(2)) if (match and match.group(2)) else 0
    is_unstable = 1 if any(tag in low for tag in ("exp", "preview", "experimental")) else 0
    return (tier, -is_latest, -major, -minor, is_unstable, low)


def discover_gemini_models() -> list[str]:
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY est absente dans .env. Ajoutez votre cle Google AI Studio avant de generer."
        )

    url = "https://generativelanguage.googleapis.com/v1beta/models"
    headers = {"x-goog-api-key": GEMINI_API_KEY}
    excluded = (
        "embedding", "imagen", "veo", "tts", "audio", "robotics",
        "computer-use", "deep-research", "live", "aqa", "image",
        "vision", "gemma", "learnlm", "nano", "dialog",
    )
    found: list[str] = []
    page_token = None

    try:
        for _ in range(5):
            params = {"pageSize": 100}
            if page_token:
                params["pageToken"] = page_token
            resp = requests.get(url, headers=headers, params=params, timeout=30)
            if resp.status_code in (401, 403) or (
                resp.status_code == 400 and ("API_KEY_INVALID" in resp.text or "API key not valid" in resp.text)
            ):
                raise RuntimeError(
                    f"Cle API Gemini refusee ({resp.status_code}) : verifiez votre cle dans .env. Detail : {resp.text[:250]}"
                )
            resp.raise_for_status()
            payload = resp.json()
            for model in payload.get("models", []):
                methods = model.get("supportedGenerationMethods", [])
                if "generateContent" not in methods:
                    continue
                name = str(model.get("name", "")).removeprefix("models/").strip()
                low = name.lower()
                if not low.startswith("gemini-"):
                    continue
                if any(bad in low for bad in excluded):
                    continue
                if name not in found:
                    found.append(name)
            page_token = payload.get("nextPageToken")
            if not page_token:
                break
    except RuntimeError:
        raise
    except Exception as exc:
        print(f"[API] Impossible de lister les modeles automatiquement ({exc}).", file=sys.stderr)
        return []

    found.sort(key=_model_sort_key)
    return found


def get_models_to_try() -> list[str]:
    global _DISCOVERED_MODELS
    if _DISCOVERED_MODELS is None:
        _DISCOVERED_MODELS = discover_gemini_models()

    ordered: list[str] = []
    if _ACTIVE_MODEL:
        ordered.append(_ACTIVE_MODEL)
    if _DISCOVERED_MODELS:
        if AI_MODEL and AI_MODEL in _DISCOVERED_MODELS and AI_MODEL not in ordered:
            ordered.append(AI_MODEL)
        for m in _DISCOVERED_MODELS:
            if m not in ordered:
                ordered.append(m)
    else:
        for m in (AI_MODEL, "gemini-flash-latest", "gemini-3-flash", "gemini-2.5-flash"):
            if m and m not in ordered:
                ordered.append(m)
    return ordered[:6]


def detect_and_save_best_model() -> str:
    models = discover_gemini_models()
    if not models:
        raise RuntimeError(
            "Aucun modele Gemini compatible avec generateContent n'a ete trouve pour votre cle API."
        )
    best = models[0]
    print(f"[OK] {len(models)} modele(s) disponible(s) detecte(s) : {', '.join(models[:6])}")
    print(f"[OK] Meilleur modele retenu automatiquement : {best}")

    env_path = BASE_DIR / ".env"
    if env_path.exists():
        text = env_path.read_text(encoding="utf-8")
        if re.search(r"(?m)^AI_MODEL=.*$", text):
            text = re.sub(r"(?m)^AI_MODEL=.*$", f"AI_MODEL={best}", text)
        else:
            text = text.rstrip() + f"\nAI_MODEL={best}\n"
        env_path.write_text(text, encoding="utf-8")
        print(f"[OK] AI_MODEL={best} enregistre dans .env")
    return best


def call_gemini_json(prompt: str, max_retries: int = 3, temperature: float = 0.6) -> dict:
    global _ACTIVE_MODEL
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY est absente dans .env. Ajoutez votre cle Google AI Studio avant de generer."
        )

    models_to_try = get_models_to_try()
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY,
    }
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "responseMimeType": "application/json",
        },
    }

    delays = [5, 15, 30]
    last_error = None

    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        for attempt in range(max_retries):
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=120)
                if resp.status_code in (401, 403):
                    raise RuntimeError(
                        f"Cle API Gemini refusee ({resp.status_code}) : verifiez votre cle. Detail : {resp.text[:250]}"
                    )
                if resp.status_code == 400:
                    if "API_KEY_INVALID" in resp.text or "API key not valid" in resp.text:
                        raise RuntimeError(
                            f"Cle API Gemini invalide (400) : verifiez votre cle dans .env. Detail : {resp.text[:250]}"
                        )
                    print(f"[API] Modele {model_name} incompatible (400), essai du modele suivant...", file=sys.stderr)
                    last_error = f"400 sur {model_name}: {resp.text[:180]}"
                    break
                if resp.status_code == 404:
                    print(f"[API] Modele {model_name} indisponible (404), essai du modele suivant...", file=sys.stderr)
                    last_error = f"Modele {model_name} introuvable (404)"
                    break
                if resp.status_code in (429, 500, 502, 503, 504):
                    last_error = f"Code HTTP {resp.status_code} sur {model_name}"
                    if attempt < max_retries - 1:
                        wait_s = delays[min(attempt, len(delays) - 1)]
                        print(
                            f"[API] Code {resp.status_code} sur {model_name}. Nouvelle tentative dans {wait_s}s...",
                            file=sys.stderr,
                        )
                        time.sleep(wait_s)
                        continue
                    print(f"[API] Quota ou serveur sature sur {model_name}, essai du modele suivant...", file=sys.stderr)
                    break

                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates", [])
                if not candidates:
                    raise RuntimeError(f"Reponse Gemini sans candidat exploitable : {str(data)[:300]}")

                parts = candidates[0].get("content", {}).get("parts", [])
                text_parts = [p.get("text", "") for p in parts if p.get("text") and not p.get("thought")]
                if not text_parts:
                    text_parts = [p.get("text", "") for p in parts if p.get("text")]
                raw_text = "".join(text_parts).strip()
                raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
                raw_text = re.sub(r"\s*```$", "", raw_text)

                try:
                    parsed = json.loads(raw_text, strict=False)
                except json.JSONDecodeError:
                    start = raw_text.find("{")
                    end = raw_text.rfind("}")
                    if start != -1 and end != -1 and end > start:
                        parsed = json.loads(raw_text[start : end + 1], strict=False)
                    else:
                        raise

                _ACTIVE_MODEL = model_name
                return parsed

            except (requests.RequestException, json.JSONDecodeError) as exc:
                last_error = exc
                if attempt < max_retries - 1:
                    wait_s = delays[min(attempt, len(delays) - 1)]
                    print(f"[API] Erreur temporaire ({exc}). Reessai dans {wait_s}s...", file=sys.stderr)
                    time.sleep(wait_s)
                else:
                    break

    raise RuntimeError(f"Echec de l'appel Gemini sur tous les modeles testes : {last_error}")


def validate_article_payload(data: dict) -> list[str]:
    errors = []
    for field in ("title", "meta_description", "summary", "content_markdown", "faq"):
        if field not in data or not data[field]:
            errors.append(f"Champ manquant ou vide : {field}")

    content = str(data.get("content_markdown", ""))
    word_count = len(re.findall(r"\b\w+\b", content))
    if word_count < 700:
        errors.append(f"Contenu trop court ({word_count} mots, minimum 700)")
    if "## " not in content:
        errors.append("Aucun sous-titre H2 (##) detecte dans le Markdown")

    faq = data.get("faq", [])
    if not isinstance(faq, list) or len(faq) < 3:
        errors.append("FAQ insuffisante (minimum 3 questions/reponses)")
    else:
        for item in faq:
            if not isinstance(item, dict) or not item.get("question") or not item.get("answer"):
                errors.append("Element FAQ mal forme")
                break
    return errors


def build_generation_prompt(topic: dict, extra_note: str = "") -> str:
    return f"""Tu es un technicien en acoustique du batiment redigeant un guide pratique pour des particuliers en appartement en France (locataires et proprietaires).

Sujet de l'article : {topic['title_idea']}
Mot-cle principal : {topic['target_keyword']}
Categorie : {topic['category_label']}

Regles editoriales strictes :
1. Ecris en francais clair, concret, sans remplissage ni cliches IA ("Dans un monde ou...", "En conclusion, il est important de noter...").
2. Sois physiquement honnete : distingue toujours l'isolation phonique (bloquer un bruit venant d'une autre piece ou de la rue) de l'absorption acoustique (reduire l'echo dans la piece). Ne promets jamais de miracle en decibels.
3. SECURITE OBLIGATOIRE : ne conseille JAMAIS de boucher une entree d'air de fenetre ou une bouche de VMC (risque d'humidite, moisissures et monoxyde de carbone).
4. N'invente AUCUNE etude scientifique, aucune marque fictive, aucun lien URL et aucune statistique inventee. Donne des fourchettes de prix realistes en euros en precisant qu'elles sont indicatives.
5. Le corps de l'article (`content_markdown`) doit faire entre 950 et 1350 mots, structure avec :
   - Une reponse directe au probleme des le premier paragraphe (sans titre H1, car le titre est affiche par le gabarit).
   - 4 a 6 sections `##` claires (diagnostic, principe physique simple, methode pas a pas, erreurs frequentes a eviter, budget indicatif).
   - Un tableau comparatif en Markdown pertinent (au moins 3 lignes et 3 colonnes).
   - Des listes a puces concretes et actionnables.
6. Ajoute une FAQ de 4 questions reelles que se posent les lecteurs avec des reponses concises (2 a 4 phrases chacune).
{extra_note}

Retourne STRICTEMENT un objet JSON valide avec ces cles exactes :
{{
  "title": "Titre accrocheur et precis en francais (50 a 68 caracteres)",
  "meta_description": "Meta description SEO informative (135 a 160 caracteres)",
  "summary": "Resume concret de l'essentiel en 2 a 3 phrases.",
  "content_markdown": "Corps complet en Markdown (sans H1 au debut).",
  "faq": [
    {{"question": "...", "answer": "..."}}
  ],
  "recommended_product_types": ["liste de 1 a 3 cles parmi : rideaux, joints, panneaux, tapis, casques, sonometres"]
}}"""


def review_and_polish_article(draft: dict) -> dict:
    prompt = f"""Tu es un redacteur en chef exigeant et ingenieur acousticien. Relis et corrige cet article JSON avant publication.

Points a verifier et corriger imperativement :
1. Supprime tout cliche IA ("Dans un monde ou", "Il est essentiel de noter", "En somme", "N'hesitez pas").
2. Verifie la rigueur physique : aucune confusion entre isolation phonique (bloquer un bruit externe) et absorption acoustique (reduire la reverberation interne). Aucune promesse irrealiste en dB.
3. Securite : si la ventilation ou les entrees d'air sont mentionnees, rappelle de ne JAMAIS obstruer une ventilation/VMC.
4. Verifie qu'il n'y a aucune URL inventee, aucune etude inventee et que le tableau Markdown est bien formate.
5. Conserve une longueur riche (au moins 900 mots) et toutes les cles JSON exactes.

Brouillon JSON a ameliorer :
{json.dumps(draft, ensure_ascii=False)}

Retourne UNIQUEMENT l'objet JSON corrige avec les memes cles exactes."""

    try:
        print("[REVIEW] 2e passe IA (verification qualite, physique et securite)...")
        time.sleep(3)
        polished = call_gemini_json(prompt, max_retries=2, temperature=0.3)
        if "recommended_product_types" not in polished:
            polished["recommended_product_types"] = draft.get("recommended_product_types", [])
        errors = validate_article_payload(polished)
        if errors:
            print(f"[REVIEW] Relecture ecartee ({'; '.join(errors)}), conservation de la version 1 validee.")
            return draft
        print("[REVIEW] Article relu et ameliore avec succes.")
        return polished
    except Exception as exc:
        print(f"[REVIEW] Relecture ignoree suite a erreur temporaire ({exc}), conservation de la version 1.")
        return draft


def load_topics() -> list[dict]:
    with open(TOPICS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_topics(topics: list[dict]) -> None:
    with open(TOPICS_FILE, "w", encoding="utf-8") as f:
        json.dump(topics, f, ensure_ascii=False, indent=2)


def generate_next_article() -> Path | None:
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    topics = load_topics()
    next_topic = next((t for t in topics if t.get("status") == "pending"), None)

    if not next_topic:
        print("[INFO] Plus aucun sujet en attente dans config/topics_queue.json.")
        return None

    slug = next_topic["slug"]
    out_file = POSTS_DIR / f"{slug}.json"
    if out_file.exists():
        next_topic["status"] = "done"
        save_topics(topics)
        print(f"[INFO] L'article {slug} existe deja, marque comme traite.")
        return out_file

    print(f"[GEN] Generation en cours : {next_topic['title_idea']}")
    prompt = build_generation_prompt(next_topic)
    data = call_gemini_json(prompt)
    errors = validate_article_payload(data)

    if errors:
        print(f"[GEN] Contenu incomplet ({'; '.join(errors)}). Relance avec consigne renforcee...")
        retry_note = f"\nCorrection obligatoire suite a une premiere version refusee : {'; '.join(errors)}. Developpe davantage les exemples pratiques et respecte toutes les cles JSON."
        data = call_gemini_json(build_generation_prompt(next_topic, extra_note=retry_note))
        errors = validate_article_payload(data)
        if errors:
            raise RuntimeError(f"Validation echouee apres relance pour {slug} : {'; '.join(errors)}")

    if ENABLE_AI_REVIEW:
        data = review_and_polish_article(data)

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    raw_types = data.get("recommended_product_types", next_topic.get("product_types", []))
    clean_types = [t for t in raw_types if t in VALID_PRODUCT_TYPES]
    if not clean_types:
        clean_types = [t for t in next_topic.get("product_types", []) if t in VALID_PRODUCT_TYPES]

    word_count = len(re.findall(r"\b\w+\b", data["content_markdown"]))
    reading_minutes = max(3, round(word_count / 210))

    article_record = {
        "slug": slug,
        "title": data["title"].strip(),
        "meta_description": data["meta_description"].strip(),
        "summary": data["summary"].strip(),
        "category": next_topic["category"],
        "category_label": next_topic["category_label"],
        "target_keyword": next_topic["target_keyword"],
        "product_types": clean_types,
        "content_markdown": data["content_markdown"].strip(),
        "faq": data["faq"][:5],
        "word_count": word_count,
        "reading_minutes": reading_minutes,
        "published_at": now_iso,
        "updated_at": now_iso,
        "status": "published" if AUTO_PUBLISH else "draft",
        "ai_assisted": True,
        "ai_reviewed": ENABLE_AI_REVIEW,
    }

    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(article_record, f, ensure_ascii=False, indent=2)

    next_topic["status"] = "done"
    next_topic["generated_at"] = now_iso
    save_topics(topics)

    print(f"[OK] Article cree : {out_file.name} ({word_count} mots, modele={_ACTIVE_MODEL}, statut={article_record['status']})")
    return out_file


def refresh_oldest_article(min_age_days: int = 45) -> Path | None:
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date()
    candidates = []

    for path in POSTS_DIR.glob("*.json"):
        with open(path, "r", encoding="utf-8") as f:
            art = json.load(f)
        if art.get("status") != "published":
            continue
        upd_str = art.get("updated_at") or art.get("published_at")
        try:
            upd_date = datetime.strptime(upd_str, "%Y-%m-%d").date()
        except Exception:
            continue
        age = (today - upd_date).days
        if age >= min_age_days:
            candidates.append((age, path, art))

    if not candidates:
        print(f"[INFO] Aucun article publie de plus de {min_age_days} jours a actualiser.")
        return None

    candidates.sort(key=lambda x: x[0], reverse=True)
    age, path, art = candidates[0]
    print(f"[REFRESH] Actualisation de {art['slug']} (dernier edit il y a {age} jours)")

    prompt = f"""Tu dois mettre a jour un guide pratique d'acoustique domestique en francais pour le rendre encore plus utile.
Titre : {art['title']}
Resume actuel : {art['summary']}
Extrait du contenu actuel : {art['content_markdown'][:1200]}

Ajoute UNIQUEMENT :
1. Un court encadre pratique (120 a 180 mots, en Markdown avec sous-titre `## Checklist de verification rapide`) donnant 5 verifications concretes avant achat ou pose.
2. Une nouvelle question/reponse pertinente pour enrichir la FAQ (qui ne repete pas les questions existantes).

N'invente aucune marque, aucune URL ni statistique fictive. Ne conseille jamais de boucher une ventilation/VMC.
Retourne STRICTEMENT un JSON valide :
{{
  "addition_markdown": "## Checklist de verification rapide\\n\\n...",
  "extra_faq": {{"question": "...", "answer": "..."}}
}}"""

    update_data = call_gemini_json(prompt)
    addition = str(update_data.get("addition_markdown", "")).strip()
    extra_faq = update_data.get("extra_faq")

    if addition and "## Checklist de verification rapide" not in art["content_markdown"]:
        art["content_markdown"] = art["content_markdown"].rstrip() + "\n\n" + addition
    if isinstance(extra_faq, dict) and extra_faq.get("question") and extra_faq.get("answer"):
        art.setdefault("faq", []).append(extra_faq)

    art["updated_at"] = today.strftime("%Y-%m-%d")
    art["word_count"] = len(re.findall(r"\b\w+\b", art["content_markdown"]))
    art["reading_minutes"] = max(3, round(art["word_count"] / 210))

    with open(path, "w", encoding="utf-8") as f:
        json.dump(art, f, ensure_ascii=False, indent=2)

    print(f"[OK] Article actualise : {path.name}")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generateur d'articles via Gemini API")
    parser.add_argument("--count", type=int, default=1, help="Nombre de nouveaux articles a generer")
    parser.add_argument("--refresh", action="store_true", help="Actualiser l'article le plus ancien")
    parser.add_argument("--detect-model", action="store_true", help="Detecter et enregistrer le meilleur modele actif")
    parser.add_argument("--pause", type=int, default=6, help="Pause en secondes entre deux appels API")
    args = parser.parse_args()

    if args.detect_model:
        detect_and_save_best_model()
        return

    if args.refresh:
        min_age = int(os.getenv("REFRESH_MIN_AGE_DAYS", "45"))
        refresh_oldest_article(min_age_days=min_age)
        return

    for i in range(args.count):
        res = generate_next_article()
        if res is None:
            break
        if i < args.count - 1:
            time.sleep(args.pause)


if __name__ == "__main__":
    main()