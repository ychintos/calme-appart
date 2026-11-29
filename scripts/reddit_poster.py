from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

POSTS_DIR = BASE_DIR / "content" / "posts"
CONFIG_FILE = BASE_DIR / "config" / "reddit_config.json"
HISTORY_FILE = BASE_DIR / "config" / "reddit_history.json"
PROFILE_DIR = BASE_DIR / "config" / "reddit_browser_profile"
LOG_FILE = BASE_DIR / "logs" / "reddit_auto.log"

SITE_URL = os.getenv("SITE_URL", "https://ychintos.github.io/calme-appart").strip().rstrip("/")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
AI_MODEL = os.getenv("AI_MODEL", "gemini-flash-latest").strip()


def log(msg: str) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_json(path: Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_published_articles() -> list[dict]:
    articles = []
    if not POSTS_DIR.exists():
        return articles
    for p in sorted(POSTS_DIR.glob("*.json")):
        try:
            art = json.loads(p.read_text(encoding="utf-8"))
            if art.get("status") == "published":
                articles.append(art)
        except Exception:
            continue
    return articles


def extract_key_bullets(md: str, max_items: int = 3) -> list[str]:
    bullets = []
    for line in md.splitlines():
        m = re.match(r"^\s*[-*]\s+(.+)$", line)
        if m:
            clean = re.sub(r"[*_`#]", "", m.group(1)).strip()
            if 25 <= len(clean) <= 180:
                bullets.append(clean)
        if len(bullets) >= max_items:
            break
    return bullets


def build_natural_post_fallback(article: dict, article_url: str) -> tuple[str, str]:
    title_variants = [
        f"Retour pratique : {article['title']}",
        f"Pour ceux qui galèrent avec le bruit en appart : {article['title'].lower()}",
        f"Petit récap physique et budget : {article['title']}",
        f"Ce qui marche vraiment (et ce qui ne sert à rien) : {article['title'].lower()}",
    ]
    title = random.choice(title_variants)[:290]

    bullets = extract_key_bullets(article.get("content_markdown", ""))
    bullet_block = "\n".join(f"- {b}" for b in bullets) if bullets else ""

    intros = [
        "Je vois souvent passer des questions sur le bruit en appartement, donc je partage un petit résumé pratique pour éviter les achats inutiles :",
        "Petit partage pour les locataires ou propriétaires qui cherchent à calmer un appartement sans exploser le budget :",
        "Si ça peut éviter à certains de jeter de l'argent dans de la mousse inefficace, voici l'essentiel à retenir :",
    ]
    outros = [
        f"J'ai mis le détail complet (étapes, erreurs à éviter et budget) ici si certains veulent creuser : {article_url}",
        f"Pour ceux qui veulent le guide détaillé avec les comparatifs, c'est par ici : {article_url}",
        f"La méthode complète pas à pas est dispo ici si besoin : {article_url}",
    ]

    parts = [random.choice(intros), article.get("summary", "").strip()]
    if bullet_block:
        parts.append("Points clés :\n" + bullet_block)
    parts.append(random.choice(outros))
    parts.append("Si vous avez testé d'autres solutions qui ont bien fonctionné chez vous, je suis preneur des retours.")
    return title, "\n\n".join(p for p in parts if p)


def build_natural_post_gemini(article: dict, article_url: str, subreddit_name: str) -> tuple[str, str] | None:
    if not GEMINI_API_KEY:
        return None
    prompt = f"""Tu es un utilisateur francophone sur Reddit (r/{subreddit_name}) qui partage un retour pratique utile sur l'acoustique en appartement.
Ton ton doit etre 100% naturel, sobre, conversationnel, SANS ton publicitaire, SANS emojis excessifs, SANS mots vendeurs ("decouvrez", "incroyable", "cliquez ici").

Sujet de l'article : {article['title']}
Resume : {article.get('summary', '')}
Extrait : {article.get('content_markdown', '')[:1200]}
Lien a glisser discretement a la fin : {article_url}

Redige un post Reddit court (100 a 170 mots) avec :
- Un titre naturel (max 110 caracteres)
- 2 a 3 conseils concrets directement utiles dans le texte
- Une phrase sobre a la fin donnant le lien pour ceux qui veulent le guide complet, suivie d'une question ouverte a la communaute.

Reponds STRICTEMENT en JSON :
{{"title": "...", "body": "..."}}"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{AI_MODEL}:generateContent"
    headers = {"Content-Type": "application/json", "x-goog-api-key": GEMINI_API_KEY}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.75, "responseMimeType": "application/json"},
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=35)
        if resp.status_code != 200:
            return None
        parts = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
        raw = "".join(p.get("text", "") for p in parts if p.get("text") and not p.get("thought")).strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
        data = json.loads(raw, strict=False)
        t = str(data.get("title", "")).strip()
        b = str(data.get("body", "")).strip()
        if t and b and article_url in b:
            return t[:290], b
    except Exception:
        return None
    return None


def interactive_login() -> None:
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    print("\n=================================================================")
    print("  CONNEXION UNIQUE A REDDIT")
    print("=================================================================")
    print("1. Une fenetre Chromium va s'ouvrir sur Reddit.")
    print("2. Connectez-vous normalement a votre compte Reddit.")
    print("3. Une fois connecte (votre pseudo visible en haut), revenez ici")
    print("   et appuyez sur ENTREE pour sauvegarder votre session.")
    print("=================================================================\n")

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={"width": 1280, "height": 820},
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://old.reddit.com/login", wait_until="domcontentloaded")
        input("Appuyez sur ENTREE ici une fois que vous etes connecte sur Reddit... ")
        ctx.close()
    log("[OK] Session navigateur Reddit enregistree localement.")


def publish_via_browser(target_sub: str, title: str, body: str, visible: bool = False) -> str:
    if not PROFILE_DIR.exists():
        raise RuntimeError("Aucune session Reddit sauvegardee. Double-cliquez d'abord sur connexion_reddit.bat.")

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=not visible,
            viewport={"width": 1280, "height": 820},
            args=["--disable-blink-features=AutomationControlled"],
        )
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            submit_url = f"https://old.reddit.com/r/{target_sub}/submit?selftext=true"
            page.goto(submit_url, wait_until="domcontentloaded", timeout=45000)
            time.sleep(random.uniform(2.0, 4.0))

            # Verifier si on est toujours connecte
            if "login" in page.url.lower() or page.locator("form#login_login-main").count() > 0:
                raise RuntimeError("Session Reddit expiree. Relancez connexion_reddit.bat pour vous reconnecter.")

            title_box = page.locator("textarea[name='title']").first
            text_box = page.locator("textarea[name='text']").first
            if title_box.count() == 0 or text_box.count() == 0:
                raise RuntimeError(f"Formulaire de publication texte introuvable sur r/{target_sub} (peut-etre restreint).")

            title_box.click()
            time.sleep(random.uniform(0.4, 1.0))
            title_box.fill(title)
            time.sleep(random.uniform(0.8, 1.8))

            text_box.click()
            time.sleep(random.uniform(0.4, 1.0))
            text_box.fill(body)
            time.sleep(random.uniform(1.0, 2.2))

            # Selectionner un flair si le bouton est present
            flair_btn = page.locator("a.flairselectbtn").first
            if flair_btn.count() > 0 and flair_btn.is_visible():
                try:
                    flair_btn.click()
                    time.sleep(1.0)
                    first_flair = page.locator(".flairselector li").first
                    if first_flair.count() > 0:
                        first_flair.click()
                        time.sleep(0.5)
                        save_btn = page.locator(".flairselector button[type='submit']").first
                        if save_btn.count() > 0:
                            save_btn.click()
                            time.sleep(0.8)
                except Exception:
                    pass

            # Verifier s'il y a un CAPTCHA (frequent avec un compte a 1 karma)
            if page.locator("iframe[src*='recaptcha'], .g-recaptcha").count() > 0:
                raise RuntimeError(
                    f"Reddit demande un CAPTCHA sur r/{target_sub} (compte trop recent ou karma trop bas). "
                    "Postez quelques commentaires normaux manuellement pendant 2-3 jours pour faire disparaitre le CAPTCHA."
                )

            submit_btn = page.locator("button[name='submit']").first
            submit_btn.click()

            # Attendre la redirection vers le post publie (/comments/)
            for _ in range(25):
                time.sleep(1.0)
                if "/comments/" in page.url:
                    return page.url
                err_el = page.locator(".status.error, .error.RATELIMIT, .error.BAD_CAPTCHA").first
                if err_el.count() > 0 and err_el.is_visible():
                    err_txt = err_el.inner_text().strip()
                    if err_txt:
                        raise RuntimeError(f"Reddit a refuse le post sur r/{target_sub} : {err_txt}")

            raise RuntimeError(f"Publication non confirmee apres 25s (URL actuelle : {page.url})")
        finally:
            ctx.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Publication Reddit via Playwright (sans cle API)")
    parser.add_argument("--login", action="store_true", help="Ouvre Reddit pour enregistrer votre session")
    parser.add_argument("--dry-run", action="store_true", help="Affiche le post sans publier")
    parser.add_argument("--visible", action="store_true", help="Affiche la fenetre Chromium pendant la publication")
    args = parser.parse_args()

    if args.login:
        interactive_login()
        return

    cfg = load_json(CONFIG_FILE, {"subreddits": ["brico", "immobilier"], "use_gemini_rewrite": True})
    history = load_json(HISTORY_FILE, {"posted": [], "last_post_ts": 0})

    min_h = float(cfg.get("min_hours_between_posts", 20))
    elapsed_h = (time.time() - float(history.get("last_post_ts", 0))) / 3600.0
    if not args.dry_run and history.get("last_post_ts", 0) > 0 and elapsed_h < (min_h - 0.5):
        log(f"[SKIP] Dernier post il y a seulement {elapsed_h:.1f}h (minimum {min_h}h). Rien publie.")
        return

    articles = load_published_articles()
    if not articles:
        log("[INFO] Aucun article publie dans content/posts. Lancez d'abord generer_article.bat.")
        return

    subreddits = list(cfg.get("subreddits", []))
    already_done = {(item["slug"], item["subreddit"].lower()) for item in history.get("posted", [])}
    candidates = [
        (art, sub)
        for art in articles
        for sub in subreddits
        if (art["slug"], sub.lower()) not in already_done
    ]
    if not candidates:
        log("[INFO] Tous les articles publies ont deja ete partages sur les subreddits configures.")
        return

    article, target_sub = random.choice(candidates)
    article_url = f"{SITE_URL}/articles/{article['slug']}.html"

    post_pair = build_natural_post_gemini(article, article_url, target_sub) if cfg.get("use_gemini_rewrite", True) else None
    if not post_pair:
        post_pair = build_natural_post_fallback(article, article_url)
    title, body = post_pair

    if args.dry_run:
        log(f"[DRY-RUN] Cible : r/{target_sub} | Article : {article['slug']}")
        print("\n--- APERCU DU POST REDDIT ---")
        print(f"TITRE : {title}\n")
        print(body)
        print("-----------------------------\n")
        return

    try:
        post_url = publish_via_browser(target_sub, title, body, visible=args.visible)
    except Exception as exc:
        log(f"[ERREUR] {exc}")
        sys.exit(1)

    history.setdefault("posted", []).append({
        "slug": article["slug"],
        "subreddit": target_sub,
        "permalink": post_url,
        "posted_at": datetime.now(timezone.utc).isoformat(),
    })
    history["last_post_ts"] = time.time()
    save_json(HISTORY_FILE, history)
    log(f"[OK] Publie sur r/{target_sub} : {post_url}")


if __name__ == "__main__":
    main()