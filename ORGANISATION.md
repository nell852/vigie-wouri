# Vigie Wouri Marketplace : organisation du groupe

Soutenance **demain**. Ce document fixe qui fait quoi, comment on travaille avec Git et comment on mesure la participation de chacun. À lire en entier avant de commencer (5 min).

## 1. Ce que le prof évalue, et ce que ça implique pour nous

| Règle de l'énoncé | Conséquence pour notre organisation |
|---|---|
| « La répartition des commits entre les membres est prise en compte. » | Chacun commite **son propre code, sous son nom**, souvent, en petits commits. |
| « Chaque membre est interrogé sur une partie choisie par l'enseignant », avec une modification de code en direct. | Chacun maîtrise sa partie, **sait expliquer celle d'un autre** (séance d'échange avant la soutenance) et sait lancer toute la Vigie. |
| « Nouveau code de groupe et nouveau secret, Vigie relancée sur une base vide. » | Rien n'est écrit en dur. On fait **deux répétitions générales** avant la soutenance. |
| « Un résultat non reproductible n'est pas retenu. » | Tout résultat de `resultats.md` doit sortir d'une commande. |
| « La Vigie n'importe ni ne lit les fichiers du site. » | Le dossier du site reste **hors du dépôt**. Seuls HTTP et Playwright sont autorisés. |
| Usage du code d'un autre groupe = éliminatoire | Aucun copier-coller venant d'un autre groupe. |

## 2. Répartition des responsabilités

Chaque tâche a un nombre de **points** qui estime sa charge. Chaque membre a environ 20 points. Ce barème, fixé **avant** de commencer, sert de base au suivi de la participation.

### A : Nell, chef de groupe : socle commun, intégration, exploitation (volet ASI)

| # | Tâche | Pts |
|---|---|---|
| A1 | **M1, module de collecte responsable** : User-Agent Wouri et Commons, robots.txt et Crawl-delay, limites de requêtes simultanées par source (≤ 3 pour Commons), Retry-After ou 5 s minimum, `.env`, table `requetes` | 5 |
| A2 | **Schéma SQLite commun** et couche `db` (insertions sans doublon) : le contrat de tout le groupe | 3 |
| A3 | Tests M1 : une adresse interdite n'est jamais demandée, une réponse 429 retarde la requête suivante | 2 |
| A4 | **M6, orchestrateur** : une seule commande, étapes isolées, échec journalisé sans arrêt, 2ᵉ exécution le même jour sans doublon | 3 |
| A5 | **Volet ASI** : nombre et taille des fichiers, durée des étapes, purge (captures de plus de 30 jours et annonces retirées), timer systemd ou cron, logrotate, sauvegarde quotidienne, alerte en cas d'échec (reprise du TP1) | 4 |
| A6 | README, `.env.example`, assemblage de `resultats.md` et du journal de bord | 2 |
| — | Tableau de bord de participation (hors barème, sert au groupe) | — |

### B : Evra : collecte Scrapy et partie optionnelle (vision)

| # | Tâche | Pts |
|---|---|---|
| B1 | **M2, projet Scrapy** : pagination de la place de marché, fiches d'annonces, pages partenaires | 4 |
| B2 | Branchement de Scrapy sur les règles M1 (middleware : User-Agent, robots, Retry-After, table `requetes`), en binôme avec A | 2 |
| B3 | Modèles Pydantic, rejets journalisés, pipelines SQLite (annonces, partenaires, date de collecte) | 3 |
| B4 | Table `photos(annonce, url, largeur)` depuis tous les `srcset`, table `controles(chemin, jeton, jour, source)` | 2 |
| B5 | Pages HTML enregistrées dans `tests/fixtures` et tests Scrapy hors ligne | 2 |
| B6 | **Partie optionnelle** : Ollama, schéma JSON imposé, validation Pydantic, tableau comparatif modèle / OCR, annonces avec texte piège et test « le modèle seul ne change pas un statut ». Evra développe chez lui (petit modèle, ou réponses enregistrées pour les tests). La mesure officielle est faite sur la machine de soutenance (celle de Nell) : adresse d'Ollama lue dans `.env` (`OLLAMA_URL`). | 5 |

### C : Sammy : rendu, captures, lecture des prix et volet IA

| # | Tâche | Pts |
|---|---|---|
| C1 | **M3, captures Playwright** : défilement de la galerie, attente de fin de rendu, fenêtre et facteur d'échelle fixes, capture du bloc de l'annonce, table `captures`, photos découvertes ajoutées à `photos` | 4 |
| C2 | Espace partenaire : connexion, puis rejeu de l'API interne avec un client HTTP, statistiques en base | 2 |
| C3 | **M5, OCR Tesseract** du prix et du jeton visuel, table `verifications`, annonces suspectes pour écart de prix et photos presque identiques (empreinte perceptuelle de D) | 4 |
| C4 | **Volet IA** : au moins 3 prétraitements testés, tableau des taux, meilleur prétraitement utilisé par la Vigie | 3 |
| C5 | Volet IA : matrice de confusion (suspecte ou conforme), précision et rappel | 2 |
| C6 | **Rapport d'exécution** HTML : nombres, annonces signalées avec capture, photos avec GPS, crédits Commons, erreurs | 3 |

### D : Mylène : images, Commons et volet cybersécurité

| # | Tâche | Pts |
|---|---|---|
| D1 | **M4, téléchargeur asynchrone** avec asyncio et httpx2 (via M1) : reprise après erreur, If-None-Match, contrôle du type et de la taille, écriture par blocs | 4 |
| D2 | Empreintes SHA-256 et perceptuelle, EXIF (appareil, date, GPS) enregistrées en base | 3 |
| D3 | **Commons** : API sur les catégories des 3 villes avec continuation, miniatures ≤ 800 px, filtre des licences (PD, CC0, CC BY, CC BY-SA), mention de crédit générée | 4 |
| D4 | **Volet cyber, images** : liste des photos avec GPS (annonce, partenaire, latitude, longitude, appareil), script qui retire toutes les métadonnées, test « plus aucune EXIF » | 2 |
| D5 | **Volet cyber, robot du 14 novembre** : IP et User-Agent, nombre de requêtes, débit maximal par minute, part d'images, nombre d'adresses interdites demandées, script de détection (le robot et aucun humain) | 3 |
| D6 | Mesures ASI côté images : nombre de réponses 304 et volume économisé à la 2ᵉ exécution, miniatures pour le rapport | 2 |

### Tous : jeu de référence (2 pts chacun)

`donnees/reference.csv` : **10 annonces relevées à la main par membre, 40 au total** (le minimum demandé est 30). Colonnes : `annonce,prix_affiche,suspecte,releve_par,remarque`. Chacun commite ses propres lignes.

## 3. Le contrat commun (publié par A dans les 2 premières heures)

Pour que les quatre avancent en parallèle, tout le monde s'appuie sur la même interface. **On ne la modifie pas sans prévenir le groupe.**

```python
from vigie.config import charger_config          # lit .env : WOURI_BASE_URL, WOURI_GROUPE, WOURI_COURRIEL, COMMONS_CONTACT…
from vigie.collecte import ClientWouri, ClientAsync
from vigie.base import db

cfg = charger_config()
wouri = ClientWouri(cfg)                  # synchrone : robots, Crawl-delay, Retry-After, journal des requêtes
r = wouri.get("/annonces?page=2")         # lève AccesInterdit si le robots.txt l'interdit

async with ClientAsync(cfg) as client:    # httpx2, requêtes simultanées bornées par source (Commons ≤ 3)
    r = await client.get(url, source="commons", headers={"If-None-Match": etag})

db.enregistrer("photos", {"annonce": "A12", "url": u, "largeur": 400})   # insertion ou mise à jour, sans doublon
```

**Tables** (`vigie/base/schema.sql`) : `requetes`, `annonces`, `partenaires`, `photos`, `controles`, `captures`, `stats_partenaire`, `images`, `exif`, `commons`, `verifications`, `doublons`, `rejets`, `executions`, `etapes`, `vision`. Chaque table a une **clé d'unicité**, et c'est elle qui empêche les doublons lors d'une 2ᵉ exécution.

**Avant que M1 soit prêt**, B, C et D ne restent pas bloqués. Ils explorent le site avec les DevTools, enregistrent des pages et des images dans `tests/fixtures/`, écrivent leurs modèles et leurs fonctions d'analyse (sans réseau) et les testent sur ces fichiers.

## 4. Organisation du dépôt

```
vigie-wouri/
├── vigie/
│   ├── config.py               A
│   ├── collecte/               A   (M1)
│   ├── base/                   A   (schéma + db)
│   ├── scrapy_wouri/           B   (M2)
│   ├── rendu/                  C   (M3 : captures, espace partenaire)
│   ├── lecture/                C   (M5 + volet IA)
│   ├── rapport/                C
│   ├── images/                 D   (M4 : téléchargeur, empreintes, EXIF)
│   ├── commons/                D
│   ├── securite/               D   (GPS, nettoyage EXIF, robot du 14 novembre)
│   ├── exploitation/           A   (purge, mesures, alerte)
│   ├── vision/                 B   (optionnel)
│   └── __main__.py             A   (orchestrateur : python -m vigie)
├── deploy/                     A   (systemd, cron, logrotate, sauvegarde)
├── tests/  +  tests/fixtures/  chacun ses tests
├── donnees/reference.csv       tous
├── journal/<prenom>.md         chacun le sien (journal de bord)
├── resultats.md                chacun sa section
└── outils/suivi/               A   (tableau de bord de participation)
```

**Règle anti-conflit** : chacun ne modifie que **ses dossiers**. Les fichiers partagés (`schema.sql`, `config.py`, `requirements.txt`, `__main__.py`) passent par A. On peut proposer une modification dans sa pull request, en le signalant sur le groupe.

## 5. Règles Git (obligatoires)

0. **Après le clonage, activer les garde-fous** (une seule fois) : `git config core.hooksPath .githooks`. Ils refusent un commit ou un push sur `main` et un `.env` ajouté par erreur.
1. **Identité Git = compte GitHub.** Sans ça, tes commits ne te sont pas attribués et ta participation affiche 0 :
   ```
   git config --global user.name  "Prénom Nom"
   git config --global user.email "adresse-de-ton-compte-github"
   ```
   Après ton premier push, vérifie que ton avatar apparaît bien sur le commit dans GitHub.
2. **On ne pousse jamais sur `main`.** Une branche par tâche, nommée `<lettre>/<sujet>` (ex. `b/pagination`, `d/commons`).
3. **Petits commits fréquents**, un par étape qui fonctionne. Le message est préfixé par le numéro de mission ou le volet : `m2: suit la pagination`, `cyber: débit maximal par minute du robot`. Préfixes : `m1`…`m6`, `ia`, `cyber`, `asi`, `opt`, `tests`, `docs`.
4. **Une pull request dès qu'un morceau marche** (2 à 3 h de travail maximum), avec `Closes #<numéro de l'issue>`.
5. **Nell est le seul à valider et fusionner les pull requests**, à chaque point d'avancement (toutes les 2 h) au minimum. Personne ne fusionne sa propre PR. Ainsi, aucun membre indisponible ne retarde les autres.
6. **Fusion avec « Create a merge commit »**, jamais « Squash ». Le squash écrase tous les commits de la PR en un seul.
7. Avant de pousser : `git pull --rebase origin main`, puis `pytest` doit passer.
8. Travail à deux sur un même code : ajouter à la fin du message de commit `Co-authored-by: Prénom Nom <adresse>`.
9. **Jamais dans Git** : `.env`, `groupe.env`, images, captures, `__pycache__`. La base SQLite finale est ajoutée **à la fin seulement**, dans `livrables/`.

Note : sur un dépôt privé gratuit, GitHub ne bloque pas les push directs sur `main`. La règle repose donc sur nous, et le tableau de suivi signale tout push direct.

## 6. Coordination (par écrit)

**Point d'avancement toutes les 2 h** sur le groupe, au même format pour tous :

```
[B] 23h00  ✅ pagination OK (PR #4)  🔄 pipelines SQLite  🚧 bloqué : rien  ⏭ prochaine PR vers 00h30
```

- Un blocage de plus de 30 min se signale tout de suite avec 🚧, sans attendre le prochain point.
- Les issues GitHub sont la liste officielle des tâches : 1 issue par ligne des tableaux, avec son étiquette (`m1`…`m6`, `ia`, `cyber`, `asi`, `opt`), ses points et la personne assignée.
- Le **journal de bord** est dans `journal/<prenom>.md` : chacun note la date, l'heure, ce qu'il a fait et le numéro de PR, et le commite lui-même. A assemble le tout en un seul journal à la fin.

## 7. Planning jusqu'à la soutenance (T0 = maintenant)

| Quand | Qui | Quoi |
|---|---|---|
| T0 → T0+45 min | A | Crée le dépôt, invite B, C et D, pousse le squelette (arborescence, ce document, `.gitignore`, `.env.example`, `requirements.txt`), crée les issues. |
| T0 → T0+45 min | B, C, D | Acceptent l'invitation, clonent, configurent l'identité Git, installent les dépendances, **lancent le site chez eux** avec notre code de groupe (mêmes données pour tous). |
| → T0+2 h 30 | A | M1 et schéma fusionnés dans `main` (**jalon critique**). |
| → T0+2 h 30 | B, C, D | Exploration, fixtures, modèles, fonctions d'analyse, tests hors ligne. |
| → T0+6 h | tous | Missions branchées sur M1, pull requests validées et fusionnées par Nell. |
| **T0+6 h** | A | **Intégration n° 1** : chaîne complète sur la machine de soutenance, liste des problèmes. |
| Nuit / matin | tous | Volets IA, cyber et ASI, partie optionnelle, rapport, `reference.csv`. |
| **Soutenance − 4 h** | tous | **Gel du code** : seulement des corrections. Plus aucune nouvelle fonctionnalité. |
| Soutenance − 3 h | tous | **Répétition générale ×2** : nouveau code de groupe (ex. G99) et nouveau secret, base vide, `python -m vigie`, vérification des jetons. |
| Soutenance − 1 h 30 | tous | **Échange d'explications** : chacun explique sa partie au suivant (Evra → Nell, Sammy → Evra, Mylène → Sammy, Nell → Mylène). |
| Soutenance − 1 h | A | Base finale, rapport, `resultats.md` et journal de bord assemblés, dernier commit. |

Dormez quelques heures. Une démonstration ratée par fatigue coûte plus cher que la partie optionnelle.

## 8. Préparation aux questions individuelles

Chaque membre doit savoir :

1. lancer la Vigie entière (`python -m vigie`) et **une seule étape** (`python -m vigie --etape captures`) ;
2. expliquer M1, que tout le monde utilise : robots.txt, Crawl-delay, Retry-After, table `requetes` ;
3. expliquer **sa partie en détail** et **la partie qu'on lui a expliquée** lors de la séance d'échange (Evra → Nell, Sammy → Evra, Mylène → Sammy, Nell → Mylène : chacun explique sa partie au suivant) ;
4. retrouver vite ses paramètres modifiables (constantes regroupées en haut de chaque module), pour réussir la modification en direct ;
5. lancer `pytest` et lire un échec.

Chacun écrit une fiche de 10 lignes par module dans `docs/modules/<module>.md` : ce que fait le module, comment le lancer, les pièges.

## 9. Mesure de la participation

Le tableau de bord (`outils/suivi/`, page locale qui se met à jour toutes les 60 s) lit l'historique GitHub. Lancement : `python -m outils.suivi`, puis ouvrir http://127.0.0.1:8765 (il faut être connecté avec `gh auth login`). Il affiche **pour chaque membre** :

| Indicateur | Rôle |
|---|---|
| **Points livrés / points attribués** | **Indicateur principal** : une tâche compte comme livrée quand sa PR est fusionnée et son issue fermée. |
| Commits (nombre, répartition dans le temps) | Ce que regarde le prof. |
| Pull requests ouvertes et fusionnées | Contributions intégrées. |
| Lignes ajoutées ou supprimées | Indicatif seulement : un volume de lignes ne mesure pas la valeur. |
| Lignes de `reference.csv`, entrées du journal | Travail hors code. |
| Push directs sur `main` | Respect des règles. |

L'indicateur principal repose sur un **barème fixé à l'avance et accepté par tous** (section 2), et non sur une appréciation après coup.

**Membre indisponible.** Si un membre ne livre pas ses tâches, le chef les réattribue : l'étiquette de l'issue change de prénom, et les points suivent la tâche. Le travail repris est commité **sous le nom de celui qui le fait réellement, jamais sous le nom du membre absent**, et le journal de bord de celui qui reprend le mentionne (« reprise de #22 »). Le tableau de suivi reflète ainsi la participation réelle de chacun.
