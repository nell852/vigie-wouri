"""Montre ce qui a été produit, mission par mission, sans envoyer aucune requête.

    python outils/montrer.py             # tout
    python outils/montrer.py m2          # une partie : m1 m2 m3 m4 m5 m6 ia cyber asi opt jetons
    python outils/montrer.py --json      # exporte chaque table dans donnees/exports/<table>.json

La base SQLite (donnees/vigie.db) est le livrable : l'export JSON n'en est qu'une copie lisible.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DONNEES = RACINE / "donnees"
# partie -> (titre, [(libellé, requête)], [fichiers ou dossiers])
PARTIES = {
    "m1": ("Mission 1 : collecte responsable", [
        ("Requêtes par source et statut", "SELECT source, statut, COUNT(*) nombre, SUM(octets) octets FROM requetes GROUP BY 1, 2"),
        ("Exemples", "SELECT source, url, statut, octets, duree_ms, date FROM requetes ORDER BY id DESC LIMIT 3")],
        ["vigie/collecte/politique.py", "vigie/collecte/regles.py", "tests/test_m1_collecte.py", ".env.example"]),
    "m2": ("Mission 2 : annonces (Scrapy)", [
        ("Volumes", "SELECT (SELECT COUNT(*) FROM annonces) annonces, (SELECT COUNT(*) FROM partenaires) partenaires, "
                    "(SELECT COUNT(*) FROM photos) photos, (SELECT COUNT(*) FROM rejets WHERE source = 'scrapy') rejets"),
        ("Photos par largeur", "SELECT largeur, COUNT(*) nombre FROM photos GROUP BY 1"),
        ("Exemples", "SELECT id, titre, partenaire, prix, etat, jour FROM annonces ORDER BY id LIMIT 3")],
        ["wouri_scraper/", "vigie/scrapy_wouri/etape.py", "tests/test_spider.py", "tests/test_pipeline.py"]),
    "m3": ("Mission 3 : captures et espace partenaire", [
        ("Captures", "SELECT COUNT(*) nombre, MAX(navigateur) navigateur, MAX(date) derniere FROM captures"),
        ("Exemples", "SELECT annonce, chemin, substr(sha256, 1, 16) sha256, date FROM captures ORDER BY annonce LIMIT 3"),
        ("Statistiques de l'API interne", "SELECT annonce, donnees FROM stats_partenaire ORDER BY annonce LIMIT 3")],
        ["donnees/captures/", "vigie/rendu/captures.py", "vigie/rendu/espace_partenaire.py"]),
    "m4": ("Mission 4 : images et Commons", [
        ("Images", "SELECT origine, COUNT(*) nombre, SUM(octets) octets FROM images GROUP BY 1"),
        ("Empreintes", "SELECT annonce, substr(sha256, 1, 16) sha256, phash, etag FROM images WHERE origine = 'wouri' LIMIT 3"),
        ("Commons retenues", "SELECT ville, COUNT(*) listees, SUM(retenue) retenues FROM commons GROUP BY 1"),
        ("Crédits", "SELECT credit FROM commons WHERE retenue = 1 LIMIT 3")],
        ["donnees/images/", "donnees/commons/", "vigie/images/", "vigie/commons/"]),
    "m5": ("Mission 5 : lecture des captures", [
        ("Vérifications", "SELECT statut, COUNT(*) nombre FROM verifications GROUP BY 1"),
        ("Suspectes", "SELECT annonce, prix_saisi, prix_lu, ecart, statut FROM verifications WHERE statut = 'suspecte' LIMIT 10"),
        ("Photos presque identiques", "SELECT annonce_a, annonce_b, distance FROM doublons LIMIT 10")],
        ["donnees/reference.csv", "vigie/lecture/"]),
    "m6": ("Mission 6 : mise en production", [
        ("Exécutions", "SELECT id, debut, fin, statut, groupe FROM executions ORDER BY id DESC LIMIT 5"),
        ("Dernière durée de chaque étape", "SELECT etape, statut, duree_s, fichiers, requetes, MAX(execution) execution "
                                           "FROM etapes WHERE statut = 'succes' GROUP BY etape ORDER BY MIN(rowid)")],
        ["donnees/rapports/rapport-dernier.html", "vigie/orchestrateur.py", "journaux/vigie.log"]),
    "ia": ("Volet IA", [("Prétraitement utilisé", "SELECT pretraitement, COUNT(*) nombre FROM verifications GROUP BY 1")],
           ["donnees/reference.csv", "resultats.md", "docs/reference_repartition.md"]),
    "cyber": ("Volet cybersécurité", [
        ("Photos avec GPS", "SELECT i.annonce, a.partenaire, x.latitude, x.longitude, x.appareil FROM exif x "
                            "JOIN images i ON i.url = x.url LEFT JOIN annonces a ON a.id = i.annonce "
                            "WHERE x.latitude IS NOT NULL AND i.origine = 'wouri' ORDER BY 1")],
        ["donnees/securite/photos_gps.csv", "donnees/securite/photos_propres/", "donnees/securite/robot.md",
         "donnees/securite/robot.json", "vigie/securite/robot.py", "vigie/securite/nettoyage.py"]),
    "asi": ("Volet ASI", [
        ("Réponses 304 par exécution", "SELECT execution, COUNT(*) reponses_304 FROM requetes WHERE statut = 304 GROUP BY 1")],
        ["donnees/mesures/", "deploy/", "vigie/exploitation/purge.py", "vigie/exploitation/alerte.py"]),
    "opt": ("Partie optionnelle : modèle de vision", [
        ("Réponses", "SELECT modele, COUNT(*) captures, SUM(valide) valides, ROUND(AVG(duree_ms) / 1000.0, 1) secondes FROM vision GROUP BY 1"),
        ("Exemples", "SELECT annonce, titre_lu, prix_lu, bandeau, personne FROM vision ORDER BY annonce LIMIT 5")],
        ["donnees/mesures/vision_modele.json", "donnees/securite/images_pieges.csv", "vigie/vision/"]),
    "jetons": ("Jetons de contrôle", [
        ("Par source", "SELECT source, COUNT(*) nombre FROM controles GROUP BY 1"),
        ("Exemples", "SELECT chemin, jeton, jour, source FROM controles ORDER BY source, chemin LIMIT 8")], []),
}


def montrer(cx: sqlite3.Connection, cle: str) -> None:
    titre, requetes, fichiers = PARTIES[cle]
    print(f"\n{'=' * 78}\n{titre}\n{'=' * 78}")
    for libelle, sql in requetes:
        cur = cx.execute(sql)
        colonnes, lignes = [d[0] for d in cur.description], cur.fetchall()
        print(f"\n- {libelle}" + ("" if lignes else " : rien pour l'instant"))
        for ligne in lignes:
            print("    " + " | ".join(f"{c}={v}" for c, v in zip(colonnes, ligne)))
    if fichiers:
        print("\n- Fichiers")
        for f in fichiers:
            chemin = RACINE / f
            detail = "absent"
            if chemin.is_dir():
                contenu = [x for x in chemin.rglob("*") if x.is_file() and "__pycache__" not in x.parts]
                detail = f"{len(contenu)} fichier(s)"
            elif chemin.is_file():
                detail = f"{chemin.stat().st_size} octets"
            print(f"    {f:<42} {detail}")


def exporter(cx: sqlite3.Connection) -> None:
    dossier = DONNEES / "exports"
    dossier.mkdir(exist_ok=True)
    tables = [r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    for table in tables:
        cur = cx.execute(f"SELECT * FROM {table}")
        colonnes = [d[0] for d in cur.description]
        lignes = [dict(zip(colonnes, r)) for r in cur]
        (dossier / f"{table}.json").write_text(json.dumps(lignes, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"donnees/exports/{table}.json : {len(lignes)} ligne(s)")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cx = sqlite3.connect(f"file:{(DONNEES / 'vigie.db').as_posix()}?mode=ro", uri=True)
    if "--json" in sys.argv:
        exporter(cx)
        return 0
    for cle in [a for a in sys.argv[1:] if a in PARTIES] or PARTIES:
        montrer(cx, cle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
