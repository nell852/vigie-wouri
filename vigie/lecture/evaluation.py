"""Évaluation de la détection des annonces suspectes (C5)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path


def lire_reference(chemin: Path) -> dict[str, str]:
    """Lit les étiquettes manuelles du fichier de référence."""
    reference = {}

    with open(chemin, encoding="utf-8-sig", newline="") as f:
        for ligne in csv.DictReader(f):
            annonce = ligne["annonce"].strip()
            etiquette = ligne["suspecte"].strip().lower()

            if etiquette not in {"oui", "non"}:
                raise ValueError(
                    f"Etiquette de reference invalide pour {annonce}: {etiquette!r}"
                )
            if annonce in reference:
                raise ValueError(f"Référence en double : {annonce}")

            reference[annonce] = etiquette

    return reference


def evaluer(
    reference: dict[str, str],
    predictions: dict[str, str | None],
) -> dict:
    """Calcule la matrice de confusion et les indicateurs.

    Classe positive : suspecte.
    Référence : oui/non.
    Prédiction : suspecte/conforme/illisible/None.
    """
    vp = fp = vn = fn = 0
    illisibles = absentes = 0

    for annonce, etiquette in reference.items():
        if etiquette not in {"oui", "non"}:
            raise ValueError(
                f"Étiquette de référence invalide pour {annonce}: {etiquette!r}"
            )

        if annonce not in predictions:
            absentes += 1
            continue

        statut = predictions[annonce]

        if statut is None or statut == "illisible":
            illisibles += 1
            continue

        if statut not in {"suspecte", "conforme"}:
            raise ValueError(
                f"Statut de prédiction invalide pour {annonce}: {statut!r}"
            )

        reelle = etiquette == "oui"
        predite = statut == "suspecte"

        if reelle and predite:
            vp += 1
        elif reelle and not predite:
            fn += 1
        elif not reelle and predite:
            fp += 1
        else:
            vn += 1

    evaluees = vp + fp + vn + fn
    total = len(reference)

    return {
        "echantillon": total,
        "evaluees": evaluees,
        "illisibles": illisibles,
        "absentes": absentes,
        "vp": vp,
        "fp": fp,
        "vn": vn,
        "fn": fn,
        "precision": vp / (vp + fp) if vp + fp else None,
        "rappel": vp / (vp + fn) if vp + fn else None,
        "couverture": evaluees / total if total else 0.0,
    }


def comparer(base, reference: dict[str, str]) -> dict:
    """Compare les références aux vérifications du dernier jour disponible."""
    ligne = base.lire("SELECT MAX(jour) AS jour FROM verifications")[0]
    jour = ligne["jour"]

    if jour is None:
        predictions = {}
    else:
        lignes = base.lire(
            "SELECT annonce, statut FROM verifications WHERE jour = ?",
            (jour,),
        )
        predictions = {r["annonce"]: r["statut"] for r in lignes}

    return {"jour": jour, **evaluer(reference, predictions)}


def en_markdown(resultat: dict) -> str:
    """Présente la matrice de confusion et les indicateurs."""
    pourcentage = lambda x: "Non calculable" if x is None else f"{100 * x:.1f} %"

    lignes = [
        f"### Évaluation C5 — {resultat['jour'] or 'aucune vérification'}",
        "",
        "| Réalité / Prédiction | Suspecte | Conforme |",
        "|---|---:|---:|",
        f"| Suspecte | {resultat['vp']} (VP) | {resultat['fn']} (FN) |",
        f"| Conforme | {resultat['fp']} (FP) | {resultat['vn']} (VN) |",
        "",
        "| Indicateur | Résultat |",
        "|---|---:|",
        f"| Précision | {pourcentage(resultat['precision'])} |",
        f"| Rappel | {pourcentage(resultat['rappel'])} |",
        f"| Couverture | {pourcentage(resultat['couverture'])} |",
        f"| Annonces évaluées | {resultat['evaluees']}/{resultat['echantillon']} |",
        f"| Illisibles | {resultat['illisibles']} |",
        f"| Sans prédiction | {resultat['absentes']} |",
    ]
    return "\n".join(lignes)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    from vigie.base import Base
    from vigie.config import RACINE, charger_config

    reference = lire_reference(RACINE / "donnees" / "reference.csv")

    with Base(charger_config().chemin_base) as base:
        print(en_markdown(comparer(base, reference)))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
