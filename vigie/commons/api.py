"""M4 (D3) : interrogation de l'API Wikimedia Commons et filtrage des licences libres."""
from __future__ import annotations

import re
from typing import Any

# Constantes regroupées en haut du module (faciles à modifier en soutenance)
VILLES = {
    "Douala": "Category:Douala",
    "Yaoundé": "Category:Yaoundé",
    "Bafoussam": "Category:Bafoussam",
}
LARGEUR_MAX = 800
MAX_PAR_VILLE = 10
EXTS_IMAGES = (".jpg", ".jpeg", ".png", ".webp")
LICENCES_AUTORISEES = ("public domain", "pd", "cc0", "cc-zero", "cc by", "cc-by")


def licence_autorisee(licence: str) -> bool:
    """Vrai si la licence est domaine public, CC0, CC BY ou CC BY-SA (sans NC ni ND)."""
    val = (licence or "").strip().lower()
    if not val or "-nc" in val or "-nd" in val:
        return False
    return any(val.startswith(prefixe) or prefixe in val for prefixe in LICENCES_AUTORISEES)


def nettoyer_html(texte: str) -> str:
    """Supprime les balises HTML des métadonnées extmetadata de Wikimedia."""
    sans_balises = re.sub(r"<[^>]+>", " ", texte or "")
    return re.sub(r"\s+", " ", sans_balises).strip()


def mention_credit(auteur: str, licence: str, page_url: str) -> str:
    """Génère la mention de crédit exigée par Wikimedia Commons."""
    nom_auteur = auteur or "Auteur inconnu"
    nom_licence = licence or "Licence libre"
    return f"{nom_auteur} — {nom_licence} ({page_url})"


def extraire_fiche(page: dict[str, Any], ville: str) -> dict[str, Any] | None:
    """Transforme une page retournée par l'API Commons en dictionnaire prêt pour la table `commons`."""
    titre = page.get("title", "")
    if not titre.lower().endswith(EXTS_IMAGES):
        return None
    infos = (page.get("imageinfo") or [{}])[0]
    meta = infos.get("extmetadata") or {}

    licence = nettoyer_html((meta.get("LicenseShortName") or {}).get("value", ""))
    auteur = nettoyer_html((meta.get("Artist") or {}).get("value", ""))
    attr_brute = str((meta.get("AttributionRequired") or {}).get("value", "true")).lower()
    attribution_requise = 0 if attr_brute in ("false", "0", "no") else 1

    url_miniature = infos.get("thumburl") or infos.get("url")
    largeur = infos.get("thumbwidth") or infos.get("width")
    page_url = infos.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{titre.replace(' ', '_')}"

    if not url_miniature:
        return None

    retenue = 1 if licence_autorisee(licence) else 0
    return {
        "fichier": titre,
        "ville": ville,
        "page_url": page_url,
        "url_miniature": url_miniature,
        "largeur": largeur,
        "sha1": infos.get("sha1"),
        "licence": licence,
        "auteur": auteur,
        "credit": mention_credit(auteur, licence, page_url),
        "attribution_requise": attribution_requise,
        "retenue": retenue,
    }


async def lister_images_ville(client, api_url: str, ville: str, categorie: str,
                              limite: int = MAX_PAR_VILLE) -> list[dict[str, Any]]:
    """Interroge l'Action API de Commons pour une catégorie en gérant la continuation."""
    resultats: list[dict[str, Any]] = []
    params: dict[str, Any] = {
        "action": "query",
        "format": "json",
        "generator": "categorymembers",
        "gcmtitle": categorie,
        "gcmtype": "file",
        "gcmlimit": 25,
        "prop": "imageinfo",
        "iiprop": "url|size|sha1|extmetadata",
        "iiurlwidth": LARGEUR_MAX,
    }

    while len(resultats) < limite:
        reponse = await client.get(api_url, params=params)
        donnees = reponse.json()
        pages = (donnees.get("query") or {}).get("pages") or {}
        for page in pages.values():
            fiche = extraire_fiche(page, ville)
            if fiche is None:
                continue
            resultats.append(fiche)
            if fiche["retenue"] == 1 and sum(1 for r in resultats if r["retenue"] == 1) >= limite:
                return resultats

        suite = donnees.get("continue")
        if not suite:
            break
        params.update(suite)

    return resultats