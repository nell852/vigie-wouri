"""M1 : pont entre Scrapy et la Politique de collecte.

Scrapy a son propre moteur de téléchargement. Ce middleware lui impose les règles de la mission 1 :
robots.txt, User-Agent, Crawl-delay, pause après un 429/503 et journal dans la table requetes.

À déclarer dans settings.py :
    DOWNLOADER_MIDDLEWARES = {"vigie.collecte.scrapy_m1.PolitiqueM1Middleware": 950, ...}
    DOWNLOAD_DELAY = 0        # le rythme vient de M1 ; celui de Scrapy varie entre 0,5 et 1,5 fois le délai
950 = juste avant l'envoi : le middleware voit chaque requête réellement envoyée, nouveaux essais compris.
"""
from __future__ import annotations

import time

from scrapy.exceptions import IgnoreRequest

from vigie.collecte import regles
from vigie.collecte.politique import AccesInterdit, AttenteTropLongue, Politique


class PolitiqueM1Middleware:
    def __init__(self, politique: Politique | None = None):
        if politique is None:
            from vigie.base import db
            from vigie.config import charger_config
            politique = Politique.partagee(charger_config(), db.base())
        self.p = politique
        self.p.assurer_robots()                      # robots.txt lu avant la 1re requête

    async def process_request(self, request, spider=None):
        try:
            self.p.verifier(request.url)
        except AccesInterdit as e:
            raise IgnoreRequest(f"interdit par robots.txt : {request.url}") from e
        source = self.p.source(request.url)
        request.headers["User-Agent"] = self.p.user_agent(source)
        # Version asynchrone : un time.sleep bloquerait tout le moteur de Scrapy.
        await self.p.attendre_async(source)
        request.meta["vigie_debut"] = time.perf_counter()

    def process_response(self, request, response, spider=None):
        source = self.p.source(request.url)
        # Sans « corps » : le spider enregistre déjà les jetons de contrôle des pages.
        self.p.noter(source, response.url, response.status, len(response.body), self._duree(request), request.method)
        if response.status in (429, 503):
            retry_after = (response.headers.get("Retry-After") or b"").decode() or None
            essai = request.meta.get("retry_after_essais", 0) + 1
            try:
                self.p.penaliser(source, regles.attente_apres_refus(response.status, retry_after, essai))
            except AttenteTropLongue as e:
                raise IgnoreRequest(str(e)) from e
        return response

    def process_exception(self, request, exception, spider=None):
        if not isinstance(exception, IgnoreRequest):  # refusée avant l'envoi : ce n'est pas une requête
            self.p.noter(self.p.source(request.url), request.url, None, 0, self._duree(request),
                         request.method, erreur=repr(exception))

    @staticmethod
    def _duree(request) -> int:
        debut = request.meta.get("vigie_debut")
        return int((time.perf_counter() - debut) * 1000) if debut else 0
