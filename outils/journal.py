"""Assemble journal/*.md en un seul JOURNAL_DE_BORD.md, dans l'ordre chronologique.

    python outils/journal.py

Chaque membre écrit dans son fichier ; ce script ne fait que trier et réunir leurs lignes, sans les modifier.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
NOMS = {"nell": "Nell", "evra": "Evra", "sammy": "Sammy", "mylene": "Mylène"}
LIGNE = re.compile(r"^\|\s*(\d{1,2})/(\d{1,2})\s+(\d{1,2})[:hH](\d{2})\s*\|(.*)\|\s*$")


def lire(texte: str) -> tuple[list[tuple], list[str]]:
    """(entrées triables, lignes de tableau non reconnues)."""
    entrees, inconnues = [], []
    for ligne in texte.splitlines():
        m = LIGNE.match(ligne.strip())
        if m:
            jour, mois, heure, minute = (int(x) for x in m.groups()[:4])
            cellules = [c.strip() for c in m.group(5).rsplit("|", 1)]
            entrees.append(((mois, jour, heure, minute), cellules[0], cellules[1] if len(cellules) > 1 else ""))
        elif ligne.strip().startswith("|") and not re.match(r"^\|[\s:|-]+$|^\|\s*Date", ligne.strip()):
            inconnues.append(ligne.strip())
    return entrees, inconnues


def assembler(dossier: Path) -> tuple[str, dict[str, int], list[str]]:
    toutes, compte, inconnues = [], {}, []
    for cle, nom in NOMS.items():
        fichier = dossier / f"{cle}.md"
        entrees, rejetees = lire(fichier.read_text(encoding="utf-8")) if fichier.exists() else ([], [])
        compte[nom] = len(entrees)
        inconnues += [f"{fichier.name} : {x}" for x in rejetees]
        toutes += [(quand, nom, fait, pr) for quand, fait, pr in entrees]
    toutes.sort(key=lambda e: e[0])
    sortie = ["# Journal de bord du groupe G09", "",
              "Assemblé par `python outils/journal.py` à partir des fichiers `journal/<prenom>.md`, "
              "écrits et commités par chaque membre.", "",
              "Entrées : " + ", ".join(f"{nom} {n}" for nom, n in compte.items()) + ".", "",
              "| Date et heure | Membre | Ce qui a été fait | PR |", "|---|---|---|---|"]
    for (mois, jour, heure, minute), nom, fait, pr in toutes:
        sortie.append(f"| {jour:02}/{mois:02} {heure:02}:{minute:02} | {nom} | {fait} | {pr} |")
    return "\n".join(sortie) + "\n", compte, inconnues


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    texte, compte, inconnues = assembler(RACINE / "journal")
    (RACINE / "JOURNAL_DE_BORD.md").write_text(texte, encoding="utf-8", newline="\n")
    print("JOURNAL_DE_BORD.md :", compte)
    for x in inconnues:
        print("ligne non reconnue :", x[:150])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
