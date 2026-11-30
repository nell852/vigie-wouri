"""Partie optionnelle (Nell) : comparaison du modèle de vision et de l'OCR sur l'échantillon de référence.

    python -m vigie.vision.evaluation

Lit donnees/reference.csv (prix relevés à la main), la table vision (modèle) et la table verifications (OCR).
Une annonce sans réponse valide compte comme une erreur : le taux n'est pas calculé sur les seules réussites.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path


def lire_reference(chemin: Path) -> dict[str, int]:
    with open(chemin, encoding="utf-8", newline="") as f:
        return {r["annonce"]: int(r["prix_affiche"]) for r in csv.DictReader(f) if r["prix_affiche"].strip()}


def evaluer(reference: dict[str, int], lus: dict[str, int | None]) -> dict:
    """Taux de prix correctement lus. `lus` : {annonce: prix lu, ou None si illisible}."""
    justes = sum(lus.get(a) == prix for a, prix in reference.items())
    return {"echantillon": len(reference), "traitees": sum(a in lus for a in reference), "justes": justes,
            "taux": justes / len(reference) if reference else 0.0}


def comparer(base, reference: dict[str, int], temps_ocr: float | None = None) -> list[dict]:
    jour = base.lire("SELECT MAX(jour) j FROM captures")[0]["j"]
    lignes = []
    for r in base.lire("SELECT DISTINCT modele FROM vision WHERE jour = ? ORDER BY modele", (jour,)):
        reponses = base.lire("SELECT annonce, prix_lu, valide, duree_ms FROM vision WHERE jour = ? AND modele = ?",
                             (jour, r["modele"]))
        lus = {x["annonce"]: x["prix_lu"] if x["valide"] else None for x in reponses}
        durees = [x["duree_ms"] for x in reponses if x["annonce"] in reference and x["duree_ms"]]
        lignes.append({"methode": r["modele"], **evaluer(reference, lus),
                       "temps_moyen_s": sum(durees) / len(durees) / 1000 if durees else None})
    ocr = base.lire("SELECT annonce, prix_lu FROM verifications WHERE jour = ?", (jour,))
    if ocr:
        lignes.append({"methode": "OCR Tesseract", **evaluer(reference, {x["annonce"]: x["prix_lu"] for x in ocr}),
                       "temps_moyen_s": temps_ocr})
    return lignes


def en_markdown(lignes: list[dict]) -> str:
    if not lignes:
        return "Aucun résultat : lancer d'abord les étapes lecture et vision."
    sortie = ["| Méthode | Annonces traitées | Prix justes | Taux | Temps moyen par capture |", "|---|---:|---:|---:|---:|"]
    for x in lignes:
        temps = f"{x['temps_moyen_s']:.1f} s" if x["temps_moyen_s"] is not None else "—"
        sortie.append(f"| {x['methode']} | {x['traitees']}/{x['echantillon']} | {x['justes']} | "
                      f"{100 * x['taux']:.1f} % | {temps} |")
    return "\n".join(sortie)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from vigie.base import Base
    from vigie.config import RACINE, charger_config
    config = charger_config()
    mesures = config.dossier_donnees / "mesures" / "lecture.json"       # écrit par l'étape lecture
    temps_ocr = json.loads(mesures.read_text(encoding="utf-8"))["temps_moyen_s"] if mesures.exists() else None
    with Base(config.chemin_base) as b:
        print(en_markdown(comparer(b, lire_reference(RACINE / "donnees" / "reference.csv"), temps_ocr)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
