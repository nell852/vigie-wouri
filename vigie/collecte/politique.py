"""Politique de collecte : l'unique endroit où vivent les règles de politesse de la Vigie.

Elle ne dépend d'aucune bibliothèque HTTP : le client synchrone (requests), le client asynchrone
(httpx2) et le middleware Scrapy l'appellent tous de la même façon :

    politique.verifier(url)                 # avant : robots.txt (lève AccesInterdit)
    politique.attendre(source)              # avant : créneau d'envoi (Crawl-delay, pénalités)
    await politique.attendre_async(source)  #         idem, sans bloquer la boucle asyncio
    ... envoi de la requête ...
    politique.noter(source, url, statut, octets, duree_ms, ...)   # après : journal + jetons
    politique.penaliser(source, secondes)   # après un 429/503 : retarde la requête suivante
"""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections import Counter, defaultdict
from typing import Callable
from urllib.robotparser import RobotFileParser

import requests

from vigie.collecte import regles
from vigie.collecte.jetons import jeton_reponse

log = logging.getLogger("vigie.collecte")


class AccesInterdit(Exception):
    """L'adresse est interdite par le robots.txt : elle n'est jamais demandée."""


class ErreurRobots(RuntimeError):
    """Le robots.txt n'a pas pu être lu : par prudence, on ne collecte pas."""


class AttenteTropLongue(RuntimeError):
    """Le serveur demande d'attendre plus que regles.ATTENTE_MAX."""


class Politique:
    def __init__(self, config, base=None, horloge: Callable[[], float] = time.monotonic):
        self.config = config
        self.base = base                       # vigie.base.Base, ou None (pas de journal en base)
        self.horloge = horloge
        self._verrou = threading.Lock()
        self._verrou_robots = threading.Lock()
        self._prochain: dict[str, float] = defaultdict(float)   # instant du prochain envoi autorisé
        self._pause: dict[str, float] = defaultdict(float)      # fin de la pause imposée par un 429/503
        self._dernier: dict[str, float] = defaultdict(lambda: float("-inf"))   # instant du dernier envoi réel
        self.delais = {"wouri": regles.DELAI_WOURI_PAR_DEFAUT, **regles.DELAIS_MIN}
        self._robots: RobotFileParser | None = None
        self.compteurs: Counter = Counter()    # requetes, refus_robots, reessais, 304...

    @classmethod
    def partagee(cls, config, base=None) -> "Politique":
        """Une seule politique par base : tous les clients d'une exécution (requests, httpx2, Scrapy)
        partagent le même robots.txt, le même rythme et les mêmes pénalités."""
        if base is None:
            return cls(config)
        p = getattr(base, "politique", None)
        if p is None or p.config != config:
            p = cls(config, base)
            base.politique = p
        return p

    # ------------------------------------------------------------------ identité
    def source(self, url: str) -> str:
        return regles.source_de(url, self.config.base_url)

    def user_agent(self, source: str) -> str:
        return self.config.user_agent_commons if source == "commons" else self.config.user_agent_wouri

    # ------------------------------------------------------------------ robots.txt (site Wouri)
    def assurer_robots(self) -> None:
        """Lit le robots.txt de Wouri une seule fois, avant toute autre requête vers le site."""
        if self._robots is not None:
            return
        with self._verrou_robots:
            if self._robots is not None:
                return
            url = self.config.base_url + "/robots.txt"
            debut = time.perf_counter()
            try:
                r = requests.get(url, headers={"User-Agent": self.config.user_agent_wouri}, timeout=(10, 30))
            except requests.RequestException as e:
                self.noter("wouri", url, None, 0, int((time.perf_counter() - debut) * 1000), erreur=str(e))
                raise ErreurRobots(f"robots.txt illisible ({e}) : collecte du site annulée par prudence") from e
            self.noter("wouri", url, r.status_code, len(r.content), int((time.perf_counter() - debut) * 1000))
            self.charger_robots(r.text if r.status_code == 200 else "", r.status_code)

    def charger_robots(self, texte: str, statut: int = 200) -> None:
        """Interprète le robots.txt (RFC 9309) : 4xx = tout est permis, 5xx = rien n'est permis."""
        if statut >= 500:
            raise ErreurRobots(f"robots.txt en erreur {statut} : collecte du site annulée par prudence")
        rp = RobotFileParser()
        rp.parse(texte.splitlines() if statut == 200 else [])
        delai = regles.crawl_delay(texte, self.config.user_agent_wouri) if statut == 200 else None
        self.delais["wouri"] = delai if delai is not None else regles.DELAI_WOURI_PAR_DEFAUT
        self._robots = rp
        with self._verrou:                      # le robots.txt compte comme une requête : on espace la suivante
            self._dernier["wouri"] = self.horloge()
            self._prochain["wouri"] = max(self._prochain["wouri"], self.horloge() + self.delais["wouri"])
        log.info("robots.txt lu : délai entre requêtes Wouri = %.2f s%s", self.delais["wouri"],
                 "" if delai is not None else " (pas de Crawl-delay, délai par défaut)")

    def verifier(self, url: str) -> None:
        """Lève AccesInterdit si le robots.txt de Wouri interdit l'adresse.

        Commons : son robots.txt interdit /w/ aux robots d'indexation, mais l'usage de l'API relève de
        la politique d'utilisation des API de Wikimedia (énoncé, § 3.2) : User-Agent, ≤ 3 requêtes
        simultanées, Retry-After. On ne l'applique donc qu'au site Wouri.
        """
        if self.source(url) != "wouri":
            return
        self.assurer_robots()
        if not self._robots.can_fetch(self.config.user_agent_wouri, url):
            self.compteurs["refus_robots"] += 1
            log.warning("robots.txt interdit %s : requête non envoyée", url)
            raise AccesInterdit(url)

    # ------------------------------------------------------------------ cadence
    def reserver(self, source: str) -> float:
        """Réserve le prochain créneau d'envoi pour la source ; renvoie l'attente (s) avant d'envoyer."""
        with self._verrou:
            maintenant = self.horloge()
            creneau = max(maintenant, self._prochain[source])
            self._prochain[source] = creneau + self.delais.get(source, 0.0)
            return creneau - maintenant

    def feu_vert(self, source: str) -> float:
        """Dernière vérification, juste avant l'envoi : 0 = partir maintenant, sinon attente restante (s).

        Le créneau réservé ne suffit pas : un 429/503 a pu arriver entre-temps, ou l'ordinateur se mettre en veille
        (au réveil, tous les créneaux sont dépassés et les requêtes partiraient d'un coup)."""
        with self._verrou:
            maintenant = self.horloge()
            attente = max(self._pause[source], self._dernier[source] + self.delais.get(source, 0.0)) - maintenant
            if attente > 0:
                return attente
            self._dernier[source] = maintenant
            return 0.0

    def attendre(self, source: str) -> None:
        """Attend son créneau, puis le feu vert."""
        time.sleep(self.reserver(source))
        while (reste := self.feu_vert(source)) > 0:
            time.sleep(reste)

    async def attendre_async(self, source: str) -> None:
        """Même règle que attendre(), sans bloquer la boucle asyncio."""
        await asyncio.sleep(self.reserver(source))
        while (reste := self.feu_vert(source)) > 0:
            await asyncio.sleep(reste)

    def penaliser(self, source: str, secondes: float) -> None:
        """Après un 429/503 : aucune requête de cette source avant `secondes`."""
        if secondes > regles.ATTENTE_MAX:
            raise AttenteTropLongue(f"{source} demande d'attendre {secondes:.0f} s (> {regles.ATTENTE_MAX:.0f} s)")
        with self._verrou:
            fin = self.horloge() + secondes
            self._pause[source] = max(self._pause[source], fin)
            self._prochain[source] = max(self._prochain[source], fin)
        self.compteurs["reessais"] += 1
        log.info("%s : pause de %.1f s avant la requête suivante", source, secondes)

    # ------------------------------------------------------------------ après la requête
    def noter(self, source: str, url: str, statut: int | None, octets: int, duree_ms: int,
              methode: str = "GET", erreur: str | None = None,
              type_contenu: str = "", corps: bytes | None = None) -> None:
        """Journalise la requête (table requetes) et enregistre le jeton de contrôle éventuel."""
        self.compteurs["requetes"] += 1
        if statut is not None:
            self.compteurs[f"statut_{statut}"] += 1
        if self.base is not None:
            self.base.journaliser_requete(source, url, statut, octets, duree_ms, methode, erreur)
            if corps and source == "wouri" and statut == 200:
                trouve = jeton_reponse(type_contenu, corps)
                if trouve:
                    self.base.enregistrer_jeton(regles.chemin_et_requete(url), trouve[0], trouve[1])
