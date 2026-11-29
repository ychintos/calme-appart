from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
AFF_FILE = BASE_DIR / "config" / "affiliates.json"


def load_aff() -> dict:
    with open(AFF_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_aff(data: dict) -> None:
    with open(AFF_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def update_amazon_tag() -> bool:
    tag = input("\nEntrez votre Tag Partenaire Amazon (ex: calmeappart-21) : ").strip()
    if not tag:
        print("Annule.")
        return False
    text = ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ""
    if re.search(r"(?m)^AMAZON_TAG=.*$", text):
        text = re.sub(r"(?m)^AMAZON_TAG=.*$", f"AMAZON_TAG={tag}", text)
    else:
        text = text.rstrip() + f"\nAMAZON_TAG={tag}\n"
    ENV_FILE.write_text(text, encoding="utf-8")
    print(f"[OK] AMAZON_TAG mis a jour dans .env : {tag}")
    return True


def add_or_edit_link() -> bool:
    data = load_aff()
    cats = list(data.get("categories", {}).keys())
    print("\nChoisissez la categorie du produit :")
    for idx, k in enumerate(cats, 1):
        title = data["categories"][k].get("title", k)
        print(f"  {idx}. {k} ({title})")

    choice = input("Numero de la categorie : ").strip()
    if not choice.isdigit() or not (1 <= int(choice) <= len(cats)):
        print("Choix invalide.")
        return False

    cat_key = cats[int(choice) - 1]
    items = data["categories"][cat_key].setdefault("items", [])

    print(f"\nProduits actuels dans '{cat_key}' :")
    for idx, it in enumerate(items, 1):
        statut = "LIEN ACTIF" if it.get("url") else "sans lien"
        print(f"  {idx}. {it.get('name')} [{statut}]")
    print(f"  {len(items) + 1}. Ajouter un NOUVEAU produit dans cette categorie")

    ichoice = input("Numero du produit a modifier (ou nouveau) : ").strip()
    if not ichoice.isdigit() or not (1 <= int(ichoice) <= len(items) + 1):
        print("Choix invalide.")
        return False

    idx_sel = int(ichoice) - 1
    if idx_sel < len(items):
        url = input("Collez l'URL affiliee complete (https://...) : ").strip()
        if not (url.startswith("http://") or url.startswith("https://")):
            print("URL invalide : elle doit commencer par https://")
            return False
        new_name = input(f"Nom du produit [Entree pour garder : {items[idx_sel]['name']}] : ").strip()
        if new_name:
            items[idx_sel]["name"] = new_name
        items[idx_sel]["url"] = url
    else:
        name = input("Nom court du produit : ").strip()
        note = input("Courte explication technique (1 phrase) : ").strip()
        url = input("Collez l'URL affiliee complete (https://...) : ").strip()
        if not name or not (url.startswith("http://") or url.startswith("https://")):
            print("Nom ou URL invalide.")
            return False
        items.append({"name": name, "note": note or "Selection sur criteres techniques.", "url": url})

    save_aff(data)
    print("[OK] Lien enregistre dans config/affiliates.json.")
    return True


def list_links() -> None:
    data = load_aff()
    print("\n--- LIENS AFFILIES ACTUELS ---")
    for k, v in data.get("categories", {}).items():
        print(f"\n[{k}] {v.get('title', '')}")
        for it in v.get("items", []):
            u = it.get("url") or "(aucun lien)"
            print(f"  - {it.get('name')} -> {u}")


def rebuild_and_publish() -> None:
    print("\nMise a jour du site et publication sur GitHub...")
    subprocess.run(
        [sys.executable, str(BASE_DIR / "scripts" / "run_pipeline.py"), "--mode", "build"],
        cwd=str(BASE_DIR),
        check=False,
    )


def main() -> None:
    while True:
        print("\n===========================================")
        print("  ASSISTANT AFFILIATION - CALMEAPPART")
        print("===========================================")
        print("  1. Ajouter / modifier un lien produit affilie")
        print("  2. Configurer mon Tag Partenaire Amazon")
        print("  3. Voir tous les liens actuels")
        print("  4. Quitter")
        c = input("\nVotre choix (1-4) : ").strip()

        if c == "1":
            if add_or_edit_link():
                rebuild_and_publish()
        elif c == "2":
            if update_amazon_tag():
                rebuild_and_publish()
        elif c == "3":
            list_links()
        elif c == "4":
            break
        else:
            print("Choix invalide.")


if __name__ == "__main__":
    main()