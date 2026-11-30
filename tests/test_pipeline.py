import pytest
from scrapy.exceptions import DropItem

from wouri_scraper.pipelines import SQLitePipeline, ValidationPipeline
from vigie.base.db import Base

ITEM = {"_type": "annonce", "id_annonce": "A0001", "titre": "T", "isbn": "9782070612758",
        "partenaire": "P", "prix": 15500.0, "etat": "neuf", "description": "",
        "url": "http://x/annonce/t-a0001",
        "photos": [{"url": "http://x/i-400.jpg", "largeur": 400}]}
PHOTOS_API = {"_type": "photos", "id_annonce": "A0001",
              "photos": [{"url": "http://x/j-400.jpg", "largeur": 400},
                         {"url": "http://x/j-800.jpg", "largeur": 800}]}
CTRL = {"_type": "controle", "chemin": "/annonces/", "jeton": "abc",
        "jour": "2026-11-30", "source": "html"}
CTRL_P2 = {**CTRL, "chemin": "/annonces/?page=2", "jeton": "def"}
CTRL_API = {**CTRL, "chemin": "/api/annonces/A0001/photos", "jeton": "ghi", "source": "json"}
PARTENAIRE = {"_type": "partenaire", "url": "http://x/partenaire/p1", "nom": "P",
              "id_partenaire": "P01", "ville": "Douala", "description": "d",
              "photos": [{"url": "http://x/v-400.jpg", "largeur": 400}]}


def compter(base, table):
    return base.lire(f"SELECT COUNT(*) FROM {table}")[0][0]


def test_pas_de_doublons_et_schema_commun(tmp_path):
    base = Base(tmp_path / "t.db")
    pv, ps = ValidationPipeline(base), SQLitePipeline(base)
    for _ in range(2):                                   # deux exécutions le même jour
        for it in (ITEM, PHOTOS_API, CTRL, CTRL_P2, CTRL_API, PARTENAIRE):
            ps.process_item(pv.process_item(dict(it)))
    assert compter(base, "annonces") == 1
    assert compter(base, "photos") == 3                  # 1 fiche + 2 API
    assert compter(base, "controles") == 3
    assert compter(base, "partenaires") == 1
    ligne = base.lire("SELECT id, prix FROM annonces")[0]
    assert ligne["id"] == "A0001" and ligne["prix"] == 15500
    sources = {r["source"] for r in base.lire("SELECT source FROM photos")}
    assert sources == {"scrapy", "api"}
    base.fermer()


def test_rejet_enregistre(tmp_path):
    base = Base(tmp_path / "t.db")
    pv = ValidationPipeline(base)
    with pytest.raises(DropItem):
        pv.process_item({**ITEM, "isbn": "123"})
    assert compter(base, "rejets") == 1
    base.fermer()