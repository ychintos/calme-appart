from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)
LOCK_FILE = BASE_DIR / ".pipeline.lock"
GIT_EXE = os.getenv("GIT_EXE", "git").strip() or "git"

logger = logging.getLogger("niche_pipeline")
logger.setLevel(logging.INFO)
fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

file_handler = RotatingFileHandler(
    LOGS_DIR / "automation.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
)
file_handler.setFormatter(fmt)
stream_handler = logging.StreamHandler(sys.stdout)
stream_handler.setFormatter(fmt)
logger.addHandler(file_handler)
logger.addHandler(stream_handler)


def acquire_lock(max_age_sec: int = 1800) -> bool:
    if LOCK_FILE.exists():
        age = time.time() - LOCK_FILE.stat().st_mtime
        if age < max_age_sec:
            logger.warning("Une autre execution est deja en cours (.pipeline.lock). Arret.")
            return False
        logger.warning("Verrou obsolete detecte, reinitialisation.")
    LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")
    return True


def release_lock() -> None:
    try:
        if LOCK_FILE.exists():
            LOCK_FILE.unlink()
    except OSError:
        pass


def run_cmd(cmd: list[str], cwd: Path = BASE_DIR, check: bool = True) -> subprocess.CompletedProcess:
    logger.info("Execution : %s", " ".join(cmd))
    res = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    if res.stdout.strip():
        logger.info(res.stdout.strip())
    if res.stderr.strip():
        logger.warning(res.stderr.strip())
    if check and res.returncode != 0:
        raise RuntimeError(f"Commande echouee (code {res.returncode}) : {' '.join(cmd)}")
    return res


def git_publish(commit_msg: str) -> None:
    auto_push = os.getenv("AUTO_GIT_PUSH", "true").strip().lower() == "true"
    if not auto_push:
        logger.info("AUTO_GIT_PUSH=false : commit/push ignores.")
        return

    if not (BASE_DIR / ".git").exists():
        logger.warning("Depot Git non initialise. Publication Git ignoree.")
        return

    run_cmd([GIT_EXE, "add", "-A"])
    status = run_cmd([GIT_EXE, "status", "--porcelain"], check=False)
    if not status.stdout.strip():
        logger.info("Aucun changement a publier.")
        return

    run_cmd([GIT_EXE, "commit", "-m", commit_msg])

    remote = run_cmd([GIT_EXE, "remote", "get-url", "origin"], check=False)
    if remote.returncode != 0 or not remote.stdout.strip():
        logger.warning("Aucun remote GitHub 'origin' configure. Commit local cree, push ignore.")
        return

    pull_res = run_cmd([GIT_EXE, "pull", "--rebase", "origin", "main"], check=False)
    if pull_res.returncode != 0:
        logger.warning("Pull --rebase echoue, annulation du rebase pour garder le depot propre.")
        run_cmd([GIT_EXE, "rebase", "--abort"], check=False)

    push_res = run_cmd([GIT_EXE, "push", "origin", "HEAD"], check=False)
    if push_res.returncode != 0:
        logger.error("Echec du git push (verifier la connexion Internet ou l'authentification GitHub).")
    else:
        logger.info("Site pousse sur GitHub avec succes.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Orchestrateur du site de niche")
    parser.add_argument(
        "--mode",
        choices=["bootstrap", "generate", "refresh", "build", "maintenance"],
        required=True,
    )
    args = parser.parse_args()

    if not acquire_lock():
        sys.exit(0)

    try:
        py = sys.executable
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        if args.mode == "bootstrap":
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_article.py"), "--count", "3", "--pause", "7"])
            run_cmd([py, str(BASE_DIR / "scripts" / "build_site.py")])

        elif args.mode == "generate":
            # Recharge automatiquement la file de sujets si < 5 en attente
            run_cmd([py, str(BASE_DIR / "scripts" / "refill_topics.py")], check=False)
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_article.py"), "--count", "1"])
            run_cmd([py, str(BASE_DIR / "scripts" / "build_site.py")])
            git_publish(f"Nouvel article publie ({today})")

        elif args.mode == "refresh":
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_article.py"), "--refresh"])
            run_cmd([py, str(BASE_DIR / "scripts" / "build_site.py")])
            git_publish(f"Mise a jour hebdomadaire du site ({today})")
            run_cmd([py, str(BASE_DIR / "scripts" / "maintenance.py")], check=False)

        elif args.mode == "build":
            run_cmd([py, str(BASE_DIR / "scripts" / "build_site.py")])
            git_publish(f"Reconstruction manuelle du site ({today})")

        elif args.mode == "maintenance":
            run_cmd([py, str(BASE_DIR / "scripts" / "maintenance.py")])

        logger.info("Pipeline termine avec succes (mode=%s).", args.mode)
    except Exception as exc:
        logger.exception("Erreur fatale dans le pipeline : %s", exc)
        sys.exit(1)
    finally:
        release_lock()


if __name__ == "__main__":
    main()