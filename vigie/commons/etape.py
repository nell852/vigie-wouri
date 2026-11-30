"""Étape « commons » de la Vigie (M4 - D3, Mylène) : images libres de Wikimedia Commons."""
from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path

from vigie.base.db import maintenant
from vigie.collecte import ClientAsync
from vigie.commons.api import MAX_PAR_VILLE, VILLES, lister_images_ville
from vigie.images.telechargeur import ImageRefusee, telecharger

log = logging.getLogger("vigie.commons")


def destination_commons(dossier: Path, ville: str, fichier: str) -> Path:
    ville_propre = re.sub(r"[^\w-]", "_", ville.lower())
    nom_propre = re.sub(r"[^\w.-]", "_", fichier.removeprefix("File:"))
    return dossier / "commons" / ville_propre / nom_propre


async def _traiter_commons(ctx) -> dict:
    bilan = {"consultees": 0, "retenues": 0, "telechargees": 0, "reponses_304": 0, "erreurs": 0}
    limite = int(ctx.options.get("limite_commons", MAX_PAR_VILLE))

    async with ClientAsync(ctx.config, ctx.base) as client:
        for ville, categorie in VILLES.items():
            fiches = await lister_images_ville(client, ctx.config.commons_api_url, ville, categorie, limite=limite)
            bilan["consultees"] += len(fiches)

            for fiche in fiches:
                chemin_local = None
                if fiche["retenue"] == 1:
                    bilan["retenues"] += 1
                    cible = destination_commons(ctx.dossier, ville, fiche["fichier"])
                    try:
                        res = await telecharger(client, fiche["url_miniature"], cible)
                        chemin_local = cible.relative_to(ctx.dossier).as_posix()
                        if res.statut == 304:
                            bilan["reponses_304"] += 1
                        else:
                            bilan["telechargees"] += 1
                    except ImageRefusee as e:
                        bilan["erreurs"] += 1
                        log.warning("Miniature Commons refusée (%s) : %s", fiche["fichier"], e)
                    except Exception as e:  # noqa: BLE001
                        bilan["erreurs"] += 1
                        log.error("Erreur téléchargement Commons (%s) : %r", fiche["fichier"], e)

                ctx.base.enregistrer("commons", {
                    **fiche,
                    "chemin": chemin_local,
                    "date": maintenant(),
                })

    return bilan


def executer(ctx) -> dict:
    log.info("Collecte Wikimedia Commons pour : %s", ", ".join(VILLES))
    return asyncio.run(_traiter_commons(ctx))