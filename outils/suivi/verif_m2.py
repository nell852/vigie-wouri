"""Vérification mission 2. Usage (depuis vigie-wouri) : python outils/suivi/verif_m2.py"""
import sqlite3
from pathlib import Path

db = sqlite3.connect(Path(__file__).resolve().parents[2] / "donnees" / "vigie.db")
for t in ("annonces", "photos", "controles", "partenaires", "rejets", "requetes"):
    print(t, db.execute(f"select count(*) from {t}").fetchone()[0])
print("jetons par source :", db.execute("select source,count(*) from controles group by source").fetchall())
print("photos par source :", db.execute("select source,count(*) from photos group by source").fetchall())
print("requêtes par statut :", db.execute("select statut,count(*) from requetes group by statut").fetchall())
api = {r[0].split("/")[3] for r in db.execute("select chemin from controles where source='json'")}
sans = [r[0] for r in db.execute("select id from annonces order by id") if r[0] not in api]
print("annonces sans appel API :", len(sans), sans[:5])
print("photos par annonce (nb photos, nb annonces) :", db.execute(
    "select n,count(*) from (select annonce,count(*) n from photos group by annonce) group by n").fetchall())