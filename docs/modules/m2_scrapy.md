# M2 : collecte des annonces (Scrapy)

`python -m vigie --etape collecte`. Code : `wouri_scraper/` et `vigie/scrapy_wouri/etape.py`. Tests : `test_spider.py`, `test_models.py`, `test_pipeline.py`, `test_m1_scrapy.py`. Présentation : Evra.

## Le parcours du spider

1. `/annonces/` : les liens des fiches, puis la page suivante (`a[rel=next]`). **La pagination s'arrête quand ce lien n'existe plus** : aucun nombre de pages n'est écrit dans le code.
2. Chaque fiche : titre, ISBN, partenaire, prix, état et description, lus d'abord dans le JSON-LD, sinon dans le HTML.
3. `/api/annonces/<id>/photos` : la suite de la galerie, celle que la page charge au défilement.
4. Les fiches des partenaires. Le filtre de doublons de Scrapy évite de visiter deux fois la même.

Toutes les tailles proposées par `srcset` sont enregistrées dans `photos(annonce, url, largeur)`. Chaque jeton rencontré va dans `controles`.

## Les pipelines

- **ValidationPipeline** : modèle Pydantic `AnnonceModel` (titre et partenaire non vides, ISBN à 10 ou 13 caractères, prix positif). Une annonce invalide est journalisée dans `rejets.log` et la table `rejets`, puis écartée.
- **SQLitePipeline** : écrit dans la base commune avec `db.enregistrer`, qui met à jour la ligne existante au lieu d'en créer une seconde. Deux exécutions le même jour ne créent aucun doublon.

## Le lien avec la mission 1

`PolitiqueM1Middleware` (priorité 950, juste avant l'envoi) impose à Scrapy les règles communes : robots.txt, User-Agent, Crawl-delay, pause après un 429 ou 503, journal dans `requetes`. `DOWNLOAD_DELAY` vaut 0, car celui de Scrapy varie entre 0,5 et 1,5 fois le délai demandé.

Scrapy est lancé dans un **sous-processus** : son moteur (Twisted) ne démarre qu'une fois par processus.

## Les résultats

160 annonces, 9 partenaires, 975 adresses de photos, 0 rejet, en 297 requêtes et 300 s. La somme des nombres d'annonces affichés par les 9 partenaires fait bien 160.

## À savoir expliquer

- Pourquoi le JSON-LD avant le HTML ? Il est structuré et change moins souvent que la mise en page.
- Les fonctions d'extraction sont **pures** (une réponse en entrée, un dictionnaire en sortie) : elles se testent sans le site, sur des pages enregistrées (`tests/fixtures/`).
