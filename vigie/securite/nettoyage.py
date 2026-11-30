"""Volet cyber : retire toutes les métadonnées d'une image avant republication.

    python -m vigie.securite.nettoyage photo.jpg photo_propre.jpg
    python -m vigie.securite.nettoyage dossier/ dossier_propre/

Méthode : on recopie uniquement les pixels dans une image neuve. EXIF (dont le GPS), XMP, IPTC,
commentaires, profils et miniatures intégrées ne sont donc pas repris. L'orientation EXIF est
appliquée aux pixels avant d'être perdue, sinon la photo s'afficherait tournée.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageOps

EXTENSIONS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
# Informations techniques de format, qui ne disent rien de la personne ni du lieu.
TECHNIQUES = {"jfif", "jfif_version", "jfif_unit", "jfif_density", "dpi", "progressive", "progression",
              "adobe", "adobe_transform", "gamma", "lossless", "background", "loop", "duration", "timestamp"}


def nettoyer(source: Path, destination: Path, qualite: int = 95) -> None:
    format_ = EXTENSIONS[source.suffix.lower()]
    with Image.open(source) as img:
        img = ImageOps.exif_transpose(img)
        if format_ == "JPEG" and img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        elif img.mode == "P":
            img = img.convert("RGBA")
        propre = Image.new(img.mode, img.size)
        propre.paste(img)
    destination.parent.mkdir(parents=True, exist_ok=True)
    propre.save(destination, format_, **({} if format_ == "PNG" else {"quality": qualite}))


def metadonnees_restantes(chemin: Path) -> list[str]:
    """Liste des métadonnées encore présentes (vide = image propre)."""
    with Image.open(chemin) as img:
        restes = [f"EXIF {cle}" for cle in img.getexif()]
        restes += [cle for cle in img.info if cle not in TECHNIQUES]
        if getattr(img, "app", None):
            restes += [cle for cle in img.app if cle not in ("APP0", "APP14")]
    return restes


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m vigie.securite.nettoyage", description="Retire les métadonnées")
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path)
    args = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    paires = ([(args.source, args.destination)] if args.source.is_file() else
              [(f, args.destination / f.relative_to(args.source)) for f in sorted(args.source.rglob("*"))
               if f.suffix.lower() in EXTENSIONS])
    sales = 0
    for source, destination in paires:
        nettoyer(source, destination)
        restes = metadonnees_restantes(destination)
        sales += bool(restes)
        print(f"{source.name} → {destination} : {'propre' if not restes else 'RESTE ' + str(restes)}")
    print(f"{len(paires)} image(s) traitée(s), {sales} avec des métadonnées restantes")
    return 1 if sales else 0


if __name__ == "__main__":
    raise SystemExit(main())
