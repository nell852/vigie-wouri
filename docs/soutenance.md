# Soutenance : procédure du jour J

L'enseignant donne **un nouveau code de groupe** et **un nouveau secret**. Il faut relancer le site avec ces valeurs, puis la Vigie sur une base vide. Les jetons de contrôle collectés seront vérifiés.

Machine de soutenance : celle de Nell. Le site y tourne sur le port **8009**, car le port 8000 est occupé par un autre conteneur Docker. Exemple ci-dessous avec le code `G42` et le secret `s3cr3t` : remplacer par les vraies valeurs.

## 0. Préparer la machine

- **Brancher le PC et couper la mise en veille** (Paramètres, Système, Alimentation : « Jamais » pour l'écran et la veille) : en veille, la collecte s'arrête.
- Fermer les programmes lourds ; garder Ollama ouvert seulement si la partie optionnelle est montrée.

## 1. Relancer le site avec le nouveau code et le nouveau secret (PowerShell)

Dans le terminal où tourne le site : **Ctrl+C** pour l'arrêter. Puis, dans le dossier `wouri_marketplace` :

```powershell
$env:WOURI_GROUPE = "G42"
$env:WOURI_SECRET = "s3cr3t"
$env:WOURI_PORT   = "8009"
python serveur.py
```

Le site affiche qu'il tourne pour le groupe G42. Les variables d'environnement l'emportent sur `groupe.env`, qu'il est donc inutile de modifier.

Vérification dans le navigateur : http://127.0.0.1:8009. Avec `Ctrl+U`, la balise `<meta name="wouri-controle" … data-groupe="G42">` doit apparaître.

## 2. Mettre la Vigie à jour (dans `vigie-wouri`, autre terminal)

Dans `.env` (VS Code), modifier **une seule ligne** :

```
WOURI_GROUPE=G42
```

Elle sert au User-Agent (`VigieWouri/1.0 (+G42; …)`) et à l'identifiant de l'espace partenaire. `WOURI_BASE_URL=http://127.0.0.1:8009` ne change pas.

## 3. Lancer la Vigie sur une base vide

```powershell
python -m vigie --base-vide
```

- Durée : environ 26 min (collecte 5 min, captures 14 min, téléchargements 6 min, OCR 30 s), sans la vision.
- Le **bilan** final affiche, pour chaque étape, le statut, la durée, les fichiers et les requêtes.
- La partie optionnelle (vision, environ 45 min pour 160 captures) peut être sautée : `python -m vigie --base-vide --sauf vision`.
- Si une étape échoue, les suivantes continuent quand même. On la relance seule après correction : `python -m vigie --etape <nom>`.

## 4. Montrer les résultats

| Quoi | Commande ou fichier |
|---|---|
| Rapport de l'exécution | `donnees/rapports/rapport-dernier.html` |
| Jetons collectés par source | `python -c "import sqlite3; c=sqlite3.connect('donnees/vigie.db'); print(c.execute('select source, count(*) from controles group by source').fetchall())"` |
| Mesures ASI (durées, fichiers, 304) | `python -m vigie.exploitation.mesures` |
| Tests automatisés (sans le site) | `pytest` |
| Journal de l'exécution | `journaux/vigie.log` |
| Liste des étapes et responsables | `python -m vigie --liste` |

## 5. Répéter avant la soutenance

`outils/repetition.py` simule toute l'épreuve **sans toucher au site ni aux données du groupe**. Il lance une seconde instance du site sur un autre port, avec un code et un secret inventés, puis la Vigie sur une base vide dans `repetitions/`, et affiche le bilan des jetons :

```powershell
python outils/repetition.py --groupe G42 --secret essai-1 --sauf vision
```

## 6. Questions individuelles : où réviser

| Partie | Responsable | Fiche |
|---|---|---|
| M1 : collecte responsable, navigateur | Nell | `docs/modules/m1_collecte.md` |
| M2 : collecte Scrapy | Evra | (fiche d'Evra) |
| M3 : captures, espace partenaire | Sammy | (fiche de Sammy) |
| M4 : téléchargeur, EXIF, empreintes | Nell | `docs/modules/m4_images.md` |
| M4 : Commons | Mylène | (fiche de Mylène) |
| M5 et volet IA | Sammy | (fiche de Sammy) |
| M6 : orchestrateur, rapport | Nell | `docs/modules/m6_orchestrateur.md` |
| Volet cyber | Mylène | (fiche de Mylène) |
| Volet ASI | Nell | `docs/modules/asi_exploitation.md`, `deploy/LISEZMOI.md` |
| Partie optionnelle | Evra | (fiche d'Evra) |

Chacun doit savoir : lancer toute la Vigie, lancer une seule étape, lancer `pytest`, et retrouver les réglages de sa partie (constantes en haut de ses modules) pour une modification en direct.
