from __future__ import annotations

import copy
import time
import requests

MARKER = "[EXIGENCE EDITORIALE APPROFONDIE]"

QUALITY_INSTRUCTIONS = f"""

{MARKER}
Tu dois rediger un guide nettement plus pousse, technique et directement actionnable qu'un article standard :
1. Profondeur et longueur : vise 1 400 a 1 900 mots en francais naturel et soigne (tous les accents francais obligatoires, zero remplissage ni phrases creuses).
2. Rigueur acoustique : distingue clairement isolation phonique (bloquer un bruit : masse, etancheite a l'air, desolidarisation) et absorption acoustique (reduire l'echo interne). Donne des ordres de grandeur realistes en dB et precise les frequences concernees (graves, mediums, aigus) sans jamais inventer de fausses etudes ni promettre le silence absolu.
3. Diagnostic express avant achat : commence par une methode concrete en 2 minutes pour verifier l'origine exacte du bruit (ex. test de la feuille de papier, reperage des fuites d'air ou ponts phoniques) avant de depenser un euro.
4. Tableau comparatif Markdown obligatoire : compare 4 a 5 solutions concretes avec les colonnes exactes : | Solution | Budget estime | Gain realiste | Compatible locataire | Limite principale |.
5. Plans d'action par budget : inclus une section dediee avec 3 paliers concrets (Petit budget < 50 EUR, Budget maitrise 50 a 150 EUR, Budget confort > 150 EUR) detaillant exactement quoi acheter et ou le placer.
6. Protocole pas a pas : donne des etapes numerotees precises (preparation, mesures, pose, verification du resultat).
7. Erreurs couteuses a eviter : dedie une section aux fausses bonnes idees qui font perdre de l'argent (mousse fine inefficace contre les voisins, peinture anti-bruit, obstruction d'entree d'air ou VMC interdite pour la securite).
8. FAQ riche : redige 5 questions frequentes tres concretes avec des reponses detaillees de 3 a 5 phrases chacune, et indique un reading_minutes coherent (entre 7 et 10).
Respecte STRICTEMENT le format JSON et les noms de cles demandes plus haut, sans ajouter ni renommer aucune cle JSON.
"""

_orig_request = requests.Session.request


def _patched_request(self, method, url, *args, **kwargs):
    is_gemini = isinstance(url, str) and "generativelanguage.googleapis.com" in url and str(method).upper() == "POST"
    if not is_gemini:
        return _orig_request(self, method, url, *args, **kwargs)

    payload = kwargs.get("json")
    if isinstance(payload, dict) and isinstance(payload.get("contents"), list) and payload["contents"]:
        new_payload = copy.deepcopy(payload)
        injected = False
        for content in reversed(new_payload["contents"]):
            parts = content.get("parts") if isinstance(content, dict) else None
            if isinstance(parts, list):
                for part in reversed(parts):
                    if isinstance(part, dict) and isinstance(part.get("text"), str):
                        if MARKER not in part["text"]:
                            part["text"] = part["text"] + QUALITY_INSTRUCTIONS
                        injected = True
                        break
            if injected:
                break

        gen_cfg = new_payload.setdefault("generationConfig", {})
        if isinstance(gen_cfg, dict):
            cur_max = gen_cfg.get("maxOutputTokens")
            try:
                cur_max_int = int(cur_max) if cur_max is not None else 0
            except Exception:
                cur_max_int = 0
            if cur_max_int < 8192:
                gen_cfg["maxOutputTokens"] = 8192

        kwargs["json"] = new_payload

    t = kwargs.get("timeout")
    if t is None:
        kwargs["timeout"] = 120
    elif isinstance(t, (int, float)) and t < 120:
        kwargs["timeout"] = 120
    elif isinstance(t, tuple) and len(t) == 2:
        kwargs["timeout"] = (max(t[0], 20), max(t[1], 120))

    waits = (12, 24, 40)
    last_resp = None
    for attempt in range(len(waits) + 1):
        try:
            resp = _orig_request(self, method, url, *args, **kwargs)
            last_resp = resp
            if resp.status_code not in (429, 500, 502, 503, 504):
                return resp
            if attempt < len(waits):
                delay = waits[attempt]
                print(f"  [GEMINI] HTTP {resp.status_code} temporaire, nouvelle tentative dans {delay}s...", flush=True)
                time.sleep(delay)
        except requests.exceptions.RequestException as exc:
            if attempt >= len(waits):
                raise
            delay = waits[attempt]
            print(f"  [GEMINI] Erreur reseau ({exc}), nouvelle tentative dans {delay}s...", flush=True)
            time.sleep(delay)
    return last_resp


requests.Session.request = _patched_request