"""Répétition de la soutenance : nouveau code de groupe + nouveau secret, base vide, Vigie complète.

    python outils/repetition.py --groupe G42 --secret mon-secret-du-jour
    python outils/repetition.py --groupe G42 --secret abc --sauf vision --port 8019

Ce que fait le script, sans toucher au site ni aux données du groupe :
1. lance une seconde instance du site (autre port) avec WOURI_GROUPE / WOURI_SECRET, et vérifie qu'elle
   répond avec le bon code de groupe ;
2. lance « python -m vigie --base-vide » vers ce site, dans un dossier à part
   (repetitions/<groupe>-<heure>/) : base, images, captures, rapport et journaux séparés ;
3. affiche le bilan : statut et durée de chaque étape, jetons de contrôle collectés par source ;
4. arrête la seconde instance du site.

Le jour de la soutenance, on ne répète pas : on applique docs/soutenance.md sur le vrai site.
"""
from __future__ import annotations

import argparse
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
SITE = Path(os.environ.get("WOURI_SITE_DIR", RACINE.parent / "TP_Groupe_site_etudiants" / "wouri_marketplace"))


def port_libre(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def attendre_site(url: str, groupe: str, delai: float = 60) -> None:
    fin = time.time() + delai
    while time.time() < fin:
        try:
            page = urllib.request.urlopen(url, timeout=3).read().decode("utf-8", "replace")
            if f'data-groupe="{groupe}"' in page:
                return
            raise RuntimeError(f"le site répond, mais pas avec le groupe {groupe}")
        except OSError:
            time.sleep(1)
    raise RuntimeError(f"le site ne répond pas sur {url} après {delai:.0f} s")


def bilan(base: Path) -> None:
    cx = sqlite3.connect(base)
    exe = cx.execute("SELECT MAX(id) FROM executions").fetchone()[0]
    print("\nÉtapes :")
    for etape, statut, duree, erreur in cx.execute(
            "SELECT etape, statut, duree_s, erreur FROM etapes WHERE execution = ? ORDER BY rowid", (exe,)):
        print(f"  {etape:<18} {statut:<8} {duree or 0:7.1f} s  {erreur or ''}")
    print("\nJetons de contrôle collectés :")
    total = 0
    for source, n in cx.execute("SELECT source, COUNT(*) FROM controles GROUP BY source ORDER BY source"):
        print(f"  {source:<8} {n}")
        total += n
    print(f"  {'total':<8} {total}")
    for table in ("annonces", "photos", "images", "captures", "verifications", "requetes"):
        print(f"  {table:<14} {cx.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python outils/repetition.py", description=__doc__.split("\n")[0])
    p.add_argument("--groupe", required=True, help="nouveau code de groupe (ex. G42)")
    p.add_argument("--secret", required=True, help="nouveau secret des jetons")
    p.add_argument("--port", type=int, default=8019, help="port de la seconde instance du site (défaut 8019)")
    p.add_argument("--sauf", action="append", default=[], help="étape à ne pas lancer (ex. vision), répétable")
    args = p.parse_args(argv)
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

    groupe = args.groupe.strip().upper()
    if not (SITE / "serveur.py").exists():
        print(f"Site introuvable : {SITE} (variable WOURI_SITE_DIR pour l'indiquer)")
        return 2
    if not port_libre(args.port):
        print(f"Le port {args.port} est déjà utilisé : choisir --port <autre>")
        return 2
    dossier = RACINE / "repetitions" / f"{groupe}-{datetime.now():%Y%m%d-%H%M%S}"
    dossier.mkdir(parents=True)
    url = f"http://127.0.0.1:{args.port}"

    env_site = {**os.environ, "WOURI_GROUPE": groupe, "WOURI_SECRET": args.secret, "WOURI_PORT": str(args.port),
                "WOURI_JOURNAL": str(dossier / "site_access.log"), "PYTHONIOENCODING": "utf-8"}
    print(f"1. Site de répétition : groupe {groupe}, port {args.port}")
    site = subprocess.Popen([sys.executable, "serveur.py"], cwd=SITE, env=env_site,
                            stdout=open(dossier / "site.log", "w", encoding="utf-8"), stderr=subprocess.STDOUT)
    try:
        attendre_site(url + "/", groupe)
        print(f"   OK : le site répond avec le groupe {groupe}")
        env_vigie = {**os.environ, "WOURI_GROUPE": groupe, "WOURI_BASE_URL": url,
                     "VIGIE_DOSSIER_DONNEES": str(dossier / "donnees"),
                     "VIGIE_DOSSIER_JOURNAUX": str(dossier / "journaux"), "PYTHONIOENCODING": "utf-8"}
        commande = [sys.executable, "-m", "vigie", "--base-vide"] + [x for e in args.sauf for x in ("--sauf", e)]
        print(f"2. Vigie sur base vide : {' '.join(commande[1:])}  (dossier {dossier.relative_to(RACINE)})")
        debut = time.time()
        code = subprocess.call(commande, cwd=RACINE, env=env_vigie)
        print(f"   Vigie terminée en {time.time() - debut:.0f} s, code de sortie {code}")
        bilan(dossier / "donnees" / "vigie.db")
        print(f"\nRapport : {dossier / 'donnees' / 'rapports' / 'rapport-dernier.html'}")
        return code
    finally:
        site.terminate()
        site.wait(timeout=10)
        print("3. Site de répétition arrêté.")


if __name__ == "__main__":
    raise SystemExit(main())
