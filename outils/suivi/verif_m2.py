"""Vérification de la mission 2. Usage (depuis vigie-wouri) : python outils/suivi/verif_m2.py"""
import sqlite3
from pathlib import Path

db = sqlite3.connect(Path(__file__).resolve().parents[2] / "donnees" / "vigie.db")

for t in ("annonces", "photos", "controles", "partenaires", "photos_partenaires"):
    print(t, db.execute(f"select count(*) from {t}").fetchone()[0])

print("jetons par source :", db.execute(
    "select source,count(*) from controles group by source").fetchall())

api = {r[0].split("/")[3] for r in db.execute(
    "select chemin from controles where source='api'")}
ids = [r[0] for r in db.execute("select id_annonce, url from annonces order by id_annonce")]
sans = [i for i in ids if i not in api]
print("annonces sans appel API :", len(sans), sans[:10])
if sans:
    print("exemple :", db.execute(
        "select url from annonces where id_annonce=?", (sans[0],)).fetchone()[0])

print("photos par annonce (nb photos, nb annonces) :", db.execute(
    "select n,count(*) from (select annonce,count(*) n from photos group by annonce) "
    "group by n").fetchall())