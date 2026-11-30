# M1 : module de collecte responsable (Nell)

## En bref

Les requêtes de la Vigie, vers le site Wouri comme vers Wikimedia Commons, passent par ce module. Les règles de politesse sont écrites **à un seul endroit**, la classe `Politique`. Deux clients les appliquent : `Client`, synchrone (requests), et `ClientAsync`, asynchrone (httpx2). Le middleware Scrapy peut appeler la même `Politique`.

| Exigence de l'énoncé | Où c'est fait |
|---|---|
| User-Agent `VigieWouri/1.0 (+CODE_GROUPE; courriel)` vers Wouri | `Config.user_agent_wouri` |
| User-Agent conforme à la politique Wikimedia vers Commons | `Config.user_agent_commons` |
| robots.txt lu avant la 1re requête, adresses interdites refusées | `Politique.assurer_robots`, `Politique.verifier` (lève `AccesInterdit`, rien n'est envoyé) |
| Crawl-delay appliqué (décimales et `Request-rate` compris) | `regles.crawl_delay`, `Politique.reserver` |
| Requêtes simultanées bornées par source (≤ 3 Commons) | `regles.LIMITES_SIMULTANEES` + sémaphores des clients |
| Retry-After respecté, ≥ 5 s sans en-tête après 429/503 | `regles.attente_apres_refus`, `Politique.penaliser` |
| Identifiants dans `.env`, absent du dépôt | `vigie/config.py`, `.gitignore` |
| Table `requetes(source, url, statut, octets, duree_ms, date)` | `Politique.noter`, puis `Base.journaliser_requete` |
| Jetons de contrôle (HTML, JSON) | `jetons.py`, enregistrés automatiquement dans `controles` |

## Le trajet d'une requête

1. `verifier(url)` : si l'adresse est sur le site Wouri, le robots.txt est lu une seule fois. Une adresse interdite lève `AccesInterdit` **avant** tout envoi.
2. Sémaphore de la source : au plus 4 requêtes simultanées pour Wouri, 3 pour Commons.
3. `attendre(source)` : on attend son créneau, puis le **feu vert** (`feu_vert`), vérifié juste avant l'envoi : il refuse de partir pendant une pause 429/503, ou moins d'un Crawl-delay après l'envoi précédent. Sans lui, après une mise en veille de l'ordinateur, toutes les requêtes en attente partiraient d'un coup. Deux requêtes Wouri sont séparées d'au moins le Crawl-delay (1 s aujourd'hui).
4. Envoi, **sans suivre les redirections automatiquement**. Chaque saut est vérifié dans le robots.txt, espacé et journalisé.
5. `noter(...)` : une ligne dans `requetes`, et le jeton de contrôle s'il y en a un.
6. Réponse 429, 503 ou 5xx : `penaliser(source, attente)`. **Toute** la source est mise en pause (pas seulement cette URL), puis on réessaie, jusqu'à 4 essais.

Une seule `Politique` existe par base (`Politique.partagee`). Dans une même exécution, requests, httpx2 et Playwright partagent donc le même robots.txt, le même rythme et les mêmes pénalités. Scrapy applique les mêmes règles dans son propre processus (pont `scrapy_m1.py`).

## Utilisation par le groupe

```python
from vigie.collecte import Client, ClientAsync, AccesInterdit
from vigie.base import db

# Synchrone : pages, API de l'espace partenaire, journaux
with Client() as c:
    r = c.get("/annonces/?page=2")                 # chemin relatif = site Wouri
    c.post("/espace/connexion", data={...})        # la session garde les cookies

# Asynchrone : téléchargement d'images (Mylène)
async with ClientAsync() as c:
    async with c.stream(url, headers={"If-None-Match": etag}) as r:
        if r.status_code == 304: ...               # inchangée
        async for bloc in r.aiter_bytes(65536): ...

# Base commune
db.enregistrer("photos", {"annonce": "a0007", "url": u, "largeur": 800})   # sans doublon
db.enregistrer_jeton("/images/a/p6da217687f-1200.jpg", jeton, source="exif")
```

### Navigateur Playwright (Sammy, captures M3)

Chromium envoie ses propres requêtes (page, CSS, JavaScript, images, API de la galerie). Elles **ne passent
pas** par `Client`. `vigie/collecte/navigateur.py` les intercepte toutes et leur applique la même `Politique` :
robots.txt, site tiers bloqué, Crawl-delay, User-Agent, journal `requetes`, jetons, pause après un 429.
La fenêtre (1280 × 900) et l'échelle (1) sont fixes, donc les captures restent comparables d'un jour à l'autre.

```python
from vigie.collecte.navigateur import navigateur, aller, description
with navigateur(ctx.config, ctx.base) as page:
    aller(page, "/annonce/le-chant-du-mont-cameroun-a0001")    # réessaie en cas de 429/503
    # ... faire défiler la galerie, attendre la fin du rendu ...
    page.locator("article.annonce").screenshot(path=...)
    navigateur_utilise = description(page)                   # pour captures.navigateur
```

Intercepter les requêtes **désactive le cache HTTP** de Chromium. La Vigie garde donc en mémoire CSS, JavaScript
et polices : une seule requête chacun pour tout le parcours. Mesure sur le site G09 : environ 6 s par fiche
(page, API de la galerie et 2 à 3 images, au rythme de 1 requête par seconde).

### Scrapy (pont de M1 : `vigie/collecte/scrapy_m1.py`)

Scrapy a son propre moteur de téléchargement. Le middleware `PolitiqueM1Middleware` lui impose la `Politique` : robots.txt, User-Agent, Crawl-delay, pause après un 429/503, journal `requetes`. Dans `settings.py` :

```python
DOWNLOAD_DELAY = 0      # le rythme vient de M1 ; par défaut Scrapy varie son délai de 0,5 à 1,5 fois
DOWNLOADER_MIDDLEWARES = {
    "wouri_scraper.middlewares.RetryAfterMiddleware": 540,
    "vigie.collecte.scrapy_m1.PolitiqueM1Middleware": 950,
}
```

Scrapy tourne dans un autre processus : il applique les mêmes règles, avec son propre compteur de créneaux. Les étapes s'exécutant l'une après l'autre, le rythme reste respecté.

## Réglages modifiables (en haut de `vigie/collecte/regles.py`)

`LIMITES_SIMULTANEES`, `DELAI_WOURI_PAR_DEFAUT`, `DELAIS_MIN`, `STATUTS_A_REESSAYER`, `ESSAIS_MAX`, `ATTENTE_MIN_SANS_RETRY_AFTER`, `ATTENTE_MAX`.

## Tests (`tests/test_m1_collecte.py`, sans le site)

Les tests tournent sur un serveur HTTP local factice (`tests/serveur_factice.py`, réutilisable par tout le groupe) :

- `test_adresse_interdite_jamais_demandee` : `/interdit` et une redirection vers `/interdit` ne sont jamais demandées au serveur ;
- `test_429_retarde_la_requete_suivante` : après un 429 avec `Retry-After: 2`, la requête suivante part au moins 2 s plus tard ;
- Commons : 8 requêtes lancées en même temps, jamais plus de 3 simultanées côté serveur ;
- Crawl-delay, attente de 5 s minimum sans Retry-After, date HTTP dans Retry-After, journal `requetes`, jetons HTML et JSON, absence de doublon en base, `.env` ignoré par Git.

Commande : `pytest tests/test_m1_collecte.py -v`.

## Pièges

- **Wikimedia** : son robots.txt interdit `/w/` aux robots d'indexation, mais l'usage de l'API relève de sa politique d'utilisation des API (énoncé, § 3.2). Le robots.txt n'est donc appliqué qu'au site Wouri.
- **robots.txt en erreur 5xx** : par prudence (RFC 9309), on ne collecte rien. Une erreur 4xx signifie au contraire que tout est permis.
- **Port** : sur la machine de Nell, le port 8000 est occupé par un autre conteneur Docker. Le site tourne avec `WOURI_PORT=8009`, et `WOURI_BASE_URL` du `.env` suit ce port.
