"""Client HTTP asynchrone (asyncio + httpx2) qui applique la même Politique que le client synchrone.

    from vigie.collecte import ClientAsync
    async with ClientAsync() as c:
        r = await c.get(url)                                   # corps lu entièrement
        async with c.stream(url, headers={"If-None-Match": etag}) as r:   # corps lu par blocs
            if r.status_code == 200:
                async for bloc in r.aiter_bytes(65536):
                    fichier.write(bloc)

Le nombre de requêtes simultanées est borné par source (au plus 3 pour Commons).
"""
from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from typing import AsyncIterator
from urllib.parse import urljoin

import httpx2

from vigie.collecte import regles
from vigie.collecte.politique import Politique

SAUTS_MAX = 5
STATUTS_REDIRECTION = {301, 302, 303, 307, 308}      # 304 n'est PAS une redirection (httpx2 la range parmi elles)
ERREURS_TEMPORAIRES = (httpx2.TransportError,)
logging.getLogger("httpx2").setLevel(logging.WARNING)   # notre propre journal (table requetes) suffit


class ClientAsync:
    def __init__(self, config=None, base=None, politique: Politique | None = None,
                 essais_max: int = regles.ESSAIS_MAX, timeout: float = 60.0):
        if config is None:
            from vigie.config import charger_config
            config = charger_config()
        if base is None and politique is None:
            from vigie.base import db
            base = db.base()
        self.config = config
        self.politique = politique or Politique.partagee(config, base)
        self.essais_max = essais_max
        self._client = httpx2.AsyncClient(timeout=timeout, follow_redirects=False)
        self._semaphores = {s: asyncio.Semaphore(n) for s, n in regles.LIMITES_SIMULTANEES.items()}

    def url(self, url_ou_chemin: str) -> str:
        return url_ou_chemin if "://" in url_ou_chemin else self.config.base_url + url_ou_chemin

    # ------------------------------------------------------------------ API publique
    async def get(self, url_ou_chemin: str, *, params=None, headers: dict | None = None) -> httpx2.Response:
        """GET complet : la réponse est lue entièrement (pages, API, JSON)."""
        async with self.stream(url_ou_chemin, params=params, headers=headers) as r:
            await r.aread()
            return r

    @asynccontextmanager
    async def stream(self, url_ou_chemin: str, *, params=None,
                     headers: dict | None = None) -> AsyncIterator[httpx2.Response]:
        """GET en flux : le corps n'est pas chargé en mémoire, on le lit par blocs (aiter_bytes)."""
        url = self.url(url_ou_chemin)
        for _ in range(SAUTS_MAX + 1):
            r, source, debut = await self._ouvrir(url, params, headers)
            if not _redirection(r):
                break
            await r.aclose()
            url, params = urljoin(url, r.headers["Location"]), None
        else:
            raise httpx2.TooManyRedirects(f"Plus de {SAUTS_MAX} redirections depuis {url_ou_chemin}")
        try:
            yield r
        finally:
            await r.aclose()
            self._noter(source, r, debut)

    # ------------------------------------------------------------------ envoi avec reprise
    async def _ouvrir(self, url: str, params, headers):
        """Envoie la requête (sans lire le corps) en respectant robots, cadence, limites et Retry-After."""
        p = self.politique
        if p.source(url) == "wouri":
            await asyncio.to_thread(p.assurer_robots)
        p.verifier(url)                                       # AccesInterdit : jamais envoyée
        source = p.source(url)
        entetes = {"User-Agent": p.user_agent(source), **(headers or {})}
        for essai in range(1, self.essais_max + 1):
            async with self._semaphores[source]:
                await asyncio.sleep(p.reserver(source))
                debut = time.perf_counter()
                try:
                    requete = self._client.build_request("GET", url, params=params, headers=entetes)
                    r = await self._client.send(requete, stream=True)
                except ERREURS_TEMPORAIRES as e:
                    p.noter(source, url, None, 0, int((time.perf_counter() - debut) * 1000), erreur=repr(e))
                    if essai == self.essais_max:
                        raise
                    p.penaliser(source, regles.attente_apres_refus(None, None, essai))
                    continue
            if r.status_code in regles.STATUTS_A_REESSAYER:
                await r.aread()
                self._noter(source, r, debut)
                p.penaliser(source, regles.attente_apres_refus(r.status_code, r.headers.get("Retry-After"), essai))
                if essai < self.essais_max:
                    await r.aclose()
                    continue
            if _redirection(r):
                self._noter(source, r, debut)
            return r, source, debut
        return r, source, debut

    def _noter(self, source: str, r: httpx2.Response, debut: float) -> None:
        if getattr(r, "_vigie_note", False):          # une seule ligne de journal par réponse
            return
        r._vigie_note = True
        corps = r.content if _lu(r) else None          # lu par get() : on cherche le jeton de contrôle
        self.politique.noter(source, str(r.url), r.status_code, r.num_bytes_downloaded,
                             int((time.perf_counter() - debut) * 1000),
                             type_contenu=r.headers.get("Content-Type", ""), corps=corps)

    # ------------------------------------------------------------------ cycle de vie
    async def fermer(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "ClientAsync":
        return self

    async def __aexit__(self, *exc) -> None:
        await self.fermer()


def _redirection(r: httpx2.Response) -> bool:
    return r.status_code in STATUTS_REDIRECTION and "Location" in r.headers


def _lu(r: httpx2.Response) -> bool:
    """Vrai si le corps a été lu entièrement (r.content disponible)."""
    try:
        r.content
        return True
    except httpx2.ResponseNotRead:
        return False
