# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html

import logging
import sqlite3
from datetime import date
from pathlib import Path

# useful for handling different item types with a single interface
from itemadapter import ItemAdapter
from pydantic import ValidationError
from scrapy import signals
from scrapy.exceptions import DropItem

from .models import AnnonceModel

# racine du dépôt : pipelines.py est dans vigie-wouri/wouri_scraper/wouri_scraper/
RACINE = Path(__file__).resolve().parents[2]

rejets = logging.getLogger("rejets")

SCHEMA = """
CREATE TABLE IF NOT EXISTS annonces(
    id_annonce TEXT, titre TEXT, isbn TEXT, partenaire TEXT, prix REAL,
    etat TEXT, description TEXT, url TEXT, date_collecte TEXT,
    PRIMARY KEY(id_annonce, date_collecte));
CREATE TABLE IF NOT EXISTS photos(
    annonce TEXT, url TEXT, largeur INTEGER,
    UNIQUE(annonce, url));
CREATE TABLE IF NOT EXISTS controles(
    chemin TEXT, jeton TEXT, jour TEXT, source TEXT,
    UNIQUE(chemin, jour, source));
CREATE TABLE IF NOT EXISTS partenaires(
    url TEXT PRIMARY KEY, nom TEXT);
"""


class ValidationPipeline:
    """Valide chaque annonce avec Pydantic ; les rejets vont dans donnees/rejets.log."""

    def __init__(self):
        dossier = RACINE / "donnees"
        dossier.mkdir(exist_ok=True)
        if not rejets.handlers:
            rejets.addHandler(
                logging.FileHandler(dossier / "rejets.log", encoding="utf-8"))
        rejets.setLevel(logging.INFO)
        rejets.propagate = True

    def process_item(self, item, spider=None):
        if item.get("_type") != "annonce":
            return item
        try:
            m = AnnonceModel(**{k: v for k, v in item.items() if k != "_type"})
        except ValidationError as e:
            rejets.warning("REJET %s : %s", item.get("url"), e.errors())
            raise DropItem(f"annonce invalide : {item.get('url')}")
        return {"_type": "annonce", **m.model_dump()}


class SQLitePipeline:
    """Enregistre annonces, photos, jetons de contrôle et partenaires.
    Les clés uniques évitent les doublons si on relance le même jour."""

    def __init__(self, chemin):
        Path(chemin).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(chemin)
        self.db.executescript(SCHEMA)
        self.jour = date.today().isoformat()

    @classmethod
    def from_crawler(cls, crawler):
        defaut = str(RACINE / "donnees" / "vigie.db")
        p = cls(crawler.settings.get("DB_PATH", defaut))
        crawler.signals.connect(p.fermer, signal=signals.spider_closed)
        return p

    def fermer(self, spider=None):
        self.db.commit()
        self.db.close()

    def process_item(self, item, spider=None):
        t = item.get("_type")
        if t == "annonce":
            self.db.execute(
                """INSERT INTO annonces VALUES(?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id_annonce, date_collecte) DO UPDATE SET
                   titre=excluded.titre, isbn=excluded.isbn,
                   partenaire=excluded.partenaire, prix=excluded.prix,
                   etat=excluded.etat, description=excluded.description,
                   url=excluded.url""",
                (item["id_annonce"], item["titre"], item["isbn"], item["partenaire"],
                 item["prix"], item["etat"], item["description"], item["url"], self.jour))
            for p in item["photos"]:
                self.db.execute("INSERT OR IGNORE INTO photos VALUES(?,?,?)",
                                (item["id_annonce"], p["url"], p["largeur"]))
        elif t == "controle":
            self.db.execute("INSERT OR IGNORE INTO controles VALUES(?,?,?,?)",
                            (item["chemin"], item["jeton"], item["jour"], item["source"]))
        elif t == "partenaire":
            self.db.execute("INSERT OR REPLACE INTO partenaires VALUES(?,?)",
                            (item["url"], item["nom"]))
        self.db.commit()
        return item