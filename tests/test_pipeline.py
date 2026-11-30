import sqlite3

from wouri_scraper.pipelines import SQLitePipeline

ITEM = {"_type": "annonce", "id_annonce": "a0001", "titre": "T", "isbn": "9782070612758",
        "partenaire": "P", "prix": 15500.0, "etat": "neuf", "description": "",
        "url": "http://x/annonce/t-a0001",
        "photos": [{"url": "http://x/i-400.jpg", "largeur": 400}]}
CONTROLE = {"_type": "controle", "chemin": "/annonces/", "jeton": "abc",
            "jour": "2026-11-30", "source": "html"}
CONTROLE_P2 = {**CONTROLE, "chemin": "/annonces/?page=2", "jeton": "def"}
PARTENAIRE = {"_type": "partenaire", "url": "http://x/partenaire/p1", "nom": "P",
              "id_partenaire": "P01", "adresse": "Akwa, Douala", "ville": "Douala",
              "depuis": "2026-09-12", "nb_annonces": 23, "description": "d",
              "photos": [{"url": "http://x/v-400.jpg", "largeur": 400}]}


def compter(chemin, table):
    db = sqlite3.connect(chemin)
    n = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    db.close()
    return n


def test_pas_de_doublons(tmp_path):
    chemin = str(tmp_path / "t.db")
    for _ in range(2):                      # deux exécutions le même jour
        p = SQLitePipeline(chemin)
        for it in (ITEM, CONTROLE, CONTROLE_P2, PARTENAIRE):
            p.process_item(dict(it))
        p.fermer()
    assert compter(chemin, "annonces") == 1
    assert compter(chemin, "photos") == 1
    assert compter(chemin, "controles") == 2        # page 1 et page 2 restent distinctes
    assert compter(chemin, "partenaires") == 1
    assert compter(chemin, "photos_partenaires") == 1


def test_migration_ancienne_table(tmp_path):
    chemin = str(tmp_path / "t.db")
    db = sqlite3.connect(chemin)
    db.execute("CREATE TABLE partenaires(url TEXT PRIMARY KEY, nom TEXT)")
    db.execute("INSERT INTO partenaires VALUES('http://x/p/a','A')")
    db.commit()
    db.close()
    p = SQLitePipeline(chemin)
    p.fermer()
    db = sqlite3.connect(chemin)
    cols = {r[1] for r in db.execute("PRAGMA table_info(partenaires)")}
    nb = db.execute("SELECT COUNT(*) FROM partenaires").fetchone()[0]
    db.close()
    assert {"id_partenaire", "ville", "nb_annonces"} <= cols
    assert nb == 1                                  # l'ancienne ligne est conservée