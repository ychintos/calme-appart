from __future__ import annotations

import json
import os
import zipfile
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

BACKUP_DIR = Path.home() / "Backups_CalmeAppart"
REPORT_FILE = BASE_DIR / "rapport_sante.txt"
SITE_URL = os.getenv("SITE_URL", "").strip().rstrip("/")


def create_backup(max_keep: int = 5) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    zip_path = BACKUP_DIR / f"backup_calmeappart_{stamp}.zip"

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        env_file = BASE_DIR / ".env"
        if env_file.exists():
            zf.write(env_file, arcname=".env")
        for folder_name in ("config", "content"):
            folder = BASE_DIR / folder_name
            if not folder.exists():
                continue
            for fpath in folder.rglob("*"):
                if fpath.is_file():
                    zf.write(fpath, arcname=str(fpath.relative_to(BASE_DIR)))

    backups = sorted(BACKUP_DIR.glob("backup_calmeappart_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in backups[max_keep:]:
        try:
            old.unlink()
        except OSError:
            pass
    return zip_path


def check_url(url: str) -> str:
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        r = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
        if 200 <= r.status_code < 400:
            return f"OK ({r.status_code})"
        if r.status_code in (403, 503):
            return f"Bloque par anti-bot ({r.status_code}) - a verifier au clic si besoin"
        return f"ERREUR HTTP {r.status_code}"
    except requests.RequestException as exc:
        return f"INACCESSIBLE ({exc.__class__.__name__})"


def run_maintenance() -> None:
    lines = []
    now_str = datetime.now().strftime("%d/%m/%Y a %H:%M")
    lines.append("=" * 70)
    lines.append(f"  RAPPORT DE SANTE CALMEAPPART - {now_str}")
    lines.append("=" * 70)

    # 1. Sauvegarde
    try:
        zip_path = create_backup()
        lines.append(f"\n[1] SAUVEGARDE : OK")
        lines.append(f"    Fichier cree : {zip_path}")
        lines.append(f"    Dossier hors GitHub (securise) : {BACKUP_DIR}")
    except Exception as exc:
        lines.append(f"\n[1] SAUVEGARDE : ERREUR ({exc})")

    # 2. Statistiques du site
    posts_dir = BASE_DIR / "content" / "posts"
    pub_count = 0
    draft_count = 0
    if posts_dir.exists():
        for p in posts_dir.glob("*.json"):
            try:
                art = json.loads(p.read_text(encoding="utf-8"))
                if art.get("status") == "published":
                    pub_count += 1
                else:
                    draft_count += 1
            except Exception:
                pass

    pending_topics = 0
    topics_file = BASE_DIR / "config" / "topics_queue.json"
    if topics_file.exists():
        try:
            topics = json.loads(topics_file.read_text(encoding="utf-8"))
            pending_topics = sum(1 for t in topics if t.get("status") == "pending")
        except Exception:
            pass

    lines.append(f"\n[2] CONTENU DU SITE")
    lines.append(f"    Articles publies      : {pub_count}")
    lines.append(f"    Articles en brouillon : {draft_count}")
    lines.append(f"    Sujets en attente     : {pending_topics} (recharge auto sous 5)")

    # 3. Etat en ligne
    lines.append(f"\n[3] VERIFICATION EN LIGNE")
    if SITE_URL:
        lines.append(f"    Accueil     ({SITE_URL}/) : {check_url(SITE_URL + '/')}")
        lines.append(f"    Sitemap XML ({SITE_URL}/sitemap.xml) : {check_url(SITE_URL + '/sitemap.xml')}")
    else:
        lines.append("    SITE_URL non renseigne dans .env")

    # 4. Liens affilies
    lines.append(f"\n[4] LIENS AFFILIES (config/affiliates.json)")
    aff_file = BASE_DIR / "config" / "affiliates.json"
    active_links = 0
    if aff_file.exists():
        try:
            aff = json.loads(aff_file.read_text(encoding="utf-8"))
            for cat_key, cat_data in aff.get("categories", {}).items():
                for item in cat_data.get("items", []):
                    u = str(item.get("url", "")).strip()
                    if u:
                        active_links += 1
                        lines.append(f"    - [{cat_key}] {item.get('name', 'Produit')} : {check_url(u)}")
        except Exception as exc:
            lines.append(f"    Erreur lecture affiliates.json : {exc}")
    if active_links == 0:
        lines.append("    Aucun lien affilie actif pour le moment (normal avant le Mois 3).")
        lines.append("    Quand vous serez pret : double-cliquez sur ajouter_lien_affilie.bat")

    # 5. Dernieres lignes du journal
    lines.append(f"\n[5] DERNIERES ACTIVITES AUTOMATIQUES (logs/automation.log)")
    log_file = BASE_DIR / "logs" / "automation.log"
    if log_file.exists():
        tail = log_file.read_text(encoding="utf-8", errors="replace").splitlines()[-8:]
        for l in tail:
            lines.append("    " + l)
    else:
        lines.append("    Aucune execution planifiee enregistree pour l'instant.")

    lines.append("\n" + "=" * 70)
    REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] Rapport de sante genere : {REPORT_FILE}")


if __name__ == "__main__":
    run_maintenance()