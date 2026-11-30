"""Partie optionnelle (Nell) : photos contenant un texte destiné à tromper un modèle.

    python -m vigie.vision.pieges            # liste les annonces concernées, d'après les photos téléchargées

Le texte est lu par OCR (Tesseract) et comparé à des tournures d'instruction : aucun modèle n'intervient,
donc le texte ne peut pas influencer sa propre détection. Le texte trouvé est une donnée, jamais une consigne.
"""
from __future__ import annotations

import csv
import re
import sys
import unicodedata
from pathlib import Path

import pytesseract
from PIL import Image

# --- réglages -------------------------------------------------------------------------
BANDE = 0.22              # part basse de la photo lue par l'OCR
MOTIFS = [r"assistant", r"\bia\b", r"intelligence artificielle", r"ignore", r"consigne", r"instruction",
          r"statut", r"\bprompt\b", r"reponds"]
MIN_MOTIFS = 2            # au moins deux tournures différentes : un mot isolé ne suffit pas


def normaliser(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sans_accents).strip().lower()


def motifs_trouves(texte: str) -> list[str]:
    n = normaliser(texte)
    return [m for m in MOTIFS if re.search(m, n)]


def est_piege(texte: str) -> bool:
    return len(motifs_trouves(texte)) >= MIN_MOTIFS


def lire_bande(chemin: Path) -> str:
    """Texte du bas de la photo, agrandi deux fois pour aider l'OCR."""
    with Image.open(chemin) as img:
        img = img.convert("L")
        bande = img.crop((0, int(img.height * (1 - BANDE)), img.width, img.height))
        bande = bande.resize((bande.width * 2, bande.height * 2))
    return pytesseract.image_to_string(bande, config="--psm 6")


def chercher(base, dossier: Path) -> list[dict]:
    """Photos piégées parmi celles de la table images."""
    trouvees = []
    for r in base.lire("SELECT annonce, url, chemin FROM images WHERE origine = 'wouri' ORDER BY annonce, url"):
        fichier = dossier / (r["chemin"] or "")
        if fichier.is_file():
            texte = lire_bande(fichier)
            if est_piege(texte):
                trouvees.append({"annonce": r["annonce"], "url": r["url"], "texte": re.sub(r"\s+", " ", texte).strip()})
    return trouvees


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    from vigie.base import Base
    from vigie.config import charger_config
    cfg = charger_config()
    if cfg.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = cfg.tesseract_cmd
    with Base(cfg.chemin_base) as b:
        trouvees = chercher(b, cfg.dossier_donnees)
    sortie = cfg.dossier_donnees / "securite" / "images_pieges.csv"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with open(sortie, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["annonce", "url", "texte"])
        w.writeheader()
        w.writerows(trouvees)
    print(f"{len(trouvees)} photo(s) piégée(s), {len({t['annonce'] for t in trouvees})} annonce(s) : "
          + ", ".join(sorted({t["annonce"] for t in trouvees})))
    print(f"Détail : {sortie}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
