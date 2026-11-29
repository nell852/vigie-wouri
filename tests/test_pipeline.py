import sqlite3
from wouri_scraper.pipelines import SQLitePipeline

ITEM = {"_type": "annonce", "id_annonce": "a0001", "titre": "T", "isbn": "9782070612758",
        "partenaire": "P", "prix": 15500.0, "etat": "neuf", "description": "",
        "url": "http://x/annonce/t-a0001",
        "photos": [{"url": "http://x/i-400.jpg", "largeur": 400}]}
CONTROLE = {"_type": "controle", "chemin": "/annonces/", "jeton": "abc",
            "jour": "2026-11-30", "source": "html"}


def test_pas_de_doublons(tmp_path):
    chemin = str(tmp_path / "t.db")
    for _ in range(2):                      # deux exécutions le même jour
        p = SQLitePipeline(chemin)
        p.process_item(dict(ITEM))
        p.process_item(dict(CONTROLE))
        p.fermer()
    db = sqlite3.connect(chemin)
    assert db.execute("SELECT COUNT(*) FROM annonces").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM controles").fetchone()[0] == 1