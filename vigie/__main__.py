"""Point d'entrée de la Vigie : python -m vigie

    python -m vigie                         # toutes les étapes, dans l'ordre
    python -m vigie --etape captures        # une seule étape (répétable : --etape a --etape b)
    python -m vigie --sauf vision           # tout sauf certaines étapes
    python -m vigie --base-vide             # soutenance : supprime base et fichiers produits, puis tout relance
    python -m vigie --liste                 # liste des étapes et de leur responsable

Code de sortie : 0 si la collecte a réussi (même si une autre étape a échoué : voir le bilan),
1 si une étape indispensable a échoué (déclenche l'alerte du timer systemd).
"""
from __future__ import annotations

import argparse
import sys

from vigie import orchestrateur as o
from vigie.config import ConfigIncomplete, charger_config


def analyser_arguments(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="python -m vigie", description="Vigie Wouri Marketplace")
    p.add_argument("--etape", action="append", choices=o.NOMS, metavar="NOM",
                   help=f"n'exécuter que cette étape (répétable) : {', '.join(o.NOMS)}")
    p.add_argument("--sauf", action="append", choices=o.NOMS, metavar="NOM", default=[],
                   help="exécuter toutes les étapes sauf celle-ci (répétable)")
    p.add_argument("--base-vide", action="store_true",
                   help="supprimer la base et les fichiers produits avant de lancer (soutenance)")
    p.add_argument("--liste", action="store_true", help="afficher les étapes et quitter")
    p.add_argument("-v", "--verbeux", action="store_true", help="journal détaillé (DEBUG)")
    return p.parse_args(argv)


def main(argv=None) -> int:
    for flux in (sys.stdout, sys.stderr):              # console Windows : accents corrects
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    args = analyser_arguments(argv)
    if args.liste:
        for e in o.ETAPES:
            print(f"{e.nom:<18} {e.responsable:<7} {e.module:<30} {e.description}")
        return 0
    try:
        config = charger_config()
    except ConfigIncomplete as e:
        print(e, file=sys.stderr)
        return 2
    chemin_journal = o.configurer_journal(config, args.verbeux)

    if args.base_vide:
        with o.verrou(config.dossier_donnees):
            supprimes = o.vider(config)
        o.log.info("Base vide demandée : supprimé %s", ", ".join(supprimes) or "rien (déjà vide)")

    demandees = args.etape or o.NOMS
    etapes = [e for e in o.ETAPES if e.nom in demandees and e.nom not in args.sauf]
    try:
        id_exec, lignes = o.executer(config, etapes)
    except RuntimeError as e:                      # verrou : une exécution est déjà en cours
        o.log.error("%s", e)
        return 3

    print("\n" + "=" * 20 + f" BILAN de l'exécution n° {id_exec} " + "=" * 20)
    print(o.resume_texte(lignes))
    print(f"Journal : {chemin_journal}   Base : {config.chemin_base}")
    indispensables = {e.nom for e in etapes if e.indispensable}
    return 1 if any(ligne["etape"] in indispensables and ligne["statut"] == "echec" for ligne in lignes) else 0


if __name__ == "__main__":
    sys.exit(main())
