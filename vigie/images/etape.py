"""Étape « telechargements » de la Vigie (M4, reprise par Nell) : photos des annonces et des partenaires.

Lit les tables photos et photos_partenaires (remplies par la collecte Scrapy et les captures), garde la plus grande taille de
chaque photo, la télécharge (ou reçoit un 304 si elle n'a pas changé), puis enregistre :
- images : chemin, type, taille, ETag, SHA-256, empreinte perceptuelle, dernier statut ;
- exif : appareil, date, latitude, longitude, toutes les balises lues ;
- controles : le jeton de contrôle trouvé dans les métadonnées (source « exif »).
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from pathlib import Path

from vigie.base.db import maintenant
from vigie.collecte import AccesInterdit, ClientAsync
from vigie.collecte.regles import chemin_et_requete
from vigie.images.metadonnees import empreinte_perceptuelle, lire_exif
from vigie.images.telechargeur import ImageRefusee, telecharger

log = logging.getLogger("vigie.images")
_TAILLE = re.compile(r"-(\d+)(\.\w+)$")          # p5792694452-1200.jpg : même photo, autre largeur


def photo_de(url: str) -> str:
    """Identifiant d'une photo indépendamment de sa taille."""
    return _TAILLE.sub(r"\2", url)


def a_telecharger(base, toutes_tailles: bool = False) -> list[dict]:
    """Une ligne par photo (la plus grande taille), ou toutes les tailles si demandé."""
    lignes = [dict(r) for r in base.lire("SELECT annonce, url, largeur FROM photos ORDER BY annonce, url")]
    if toutes_tailles:
        return lignes
    choix: dict[tuple, dict] = {}
    for ligne in lignes:
        cle = (ligne["annonce"], photo_de(ligne["url"]))
        if cle not in choix or (ligne["largeur"] or 0) > (choix[cle]["largeur"] or 0):
            choix[cle] = ligne
    return list(choix.values())


def photos_des_partenaires(base) -> list[dict]:
    """Photos de ville des fiches partenaires : une ligne par photo (la plus grande taille).
    Elles portent elles aussi un jeton de contrôle ; origine « partenaire » : jamais comparées aux annonces."""
    choix: dict[str, dict] = {}
    for r in base.lire("SELECT partenaire, url, largeur FROM photos_partenaires ORDER BY partenaire, url"):
        cle = photo_de(r["url"])
        if cle not in choix or (r["largeur"] or 0) > (choix[cle]["largeur"] or 0):
            choix[cle] = {"annonce": None, "partenaire": r["partenaire"], "url": r["url"], "largeur": r["largeur"]}
    return list(choix.values())


def destination(dossier: Path, annonce: str, url: str) -> Path:
    nom = re.sub(r"[^\w.-]", "_", url.rstrip("/").rsplit("/", 1)[-1]) or "image"
    return dossier / "images" / re.sub(r"[^\w-]", "_", annonce or "sans-annonce") / nom


async def _traiter(ctx, client, photo: dict, bilan: dict) -> None:
    url = photo["url"] if "://" in photo["url"] else ctx.config.base_url + photo["url"]
    partenaire = photo.get("partenaire")
    cible = destination(ctx.dossier, f"partenaire-{partenaire}" if partenaire else photo["annonce"], url)
    connue = ctx.base.lire("SELECT etag, octets, chemin FROM images WHERE url = ?", (url,))
    etag = connue[0]["etag"] if connue and cible.exists() else None
    try:
        res = await telecharger(client, url, cible, etag)
    except AccesInterdit:
        bilan["interdites"] += 1
        return
    except ImageRefusee as e:
        bilan["refusees"] += 1
        ctx.base.enregistrer("rejets", {"source": "telechargements", "url": url, "raison": str(e),
                                        "jour": ctx.jour, "date": maintenant()})
        log.warning("Image refusée %s : %s", url, e)
        return
    except Exception as e:                                         # noqa: BLE001 : une image ne bloque pas les autres
        bilan["erreurs"] += 1
        log.error("Téléchargement en échec %s : %r", url, e)
        return

    relatif = cible.relative_to(ctx.dossier).as_posix()
    if res.statut == 304:
        bilan["reponses_304"] += 1
        bilan["octets_economises"] += connue[0]["octets"] or 0
        ctx.base.enregistrer("images", {"url": url, "statut": 304, "date": maintenant(), "jour": ctx.jour})
        return

    meta = lire_exif(cible)
    ctx.base.enregistrer("images", {
        "url": url, "annonce": photo["annonce"], "origine": "partenaire" if partenaire else "wouri", "chemin": relatif, "type_mime": res.type_mime,
        "octets": res.octets, "etag": res.etag, "sha256": res.sha256, "phash": empreinte_perceptuelle(cible),
        "statut": 200, "date": maintenant(), "jour": ctx.jour})
    ctx.base.enregistrer("exif", {"url": url, "appareil": meta["appareil"], "date_prise": meta["date_prise"],
                                  "latitude": meta["latitude"], "longitude": meta["longitude"],
                                  "brut": json.dumps(meta["brut"], ensure_ascii=False, default=str)})
    if meta["jeton"]:
        ctx.base.enregistrer_jeton(chemin_et_requete(url), meta["jeton"], "exif", ctx.jour)
        bilan["jetons_exif"] += 1
    bilan["telechargees"] += 1
    bilan["octets"] += res.octets
    bilan["avec_gps"] += meta["latitude"] is not None


async def telecharger_tout(ctx, photos: list[dict]) -> dict:
    bilan = dict.fromkeys(["telechargees", "reponses_304", "octets", "octets_economises", "refusees",
                           "interdites", "erreurs", "jetons_exif", "avec_gps"], 0)
    async with ClientAsync(ctx.config, ctx.base) as client:
        # Le nombre de requêtes simultanées et le Crawl-delay sont bornés par ClientAsync (mission 1).
        await asyncio.gather(*(_traiter(ctx, client, p, bilan) for p in photos))
    return bilan


def executer(ctx) -> dict:
    photos = a_telecharger(ctx.base, ctx.options.get("toutes_tailles", False))
    if not photos:
        raise RuntimeError("table photos vide : lancer d'abord la collecte (étape collecte)")
    partenaires = photos_des_partenaires(ctx.base)
    log.info("%d photo(s) d'annonces et %d de partenaires à traiter", len(photos), len(partenaires))
    bilan = asyncio.run(telecharger_tout(ctx, photos + partenaires))
    return {"photos": len(photos), "photos_partenaires": len(partenaires), **bilan}
