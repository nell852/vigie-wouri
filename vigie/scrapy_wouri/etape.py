"""Étape « collecte » de la Vigie (M2, Evra) : lance le spider Scrapy dans un sous-processus.

Le moteur de Scrapy (Twisted) ne démarre qu'une fois par processus : on le lance à part, en lui
transmettant l'exécution en cours (ctx.env_sous_processus) pour qu'il écrive dans la même base.
"""
import os
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]          # vigie-wouri/
DOSSIER = RACINE / "wouri_scraper"


def executer(ctx):
    env = ctx.env_sous_processus()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(RACINE), env.get("PYTHONPATH")]))
    subprocess.run([sys.executable, "-m", "scrapy", "crawl", "annonces"], cwd=DOSSIER, env=env, check=True)
    n = ctx.base.lire("SELECT COUNT(*) n FROM annonces WHERE jour = ?", (ctx.jour,))[0]["n"]
    if n == 0:
        raise RuntimeError("collecte terminée mais aucune annonce enregistrée")
    photos = ctx.base.lire("SELECT COUNT(*) n FROM photos")[0]["n"]
    return {"annonces": n, "photos": photos}
