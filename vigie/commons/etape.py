"""Étape « commons » (M4, reprise par Nell) : images libres de Wikimedia Commons pour les trois villes.

- API Action (generator=categorymembers), toutes les pages de résultats grâce à « continue » ;
- licences autorisées seulement : domaine public, CC0, CC BY, CC BY-SA (ni NC, ni ND) ;
- miniatures d'au plus LARGEUR px, téléchargées par le téléchargeur de M4 ;
- mention de crédit générée : auteur, licence, lien vers la page de description.
User-Agent, 3 requêtes simultanées au plus et Retry-After sont appliqués par ClientAsync (M1).
"""
from __future__ import annotations

import asyncio
import html
import json
import logging
import re
from pathlib import PurePosixPath

from vigie.base.db import maintenant
from vigie.collecte import ClientAsync
from vigie.images.metadonnees import empreinte_perceptuelle, lire_exif
from vigie.images.telechargeur import ImageRefusee, telecharger

log = logging.getLogger("vigie.commons")

# --- réglages -------------------------------------------------------------------------
CATEGORIES = {"Douala": "Category:Douala", "Yaoundé": "Category:Yaoundé", "Bafoussam": "Category:Bafoussam"}
LARGEUR = 800             # largeur maximale des miniatures (énoncé)
MAX_PAR_VILLE = 12        # images retenues par ville (assez pour illustrer les pages partenaires)
TYPES = {"image/jpeg", "image/png"}
LICENCE_AUTORISEE = re.compile(
    r"^(cc0([ -]1\.0)?|cc[ -]zero|pd|pd[ -].*|public domain|cc[ -]by(-sa)?[ -]\d(\.\d)?([ -](igo|[a-z]{2}))?)$", re.I)


def texte(valeur: str | None) -> str:
    """Texte lisible à partir du HTML des métadonnées de Commons."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", valeur or ""))).strip()


def licence_autorisee(licence: str) -> bool:
    return bool(LICENCE_AUTORISEE.match(licence.strip()))


def lire_fichier(page: dict, ville: str) -> dict | None:
    """Ligne de la table commons à partir d'un fichier renvoyé par l'API (None si inexploitable)."""
    if not page.get("imageinfo"):
        return None
    info = page["imageinfo"][0]
    meta = {cle: v.get("value") for cle, v in info.get("extmetadata", {}).items()}
    licence = texte(meta.get("LicenseShortName") or meta.get("License"))
    auteur = texte(meta.get("Artist"))
    attribution = str(meta.get("AttributionRequired", "")).lower() == "true"
    return {"fichier": page["title"], "ville": ville, "page_url": info.get("descriptionurl"),
            "url_miniature": (info.get("thumburl") or "").split("?")[0] or None, "sha1": info.get("sha1"),
            "largeur": min(info.get("width") or LARGEUR, LARGEUR), "licence": licence, "auteur": auteur,
            "attribution_requise": int(attribution), "credit": credit(auteur, licence, info.get("descriptionurl")),
            "_type": info.get("mime"), "_autorisee": licence_autorisee(licence)
            and info.get("mime") in TYPES and bool(info.get("thumburl")) and bool(auteur or not attribution)}


def credit(auteur: str, licence: str, page_url: str | None) -> str:
    return f"{auteur or 'Auteur inconnu'}, {licence or 'licence inconnue'}, via Wikimedia Commons : {page_url}"


async def lister(client, api: str, categorie: str) -> list[dict]:
    """Tous les fichiers d'une catégorie, en suivant la continuation de l'API."""
    parametres = {"action": "query", "format": "json", "formatversion": "2", "generator": "categorymembers",
                  "gcmtitle": categorie, "gcmtype": "file", "gcmlimit": "50", "prop": "imageinfo",
                  "iiprop": "url|sha1|size|mime|extmetadata", "iiurlwidth": str(LARGEUR),
                  "iiextmetadatafilter": "License|LicenseShortName|Artist|AttributionRequired"}
    pages, suite = {}, {}
    while True:
        donnees = (await client.get(api, params={**parametres, **suite})).json()
        if "error" in donnees:
            raise RuntimeError(f"API Commons : {donnees['error'].get('info', donnees['error'])}")
        for page in donnees.get("query", {}).get("pages", []):
            # Une même page peut revenir en plusieurs morceaux : on garde celui qui a ses informations.
            if page["title"] not in pages or page.get("imageinfo"):
                pages[page["title"]] = page
        if "continue" not in donnees:
            return list(pages.values())
        suite = donnees["continue"]


async def _telecharger(ctx, client, f: dict, bilan: dict) -> bool:
    nom = re.sub(r"[^\w.-]", "_", PurePosixPath(f["fichier"].removeprefix("File:")).name)
    cible = ctx.chemin("commons", re.sub(r"\W", "_", f["ville"]), nom)
    connue = ctx.base.lire("SELECT etag, octets FROM images WHERE url = ?", (f["url_miniature"],))
    try:
        res = await telecharger(client, f["url_miniature"], cible,
                                connue[0]["etag"] if connue and cible.exists() else None)
    except ImageRefusee as e:
        bilan["refusees"] += 1
        ctx.base.enregistrer("rejets", {"source": "commons", "url": f["url_miniature"], "raison": str(e),
                                        "jour": ctx.jour, "date": maintenant()})
        return False
    except Exception as e:                                           # noqa: BLE001 : une image ne bloque pas les autres
        bilan["erreurs"] += 1
        log.error("Commons, %s : %r", f["fichier"], e)
        return False
    f["chemin"] = cible.relative_to(ctx.dossier).as_posix()
    if res.statut == 304:
        bilan["reponses_304"] += 1
        bilan["octets_economises"] += connue[0]["octets"] or 0
        ctx.base.enregistrer("images", {"url": f["url_miniature"], "statut": 304, "date": maintenant(),
                                        "jour": ctx.jour})
        return True
    exif = lire_exif(cible)
    ctx.base.enregistrer("images", {
        "url": f["url_miniature"], "origine": "commons", "chemin": f["chemin"], "type_mime": res.type_mime,
        "octets": res.octets, "etag": res.etag, "sha256": res.sha256, "phash": empreinte_perceptuelle(cible),
        "statut": 200, "date": maintenant(), "jour": ctx.jour})
    ctx.base.enregistrer("exif", {
        "url": f["url_miniature"], "appareil": exif["appareil"], "date_prise": exif["date_prise"],
        "latitude": exif["latitude"], "longitude": exif["longitude"],
        "brut": json.dumps(exif["brut"], ensure_ascii=False, default=str)})
    bilan["telechargees"] += 1
    bilan["octets"] += res.octets
    return True


async def collecter(ctx) -> dict:
    bilan = dict.fromkeys(["fichiers", "licence_refusee", "retenues", "telechargees", "reponses_304", "octets",
                           "octets_economises", "refusees", "erreurs", "villes_en_echec"], 0)
    vus: set[str] = set()                # un fichier classé dans deux villes n'est compté qu'une fois
    async with ClientAsync(ctx.config, ctx.base) as client:
        for ville, categorie in CATEGORIES.items():
            try:
                pages = await lister(client, ctx.config.commons_api_url, categorie)
            except Exception as e:                                   # noqa: BLE001 : une ville n'empêche pas les autres
                bilan["villes_en_echec"] += 1
                log.error("Commons, catégorie %s : %r", categorie, e)
                continue
            fichiers = sorted(filter(None, (lire_fichier(p, ville) for p in pages if p["title"] not in vus)),
                              key=lambda f: f["fichier"])
            vus |= {f["fichier"] for f in fichiers}
            autorises = [f for f in fichiers if f["_autorisee"]]
            choisis = autorises[:MAX_PAR_VILLE]
            reussis = await asyncio.gather(*(_telecharger(ctx, client, f, bilan) for f in choisis))
            retenus = {f["fichier"] for f, ok in zip(choisis, reussis) if ok}
            for f in fichiers:
                ligne = {c: v for c, v in f.items() if not c.startswith("_")}
                ctx.base.enregistrer("commons", {**ligne, "chemin": f.get("chemin"), "date": maintenant(),
                                                 "retenue": int(f["fichier"] in retenus)})
            # Un fichier retiré de la catégorie depuis la dernière fois n'est plus retenu.
            for r in ctx.base.lire("SELECT fichier FROM commons WHERE ville = ? AND retenue = 1", (ville,)):
                if r["fichier"] not in retenus:
                    ctx.base.executer("UPDATE commons SET retenue = 0 WHERE fichier = ?", (r["fichier"],))
            bilan["fichiers"] += len(fichiers)
            bilan["licence_refusee"] += sum(not licence_autorisee(f["licence"]) for f in fichiers)
            bilan["retenues"] += len(retenus)
            log.info("%s : %d fichiers, %d utilisables, %d retenus", ville, len(fichiers), len(autorises), len(retenus))
    return bilan


def executer(ctx) -> dict:
    bilan = asyncio.run(collecter(ctx))
    if not bilan["retenues"]:
        raise RuntimeError(f"aucune image Commons retenue : {bilan}")
    return bilan
