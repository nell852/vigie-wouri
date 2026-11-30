"""Tests des pipelines Scrapy (M2, Evra) sur la base commune temporaire (fixture base_test)."""
from wouri_scraper.pipelines import SQLitePipeline

ITEM = {"_type": "annonce", "id_annonce": "a0001", "titre": "T", "isbn": "9782070612758",
        "partenaire": "P", "prix": 15500.0, "etat": "neuf", "description": "",
        "url": "http://x/annonce/t-a0001",
        "photos": [{"url": "http://x/i-400.jpg", "largeur": 400}]}
PHOTOS_API = {"_type": "photos", "id_annonce": "a0001",
              "photos": [{"url": "http://x/j-400.jpg", "largeur": 400},
                         {"url": "http://x/j-800.jpg", "largeur": 800}]}
CONTROLE = {"_type": "controle", "chemin": "/annonces/", "jeton": "abc",
            "jour": "2026-11-30", "source": "html"}
CONTROLE_P2 = {**CONTROLE, "chemin": "/annonces/?page=2", "jeton": "def"}
CONTROLE_API = {**CONTROLE, "chemin": "/api/annonces/a0001/photos", "jeton": "ghi",
                "source": "api"}
PARTENAIRE = {"_type": "partenaire", "url": "http://x/partenaire/p1", "nom": "P",
              "id_partenaire": "P01", "adresse": "Akwa, Douala", "ville": "Douala",
              "depuis": "2026-09-12", "nb_annonces": 23, "description": "d",
              "photos": [{"url": "http://x/v-400.jpg", "largeur": 400}]}


def compter(base, table):
    return base.lire(f"SELECT COUNT(*) n FROM {table}")[0]["n"]


def test_pas_de_doublons(base_test):
    p = SQLitePipeline()
    for _ in range(2):                      # deux exécutions le même jour
        for it in (ITEM, PHOTOS_API, CONTROLE, CONTROLE_P2, CONTROLE_API, PARTENAIRE):
            p.process_item(dict(it))
    assert compter(base_test, "annonces") == 1
    assert compter(base_test, "photos") == 3           # 1 de la fiche + 2 de l'API
    assert compter(base_test, "controles") == 3        # page 1, page 2, API
    assert compter(base_test, "partenaires") == 1
    assert compter(base_test, "photos_partenaires") == 1


def test_colonnes_de_la_base_commune(base_test):
    p = SQLitePipeline()
    for it in (ITEM, CONTROLE_P2, PARTENAIRE):
        p.process_item(dict(it))
    a = base_test.lire("SELECT id, prix, jour FROM annonces")[0]
    assert a["id"] == "a0001" and a["prix"] == 15500 and a["jour"]          # prix entier, jour renseigné
    assert base_test.lire("SELECT chemin FROM controles")[0]["chemin"] == "/annonces/?page=2"
    pa = base_test.lire("SELECT id, ville, nb_annonces FROM partenaires")[0]
    assert (pa["id"], pa["ville"], pa["nb_annonces"]) == ("P01", "Douala", 23)
