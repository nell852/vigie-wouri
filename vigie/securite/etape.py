"""Étape « securite » : photos avec GPS, copies nettoyées, robot du 14 novembre (reprise par Nell).

Sorties dans donnees/securite/ (non versionné : le journal contient des adresses IP) :
photos_gps.csv, photos_propres/, acces-*.log, robot.json, robot.md.
"""
from __future__ import annotations

import csv
import json
import logging
import re
from pathlib import PurePosixPath
from urllib.parse import urljoin

from vigie.rendu.espace_partenaire import se_connecter
from vigie.securite import robot
from vigie.securite.nettoyage import EXTENSIONS, metadonnees_restantes, nettoyer

log = logging.getLogger("vigie.securite")
COLONNES_GPS = ["annonce", "partenaire", "latitude", "longitude", "appareil", "date_prise", "url", "chemin"]


def photos_gps(base) -> list[dict]:
    return [dict(r) for r in base.lire("""
        SELECT i.annonce, a.partenaire, x.latitude, x.longitude, x.appareil, x.date_prise, i.url, i.chemin
        FROM exif x JOIN images i ON i.url = x.url LEFT JOIN annonces a ON a.id = i.annonce
        WHERE x.latitude IS NOT NULL AND x.longitude IS NOT NULL AND i.origine = 'wouri'
        ORDER BY i.annonce, i.url""")]


def traiter_gps(ctx) -> dict:
    photos = photos_gps(ctx.base)
    with open(ctx.chemin("securite", "photos_gps.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES_GPS)
        w.writeheader()
        w.writerows(photos)
    propres = 0
    for p in photos:
        source = ctx.dossier / p["chemin"]
        if not source.is_file() or source.suffix.lower() not in EXTENSIONS:
            log.warning("Photo à nettoyer absente : %s", p["chemin"])
            continue
        cible = ctx.chemin("securite", "photos_propres", p["annonce"], source.name)
        nettoyer(source, cible)
        restes = metadonnees_restantes(cible)
        if restes:
            log.error("Métadonnées restantes dans %s : %s", cible, restes)
        else:
            propres += 1
    return {"photos_gps": len(photos), "photos_nettoyees": propres}


def liens_journaux(client) -> list[str]:
    """Adresses des journaux, trouvées en suivant les liens de l'espace partenaire."""
    accueil = client.get("/espace/")
    page = next((m for m in re.findall(r'href="([^"]+)"', accueil.text) if "journ" in m), None)
    if page is None:
        raise RuntimeError("lien vers les journaux introuvable dans l'espace partenaire")
    r = client.get(urljoin(accueil.url, page))
    return [urljoin(r.url, lien) for lien in dict.fromkeys(re.findall(r'href="([^"]+\.log)"', r.text))]


def traiter_journal(ctx) -> dict:
    client = ctx.client()
    se_connecter(client, ctx.config.groupe, ctx.config.mot_de_passe)
    # Le journal de l'incident est celui d'une journée précise ; l'autre est le journal de notre propre groupe.
    incident = next((u for u in liens_journaux(client) if re.search(r"\d{4}-\d{2}-\d{2}", u)), None)
    if incident is None:
        raise RuntimeError("journal de l'incident introuvable")
    fichier = ctx.chemin("securite", PurePosixPath(incident).name)
    fichier.write_bytes(client.get(incident).content)
    robots_txt = client.get("/robots.txt").text
    resultat = robot.analyser(fichier, robots_txt)
    ctx.chemin("securite", "robot.json").write_text(json.dumps(resultat, ensure_ascii=False, indent=2), encoding="utf-8")
    ctx.chemin("securite", "robot.md").write_text(robot.en_markdown(resultat) + "\n", encoding="utf-8")
    return {"robots": [r["ip"] for r in resultat["robots"]], "journal_lignes": resultat["lignes"]}


def executer(ctx) -> dict:
    bilan = traiter_gps(ctx)
    bilan.update(traiter_journal(ctx))
    return bilan
