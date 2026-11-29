"""Repérage des jetons de contrôle dans les réponses du site (HTML et JSON).

Les jetons des images (EXIF, Mylène) et du rendu visuel (OCR, Sammy) sont enregistrés par leurs
modules avec db.enregistrer_jeton(chemin, jeton, source="exif" | "visuel").
"""
from __future__ import annotations

import json
import re
from typing import Any

# <meta name="wouri-controle" content="d4250e9822c74e9d" ...> (ordre des attributs indifférent)
_META = re.compile(r"<meta\b[^>]*\bname=[\"']wouri-controle[\"'][^>]*>", re.I)
_CONTENU = re.compile(r"\bcontent=[\"']([^\"']+)[\"']", re.I)
CLES_JSON = ("controle", "jeton_controle")


def jeton_html(texte: str) -> str | None:
    m = _META.search(texte)
    if m:
        c = _CONTENU.search(m.group(0))
        if c:
            return c.group(1).strip()
    return None


def jeton_json(donnees: Any) -> str | None:
    """Clé « controle » au premier niveau d'un objet JSON (ou d'un objet imbriqué)."""
    if isinstance(donnees, dict):
        for cle in CLES_JSON:
            if isinstance(donnees.get(cle), str):
                return donnees[cle]
        for valeur in donnees.values():
            if isinstance(valeur, dict):
                trouve = jeton_json(valeur)
                if trouve:
                    return trouve
    return None


def jeton_reponse(type_contenu: str, corps: bytes) -> tuple[str, str] | None:
    """(jeton, source) trouvé dans le corps d'une réponse, ou None."""
    type_contenu = (type_contenu or "").lower()
    try:
        if "html" in type_contenu:
            j = jeton_html(corps.decode("utf-8", errors="replace"))
            return (j, "html") if j else None
        if "json" in type_contenu:
            j = jeton_json(json.loads(corps.decode("utf-8", errors="replace")))
            return (j, "json") if j else None
    except ValueError:
        return None
    return None
