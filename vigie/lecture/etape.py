"""Étape « lecture » (mission 5) : OCR des captures, vérification des prix, photos en double, jetons visuels.

Pour chaque capture du jour : le prix affiché (celui du bandeau s'il y en a un) est lu par Tesseract et comparé
au prix saisi collecté en mission 2. Statuts de la table verifications :
- conforme  : prix lu = prix saisi, et aucune photo réutilisée ailleurs ;
- suspecte  : prix lu différent du prix saisi, ou photo presque identique à celle d'une autre annonce ;
- illisible : aucun prix lu et aucune photo réutilisée (une annonce illisible n'est jamais déclarée conforme).
"""
from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image

from vigie.base.db import maintenant
from vigie.lecture import doublons, jeton_visuel, ocr
from vigie.lecture.pretraitements import MEILLEUR, PRETRAITEMENTS
from vigie.lecture.prix import lire_prix

log = logging.getLogger("vigie.lecture")
FILS = 4                       # captures lues en parallèle
PRETRAITEMENT = MEILLEUR       # volet IA : le meilleur des prétraitements comparés


def preparer(image: Image.Image) -> Image.Image:
    """Prétraitement appliqué à la capture avant l'OCR du prix."""
    return PRETRAITEMENTS[PRETRAITEMENT](image)


def lire_capture(chemin: Path) -> dict:
    """Tout ce qui se lit sur une capture. Une capture illisible renvoie une erreur, jamais une exception."""
    try:
        with Image.open(chemin) as img:
            image = img.convert("RGB")
        debut = time.perf_counter()
        prix = lire_prix(ocr.texte(preparer(image)))
        duree = time.perf_counter() - debut
        return {**prix, "duree": duree, "brut": jeton_visuel.lecture_brute(image),
                "cases": jeton_visuel.decouper(image), "erreur": None}
    except Exception as e:                             # capture absente ou abîmée, Tesseract en erreur
        return {"bandeau": None, "affiche": None, "lu": None, "duree": None, "brut": None, "cases": None,
                "erreur": f"{type(e).__name__} : {e}"[:300]}


def statut(prix_saisi: int | None, prix_lu: int | None, photo_reutilisee: bool) -> str:
    if photo_reutilisee or (None not in (prix_saisi, prix_lu) and prix_saisi != prix_lu):
        return "suspecte"
    return "illisible" if prix_lu is None or prix_saisi is None else "conforme"


def chercher_doublons(ctx) -> list[dict]:
    """Recalcule la table doublons (entièrement déduite de la table images)."""
    images = [dict(r) for r in ctx.base.lire(
        "SELECT annonce, url, phash FROM images WHERE origine = 'wouri' AND annonce IS NOT NULL AND phash IS NOT NULL")]
    trouvees = doublons.paires(images)
    ctx.base.executer("DELETE FROM doublons")
    ctx.base.enregistrer_plusieurs("doublons", [{**p, "jour": ctx.jour} for p in trouvees])
    return trouvees


def executer(ctx) -> dict:
    version = ocr.configurer(ctx.config)
    captures = [dict(r) for r in ctx.base.lire(
        "SELECT c.annonce, c.chemin, c.url, a.prix FROM captures c LEFT JOIN annonces a ON a.id = c.annonce "
        "WHERE c.jour = ? ORDER BY c.annonce", (ctx.jour,))]
    with ThreadPoolExecutor(FILS) as fils:
        lectures = dict(zip([c["annonce"] for c in captures],
                            fils.map(lambda c: lire_capture(ctx.dossier / c["chemin"]), captures)))
    paires = chercher_doublons(ctx)
    reutilisees = {p[k] for p in paires for k in ("annonce_a", "annonce_b")}
    jetons = jeton_visuel.relire_tous({a: x["brut"] for a, x in lectures.items()},
                                      {a: x["cases"] for a, x in lectures.items()})

    bilan = {"captures": len(captures), "conformes": 0, "suspectes": 0, "illisibles": 0, "erreurs": 0}
    for c in captures:
        x = lectures[c["annonce"]]
        if x["erreur"]:
            bilan["erreurs"] += 1
            log.error("%s : capture non lue (%s)", c["annonce"], x["erreur"])
            ctx.base.enregistrer("rejets", {"source": "lecture", "url": c["url"], "raison": x["erreur"],
                                            "donnees": c["chemin"], "jour": ctx.jour, "date": maintenant()})
        s = statut(c["prix"], x["lu"], c["annonce"] in reutilisees)
        bilan[s + "s"] += 1
        ctx.base.enregistrer("verifications", {
            "annonce": c["annonce"], "prix_saisi": c["prix"], "prix_lu": x["lu"], "statut": s,
            "ecart": x["lu"] - c["prix"] if None not in (x["lu"], c["prix"]) else None,
            "pretraitement": PRETRAITEMENT, "jour": ctx.jour})
        if jetons.get(c["annonce"]):
            ctx.base.enregistrer_jeton(urlsplit(c["url"]).path, jetons[c["annonce"]], "visuel", ctx.jour)

    durees = [x["duree"] for x in lectures.values() if x["duree"]]
    bilan.update(paires_de_photos=len(paires), jetons_visuels=sum(j is not None for j in jetons.values()))
    mesures = {"tesseract": version, "pretraitement": PRETRAITEMENT, **bilan,
               "temps_moyen_s": sum(durees) / len(durees) if durees else None}
    ctx.chemin("mesures", "lecture.json").write_text(json.dumps(mesures, ensure_ascii=False, indent=2),
                                                     encoding="utf-8")
    return bilan
