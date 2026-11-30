# M6 : orchestrateur de la Vigie (Nell)

## Commandes

```bash
python -m vigie                      # toutes les étapes, dans l'ordre
python -m vigie --etape captures     # une seule étape (répétable)
python -m vigie --sauf vision        # tout sauf une étape
python -m vigie --base-vide          # soutenance : base et fichiers produits supprimés, puis exécution complète
python -m vigie --liste              # étapes, responsables, modules
```

Codes de sortie :

| Code | Signification |
|---|---|
| `0` | La collecte a réussi. D'autres étapes peuvent avoir échoué : voir le bilan. |
| `1` | Une étape indispensable (la collecte) a échoué : une alerte est levée. |
| `2` | Le `.env` est incomplet. |
| `3` | Une autre exécution est déjà en cours (verrou). |

## Ce que l'énoncé demande, et où c'est fait

| Exigence | Réalisation |
|---|---|
| Une seule commande enchaîne collecte, captures, téléchargements, lecture, rapport | `python -m vigie`, ordre fixé dans `orchestrateur.ETAPES` |
| Une étape en échec est journalisée et n'interrompt pas les suivantes | `executer_etape` : `try/except` autour de chaque étape. L'erreur et la trace complète vont dans `journaux/vigie.log` et la table `etapes`. |
| Une 2ᵉ exécution le même jour ne crée pas de doublons | `db.enregistrer` (upsert sur la clé d'unicité). Testé par `test_seconde_execution_meme_jour_sans_doublon`. |
| Tests sans le site | Étapes factices dans `tests/test_m6_orchestrateur.py` |
| Volet ASI : durée de chaque étape, nombre et taille des fichiers produits | Colonnes `duree_s`, `fichiers`, `octets` et `requetes` de la table `etapes`, mesurées pour chaque étape |

## Brancher son étape (contrat pour tout le groupe)

Chaque responsable crée **le module indiqué** et y écrit une fonction `executer(ctx)` :

| Étape | Module à créer | Responsable |
|---|---|---|
| collecte | `vigie/scrapy_wouri/etape.py` | Evra |
| captures | `vigie/rendu/captures.py` | Sammy |
| espace_partenaire | `vigie/rendu/espace_partenaire.py` | Sammy |
| telechargements | `vigie/images/etape.py` | Nell (repris) |
| commons | `vigie/commons/etape.py` | Nell (repris) |
| lecture | `vigie/lecture/etape.py` | Sammy |
| securite | `vigie/securite/etape.py` | Nell (repris) |
| vision | `vigie/vision/etape.py` | Evra |
| rapport | `vigie/rapport/etape.py` | Nell |
| purge, mesures | `vigie/exploitation/purge.py`, `mesures.py` | Nell |

```python
def executer(ctx) -> dict:
    """ctx.config, ctx.base, ctx.execution, ctx.jour, ctx.chemin(...), ctx.client()"""
    client = ctx.client()                          # client HTTP partagé (politique M1)
    r = client.get("/annonces/")
    ctx.base.enregistrer("annonces", {...})        # sans doublon
    image = ctx.chemin("images", "p123-800.jpg")   # donnees/images/p123-800.jpg
    return {"annonces": 152, "rejets": 3}          # résumé chiffré : bilan et rapport
```

- **Lever une exception** en cas de problème grave : l'orchestrateur la journalise et passe à l'étape suivante.
- **Ne jamais appeler `sys.exit()`** dans une étape.
- Tant que le module n'existe pas, l'étape apparaît « absente » dans le bilan. Ce n'est pas une erreur.
- Il est possible de tester son étape seule : `python -m vigie --etape lecture`.

### Scrapy (Evra)

Le moteur de Scrapy (son « reactor » Twisted) ne peut démarrer qu'**une fois par processus**. L'étape `collecte` lance donc Scrapy dans un **sous-processus**, en lui transmettant l'exécution en cours :

```python
import subprocess, sys
def executer(ctx):
    r = subprocess.run([sys.executable, "-m", "scrapy", "crawl", "marketplace"],
                       cwd=..., env=ctx.env_sous_processus(), check=True)
```

`ctx.env_sous_processus()` transmet `VIGIE_EXECUTION`, `VIGIE_ETAPE` et le dossier des données. Dans le sous-processus, `db.base()` ouvre la même base, et chaque requête est rattachée à l'étape `collecte`.

## Autres sécurités

- **Verrou** `donnees/.vigie.lock` : il empêche deux exécutions simultanées, par exemple le timer et un lancement manuel. Un verrou laissé par un processus mort est repris automatiquement. Sous Windows, l'existence du processus est testée sans `os.kill`, qui le **terminerait**.
- **`--base-vide`** supprime `vigie.db`, `images/`, `commons/`, `captures/`, `cache/`, `miniatures/`, `rapports/` et `mesures/`. Il **ne touche jamais `reference.csv`**.
- **Alerte** : si la collecte échoue, un message `CRITICAL` « ALERTE » est écrit, puis `vigie.exploitation.alerte.alerter()` est appelé (volet ASI). Le code de sortie vaut 1, ce qui permet à systemd de déclencher son `OnFailure`.

## Questions probables du prof

- *« Que se passe-t-il si les captures plantent ? »* L'erreur est écrite dans le journal et dans `etapes`, puis la lecture, la sécurité et le rapport s'exécutent quand même. Le rapport affiche l'erreur, et l'exécution est marquée « partiel ».
- *« Pourquoi pas de doublons ? »* Chaque table a une contrainte `UNIQUE`, et `enregistrer` fait `INSERT … ON CONFLICT DO UPDATE`.
- *« Modifiez l'ordre ou ajoutez une étape. »* Il suffit d'ajouter ou de déplacer une ligne de la liste `ETAPES` dans `vigie/orchestrateur.py`.
