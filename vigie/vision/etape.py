"""Étape « vision » (optionnelle) : chaque capture lue par un modèle local, réponse validée par Pydantic.

Cette étape n'écrit que dans vision, rejets et un fichier de mesures : jamais dans verifications.
Le modèle ne peut donc pas changer le statut d'une annonce (voir aussi decision.py).

Réglage VISION_ANNONCES (.env) : « toutes » (défaut) ou « reference » (annonces de reference.csv seulement).
VISION_LIMITE=3 n'analyse que 3 captures (démonstration). Compter environ 40 s par capture sans carte graphique. Une annonce déjà analysée aujourd'hui est passée.
"""
from __future__ import annotations

import json
import logging
import os
import platform

import requests
from pydantic import ValidationError

from vigie.base.db import maintenant
from vigie.config import RACINE
from vigie.vision import client
from vigie.vision.evaluation import lire_reference
from vigie.vision.modele import ReponseVision

log = logging.getLogger("vigie.vision")
ECHECS_MAX = 3            # échecs de connexion d'affilée : Ollama est arrêté, inutile d'insister


def a_analyser(ctx) -> list[dict]:
    """Captures du jour pas encore analysées, celles de l'échantillon de référence d'abord."""
    fichier = RACINE / "donnees" / "reference.csv"
    reference = set(lire_reference(fichier)) if fichier.exists() else set()
    faites = {r["annonce"] for r in ctx.base.lire(
        "SELECT annonce FROM vision WHERE jour = ? AND modele = ? AND valide = 1", (ctx.jour, ctx.config.ollama_modele))}
    captures = [dict(r) for r in ctx.base.lire("SELECT annonce, chemin, url FROM captures WHERE jour = ?", (ctx.jour,))]
    if os.environ.get("VISION_ANNONCES", "toutes").strip() == "reference":
        captures = [c for c in captures if c["annonce"] in reference]
    captures = sorted((c for c in captures if c["annonce"] not in faites),
                      key=lambda c: (c["annonce"] not in reference, c["annonce"]))
    limite = int(os.environ.get("VISION_LIMITE", "").strip() or 0)
    return captures[:limite] if limite else captures


def analyser(ctx, capture: dict) -> bool:
    """Analyse une capture et enregistre le résultat ; renvoie True si la réponse est valide."""
    ligne = {"annonce": capture["annonce"], "modele": ctx.config.ollama_modele, "jour": ctx.jour}
    brut, duree = client.interroger(ctx.config, ctx.dossier / capture["chemin"])
    try:
        r = ReponseVision.model_validate_json(brut)
    except ValidationError as e:
        raison = "; ".join(f"{'.'.join(map(str, x['loc']))} : {x['msg']}" for x in e.errors())[:300]
        log.warning("%s : réponse invalide (%s)", capture["annonce"], raison)
        ctx.base.enregistrer("vision", {**ligne, "titre_lu": None, "prix_lu": None, "bandeau": None, "personne": None,
                                        "valide": 0, "erreur": raison, "duree_ms": duree})
        ctx.base.enregistrer("rejets", {"source": "vision", "url": capture["url"], "raison": raison,
                                        "donnees": json.dumps(brut, ensure_ascii=False), "jour": ctx.jour,
                                        "date": maintenant()})
        return False
    ctx.base.enregistrer("vision", {**ligne, "titre_lu": r.titre_lu, "prix_lu": r.prix_affiche,
                                    "bandeau": int(r.bandeau_promo), "personne": int(r.personne), "valide": 1,
                                    "erreur": None, "duree_ms": duree})
    return True


def executer(ctx) -> dict:
    fiche = client.verifier(ctx.config)
    fiche["machine"] = f"{platform.processor()}, {os.cpu_count()} processeurs logiques, {platform.system()}"
    ctx.chemin("mesures", "vision_modele.json").write_text(json.dumps(fiche, ensure_ascii=False, indent=2),
                                                           encoding="utf-8")
    captures = a_analyser(ctx)
    bilan = {"captures": len(captures), "valides": 0, "invalides": 0, "echecs": 0}
    de_suite = 0
    for n, capture in enumerate(captures, 1):
        try:
            bilan["valides" if analyser(ctx, capture) else "invalides"] += 1
            de_suite = 0
        except (requests.RequestException, OSError) as e:
            bilan["echecs"] += 1
            de_suite += 1
            log.error("%s : modèle sans réponse (%s)", capture["annonce"], type(e).__name__)
            ctx.base.enregistrer("vision", {"annonce": capture["annonce"], "modele": ctx.config.ollama_modele,
                                            "jour": ctx.jour, "valide": 0, "erreur": type(e).__name__})
            if de_suite >= ECHECS_MAX:
                raise RuntimeError(f"{ECHECS_MAX} échecs d'affilée, étape arrêtée : {bilan}") from e
        log.info("vision %d/%d : %s", n, len(captures), capture["annonce"])
    return bilan
