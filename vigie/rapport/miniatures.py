"""Miniatures du rapport : petites images JPEG générées à partir des captures et des photos locales."""
from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from PIL import Image

log = logging.getLogger("vigie.rapport")
LARGEUR = 240


def miniature(source: Path, dossier: Path, largeur: int = LARGEUR) -> str | None:
    """Crée (si besoin) la miniature de `source` dans `dossier` ; renvoie son nom de fichier, ou None."""
    if not source or not source.is_file():
        return None
    nom = hashlib.sha1(str(source.resolve()).encode()).hexdigest()[:16] + f"-{largeur}.jpg"
    cible = dossier / nom
    if cible.exists() and cible.stat().st_mtime >= source.stat().st_mtime:
        return nom
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        with Image.open(source) as img:
            img = img.convert("RGB")
            img.thumbnail((largeur, largeur * 4))
            img.save(cible, "JPEG", quality=80, optimize=True)
        return nom
    except OSError as e:
        log.warning("Miniature impossible pour %s : %s", source, e)
        return None
