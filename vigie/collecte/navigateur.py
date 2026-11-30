"""M1 : navigateur piloté (Playwright) soumis aux mêmes règles que les clients HTTP.

Chaque requête émise par Chromium (page, feuille de style, script, images, API de la galerie) est
interceptée et passe par la Politique de collecte :
- adresse interdite par le robots.txt : requête bloquée, jamais envoyée ;
- source hors Wouri (site tiers) : bloquée ;
- créneau d'envoi (Crawl-delay) respecté, User-Agent de la Vigie ;
- requête journalisée dans la table requetes, jeton de contrôle HTML/JSON enregistré ;
- 429/503 : la source est mise en pause (Retry-After, 5 s minimum sans en-tête).

Fenêtre et facteur d'échelle fixes : les captures sont comparables d'un jour à l'autre (mission 3).

Attention : intercepter les requêtes désactive le cache HTTP de Chromium. Les ressources statiques
(CSS, JavaScript, polices) sont donc gardées en mémoire par la Vigie : une seule requête chacune.

    from vigie.collecte.navigateur import navigateur, aller
    with navigateur(ctx.config, ctx.base) as page:
        aller(page, "/annonce/le-chant-du-mont-cameroun-a0001")
        page.locator("article.annonce").screenshot(path=...)
"""
from __future__ import annotations

import logging
import time
from contextlib import contextmanager

from playwright.sync_api import sync_playwright

from vigie.collecte import regles
from vigie.collecte.politique import AccesInterdit, Politique

log = logging.getLogger("vigie.navigateur")

FENETRE = {"width": 1280, "height": 900}
ECHELLE = 1
TYPES_EN_CACHE = {"stylesheet", "script", "font"}


class Interception:
    """Gestionnaire de route : applique la politique à chaque requête du navigateur."""

    def __init__(self, politique: Politique):
        self.p = politique
        self.cache: dict[str, tuple[int, dict, bytes]] = {}
        self.bloquees: list[str] = []

    def __call__(self, route, request):
        url = request.url
        if not url.startswith(("http://", "https://")):
            return route.continue_()
        source = self.p.source(url)
        if source != "wouri":
            self.bloquees.append(url)
            log.info("Requête vers un site tiers bloquée : %s", url)
            return route.abort("blockedbyclient")
        try:
            self.p.verifier(url)
        except AccesInterdit:
            self.bloquees.append(url)
            return route.abort("blockedbyclient")
        if request.resource_type in TYPES_EN_CACHE and url in self.cache:
            statut, entetes, corps = self.cache[url]
            return route.fulfill(status=statut, headers=entetes, body=corps)

        time.sleep(self.p.reserver(source))
        debut = time.perf_counter()
        entetes = {**request.headers, "user-agent": self.p.user_agent(source)}
        try:
            reponse = route.fetch(headers=entetes, max_redirects=0)
        except Exception as e:                                      # noqa: BLE001 : erreur réseau
            self.p.noter(source, url, None, 0, int((time.perf_counter() - debut) * 1000),
                         request.method, erreur=str(e))
            return route.abort("failed")
        corps = reponse.body()
        type_contenu = reponse.headers.get("content-type", "")
        self.p.noter(source, url, reponse.status, len(corps), int((time.perf_counter() - debut) * 1000),
                     request.method, type_contenu=type_contenu, corps=corps)
        if reponse.status in regles.STATUTS_A_REESSAYER:
            self.p.penaliser(source, regles.attente_apres_refus(reponse.status, reponse.headers.get("retry-after"), 1))
        elif request.resource_type in TYPES_EN_CACHE and reponse.status == 200:
            self.cache[url] = (reponse.status, reponse.headers, corps)
        route.fulfill(response=reponse, body=corps)


@contextmanager
def navigateur(config=None, base=None, politique: Politique | None = None):
    """Ouvre Chromium (sans fenêtre) avec la politique de collecte ; produit une page prête à l'emploi."""
    if config is None:
        from vigie.config import charger_config
        config = charger_config()
    if base is None and politique is None:
        from vigie.base import db
        base = db.base()
    p = politique or Politique.partagee(config, base)
    p.assurer_robots()                                   # robots.txt lu avant la 1re requête du navigateur
    with sync_playwright() as pw:
        chromium = pw.chromium.launch()
        contexte = chromium.new_context(viewport=FENETRE, device_scale_factor=ECHELLE, locale="fr-FR",
                                        timezone_id="Africa/Douala", color_scheme="light",
                                        reduced_motion="reduce", user_agent=p.user_agent("wouri"))
        interception = Interception(p)
        contexte.route("**/*", interception)
        page = contexte.new_page()
        page.vigie_interception = interception
        try:
            yield page
        finally:
            contexte.close()
            chromium.close()


def aller(page, url_ou_chemin: str, essais: int = 3, attendre: str = "networkidle"):
    """Ouvre une page ; en cas de 429/503 sur le document, réessaie après la pause imposée."""
    p = page.vigie_interception.p
    url = url_ou_chemin if "://" in url_ou_chemin else p.config.base_url + url_ou_chemin
    for essai in range(1, essais + 1):
        reponse = page.goto(url, wait_until=attendre)
        if reponse is None or reponse.status not in regles.STATUTS_A_REESSAYER or essai == essais:
            return reponse
        log.info("%s : HTTP %s, nouvel essai", url, reponse.status)
    return reponse


def description(page) -> str:
    """Pour la colonne captures.navigateur : moteur, version, fenêtre et échelle (captures comparables)."""
    return f"chromium {page.context.browser.version}, {FENETRE['width']}x{FENETRE['height']} @{ECHELLE}x"
