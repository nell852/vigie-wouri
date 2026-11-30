"""Pont entre le projet Scrapy et la base commune (vigie/base) :
connexion partagée + journal de toutes les requêtes dans la table `requetes`."""
import logging
import os
import sys
from pathlib import Path

# racine du dépôt : ce fichier est dans vigie-wouri/wouri_scraper/wouri_scraper/
RACINE = Path(__file__).resolve().parents[2]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from vigie.base.db import Base  # noqa: E402

log = logging.getLogger(__name__)
_bases: dict[str, Base] = {}


def obtenir_base(chemin=None) -> Base:
    chemin = str(chemin or RACINE / "donnees" / "vigie.db")
    if chemin not in _bases:
        b = Base(chemin)
        exe = os.getenv("VIGIE_EXECUTION")          # fixé par l'orchestrateur (mission 6)
        if exe and exe.isdigit():
            b.execution = int(exe)
        _bases[chemin] = b
    return _bases[chemin]


def fermer_base(chemin=None) -> None:
    b = _bases.pop(str(chemin or RACINE / "donnees" / "vigie.db"), None)
    if b:
        b.fermer()


class JournalRequetesMiddleware:
    """Écrit une ligne dans `requetes` pour chaque réponse reçue (robots.txt et 429 compris)."""

    def __init__(self, chemin):
        self.chemin = chemin

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler.settings.get("DB_PATH"))

    def process_response(self, request, response, spider=None):
        try:
            obtenir_base(self.chemin).journaliser_requete(
                "wouri", response.url, response.status, len(response.body),
                int(request.meta.get("download_latency", 0) * 1000),
                methode=request.method)
        except Exception as e:                       # ne jamais bloquer le crawl pour un journal
            log.warning("Journal des requêtes : %s", e)
        return response

    def process_exception(self, request, exception, spider=None):
        try:
            obtenir_base(self.chemin).journaliser_requete(
                "wouri", request.url, None, 0, 0, methode=request.method,
                erreur=type(exception).__name__)
        except Exception as e:
            log.warning("Journal des requêtes : %s", e)
        return None