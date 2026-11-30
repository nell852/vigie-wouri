"""Tests du pont Scrapy / M1, sans le site : un vrai Scrapy lancé contre le serveur factice."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.serveur_factice import ROBOTS, ServeurFactice
from vigie.base import Base

RACINE = Path(__file__).resolve().parents[1]
DELAI = 0.5                # Crawl-delay du serveur factice
MARGE = 0.15               # l'heure d'ARRIVÉE oscille un peu autour de l'heure d'envoi (machine de CI chargée)
SPIDER = """
import sys, scrapy
from scrapy.crawler import CrawlerProcess

class S(scrapy.Spider):
    name = "s"
    async def start(self):
        for chemin in ("/a", "/interdit", "/b", "/limite", "/c"):
            yield scrapy.Request(sys.argv[1] + chemin, callback=self.parse)
    def parse(self, response):
        pass

p = CrawlerProcess({"LOG_LEVEL": "ERROR", "DOWNLOAD_DELAY": 0, "ROBOTSTXT_OBEY": False, "RETRY_ENABLED": False,
                    "HTTPERROR_ALLOW_ALL": True, "CONCURRENT_REQUESTS": 4,
                    "DOWNLOADER_MIDDLEWARES": {"vigie.collecte.scrapy_m1.PolitiqueM1Middleware": 950}})
p.crawl(S)
p.start()
"""


@pytest.fixture
def serveur():
    def ok(chemin, n):
        return 200, {"Content-Type": "text/html"}, b"<html>ok</html>"
    s = ServeurFactice({"/robots.txt": lambda c, n: (200, {"Content-Type": "text/plain"}, ROBOTS.replace("0.2", str(DELAI)).encode()),
                        "/a": ok, "/b": ok, "/c": ok, "/interdit": ok,
                        "/limite": lambda c, n: (429, {"Retry-After": "1.5"}, b"trop")})
    yield s
    s.arreter()


def test_scrapy_applique_la_politique_m1(serveur, tmp_path):
    env = {**os.environ, "WOURI_BASE_URL": serveur.url, "WOURI_GROUPE": "G99", "VIGIE_COURRIEL": "test@example.org",
           "VIGIE_DOSSIER_DONNEES": str(tmp_path / "donnees"), "VIGIE_ETAPE": "collecte", "PYTHONPATH": str(RACINE)}
    r = subprocess.run([sys.executable, "-c", SPIDER, serveur.url], env=env, cwd=tmp_path, capture_output=True,
                       text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    chemins = serveur.chemins()
    assert chemins[0] == "/robots.txt"
    assert "/interdit" not in chemins                                        # jamais demandée
    assert {"/a", "/b", "/c", "/limite"} <= set(chemins)
    entetes = {k.lower(): v for k, v in serveur.entetes["/a"].items()}
    assert entetes["user-agent"] == "VigieWouri/1.0 (+G99; test@example.org)"

    instants = [(t, c) for t, _, c in serveur.recues]
    ecarts = [round(b[0] - a[0], 3) for a, b in zip(instants, instants[1:])]
    assert min(ecarts) >= DELAI - MARGE, ecarts                              # Crawl-delay du robots.txt
    t_429 = serveur.instants("/limite")[0]
    apres = [t for t, c in instants if t > t_429]
    assert apres and min(apres) - t_429 >= 1.5 - 0.05                        # Retry-After respecté, même en parallèle

    with Base(tmp_path / "donnees" / "vigie.db") as b:
        lignes = [(x["url"].rsplit("/", 1)[1], x["statut"], x["etape"]) for x in b.lire("SELECT * FROM requetes")]
    assert len(lignes) == len(chemins)                                       # une ligne par requête envoyée
    assert ("limite", 429, "collecte") in lignes and ("a", 200, "collecte") in lignes
