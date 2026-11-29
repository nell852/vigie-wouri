"""Client HTTP synchrone (requests) qui applique la Politique à chaque requête.

    from vigie.collecte import Client
    with Client() as c:
        r = c.get("/annonces/?page=2")                 # chemin relatif = site Wouri
        r = c.get("https://commons.wikimedia.org/w/api.php", params={...})
        c.post("/espace/connexion", data={...})        # la session garde les cookies

Les redirections sont suivies à la main : chaque saut est vérifié dans le robots.txt, espacé
et journalisé comme une requête à part entière.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict
from urllib.parse import urljoin

import requests

from vigie.collecte import regles
from vigie.collecte.politique import AccesInterdit, Politique

SAUTS_MAX = 5


class Client:
    def __init__(self, config=None, base=None, politique: Politique | None = None,
                 essais_max: int = regles.ESSAIS_MAX, timeout=(10, 60)):
        if config is None:
            from vigie.config import charger_config
            config = charger_config()
        if base is None and politique is None:
            from vigie.base import db
            base = db.base()
        self.config = config
        self.politique = politique or Politique.partagee(config, base)
        self.essais_max = essais_max
        self.timeout = timeout
        self.session = requests.Session()
        self._semaphores = defaultdict(
            lambda: None,
            {s: threading.BoundedSemaphore(n) for s, n in regles.LIMITES_SIMULTANEES.items()})

    # ------------------------------------------------------------------ API publique
    def url(self, url_ou_chemin: str) -> str:
        return url_ou_chemin if "://" in url_ou_chemin else self.config.base_url + url_ou_chemin

    def get(self, url_ou_chemin: str, **kw) -> requests.Response:
        return self.requete("GET", url_ou_chemin, **kw)

    def post(self, url_ou_chemin: str, **kw) -> requests.Response:
        return self.requete("POST", url_ou_chemin, **kw)

    def requete(self, methode: str, url_ou_chemin: str, *, params=None, data=None, json=None,
                headers: dict | None = None, stream: bool = False) -> requests.Response:
        url = self.url(url_ou_chemin)
        for _ in range(SAUTS_MAX + 1):
            r = self._envoyer(methode, url, params=params, data=data, json=json, headers=headers, stream=stream)
            if not r.is_redirect:
                return r
            url = urljoin(url, r.headers["Location"])
            params = None                                   # déjà inclus dans Location
            if r.status_code in (301, 302, 303) and methode == "POST":
                methode, data, json = "GET", None, None
        raise requests.TooManyRedirects(f"Plus de {SAUTS_MAX} redirections depuis {url_ou_chemin}")

    # ------------------------------------------------------------------ envoi d'une requête
    def _envoyer(self, methode, url, *, params, data, json, headers, stream) -> requests.Response:
        p = self.politique
        p.verifier(url)                                     # AccesInterdit : jamais envoyée
        source = p.source(url)
        entetes = {"User-Agent": p.user_agent(source), **(headers or {})}
        semaphore = self._semaphores[source]
        for essai in range(1, self.essais_max + 1):
            if semaphore:
                semaphore.acquire()
            try:
                time.sleep(p.reserver(source))
                debut = time.perf_counter()
                try:
                    r = self.session.request(methode, url, params=params, data=data, json=json, headers=entetes,
                                             timeout=self.timeout, stream=stream, allow_redirects=False)
                except (requests.ConnectionError, requests.Timeout) as e:
                    p.noter(source, url, None, 0, int((time.perf_counter() - debut) * 1000), methode, erreur=str(e))
                    if essai == self.essais_max:
                        raise
                    p.penaliser(source, regles.attente_apres_refus(None, None, essai))
                    continue
                duree = int((time.perf_counter() - debut) * 1000)
            finally:
                if semaphore:
                    semaphore.release()
            corps = None if stream else r.content
            octets = len(corps) if corps is not None else int(r.headers.get("Content-Length") or 0)
            p.noter(source, r.url, r.status_code, octets, duree, methode,
                    type_contenu=r.headers.get("Content-Type", ""), corps=corps)
            if r.status_code in regles.STATUTS_A_REESSAYER:
                p.penaliser(source, regles.attente_apres_refus(r.status_code, r.headers.get("Retry-After"), essai))
                if essai < self.essais_max:
                    r.close()
                    continue
            return r
        return r

    # ------------------------------------------------------------------ cycle de vie
    def fermer(self) -> None:
        self.session.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, *exc) -> None:
        self.fermer()


ClientWouri = Client   # nom utilisé dans ORGANISATION.md
__all__ = ["Client", "ClientWouri", "AccesInterdit"]
