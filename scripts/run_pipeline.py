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
        cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300
    )
    if res.stdout.strip():
        logger.info(res.stdout.strip())
    if res.stderr.strip():
        logger.warning(res.stderr.strip())
    if check and res.returncode != 0:
        raise RuntimeError(f"Commande echouee (code {res.returncode}) : {' '.join(cmd)}")
    return res


def git_publish(commit_msg: str) -> None:
    if os.getenv("AUTO_GIT_PUSH", "true").strip().lower() != "true":
        return
    if not (BASE_DIR / ".git").exists():
        return
    run_cmd([GIT_EXE, "add", "-A"])
    status = run_cmd([GIT_EXE, "status", "--porcelain"], check=False)
    if not status.stdout.strip():
        logger.info("Aucun changement a publier.")
        return
    run_cmd([GIT_EXE, "commit", "-m", commit_msg])
    pull_res = run_cmd([GIT_EXE, "pull", "--rebase", "origin", "main"], check=False)
    if pull_res.returncode != 0:
        run_cmd([GIT_EXE, "rebase", "--abort"], check=False)
    push_res = run_cmd([GIT_EXE, "push", "origin", "HEAD"], check=False)
    if push_res.returncode != 0:
        logger.error("Echec du git push.")
    else:
        logger.info("Site pousse sur GitHub avec succes.")
        run_cmd([sys.executable, str(BASE_DIR / "scripts" / "indexnow_ping.py")], check=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Orchestrateur du site CalmeAppart")
    parser.add_argument("--mode", choices=["bootstrap", "generate", "refresh", "build", "maintenance"], required=True)
    args = parser.parse_args()

    if not acquire_lock():
        sys.exit(0)

    try:
        py = sys.executable
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        fetch_script = BASE_DIR / "scripts" / "fetch_images.py"

        if args.mode == "bootstrap":
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_article.py"), "--count", "3", "--pause", "7"])
            if fetch_script.exists():
                run_cmd([py, str(fetch_script)], check=False)
            run_cmd([py, str(BASE_DIR / "scripts" / "build_site.py")])
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_pins.py")], check=False)

        elif args.mode == "generate":
            if (BASE_DIR / "scripts" / "refill_topics.py").exists():
                run_cmd([py, str(BASE_DIR / "scripts" / "refill_topics.py")], check=False)
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_article.py"), "--count", "1"])
            if fetch_script.exists():
                run_cmd([py, str(fetch_script)], check=False)
            run_cmd([py, str(BASE_DIR / "scripts" / "build_site.py")])
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_pins.py")], check=False)
            git_publish(f"Nouvel article publie ({today})")

        elif args.mode == "refresh":
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_article.py"), "--refresh"])
            if fetch_script.exists():
                run_cmd([py, str(fetch_script)], check=False)
            run_cmd([py, str(BASE_DIR / "scripts" / "build_site.py")])
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_pins.py")], check=False)
            git_publish(f"Mise a jour hebdomadaire du site ({today})")
            if (BASE_DIR / "scripts" / "maintenance.py").exists():
                run_cmd([py, str(BASE_DIR / "scripts" / "maintenance.py")], check=False)

        elif args.mode == "build":
            if fetch_script.exists():
                run_cmd([py, str(fetch_script)], check=False)
            run_cmd([py, str(BASE_DIR / "scripts" / "build_site.py")])
            run_cmd([py, str(BASE_DIR / "scripts" / "generate_pins.py")], check=False)
            git_publish(f"Reconstruction du site ({today})")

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