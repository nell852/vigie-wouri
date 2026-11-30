# Vigie Wouri Marketplace (groupe G09)

Plateforme qui collecte chaque jour les annonces de Wouri Marketplace et leurs images, capture les pages telles que l'acheteur les voit, lit le prix affiché, le compare au prix saisi et produit un rapport pour la modération et la DSI.

- Répartition des tâches, planning et mesure de la participation : **[ORGANISATION.md](ORGANISATION.md)**.
- Tes tâches : onglet **Issues**, filtre sur l'étiquette de ton prénom (`evra`, `sammy`, `mylene`, `nell`).

## Membres

| Membre | Rôle prévu au départ |
|---|---|
| Nell (chef) | M1 collecte commune, schéma de la base, M6 orchestrateur, volet ASI. **Valide et fusionne toutes les pull requests.** |
| Evra | M2 Scrapy, partie optionnelle (vision) |
| Sammy | M3 captures, M5 OCR, volet IA, rapport |
| Mylène | M4 téléchargeur, Commons, volet cyber |

**Tâches réattribuées à Nell en cours de projet** (règle « membre indisponible », ORGANISATION.md) : téléchargeur, EXIF et empreintes (#19, #20), Commons (#21), volet cyber (#22, #23), mesures 304 et miniatures (#24), rapport d'exécution (#18), relevé de `reference.csv` (#26, #27, #28). Qui a fait quoi, daté : [JOURNAL_DE_BORD.md](JOURNAL_DE_BORD.md).

---

## 1. Installation (une seule fois, environ 15 min)

### 1.1 Accepter l'invitation
Ouvre le mail de GitHub (ou https://github.com/nell852/vigie-wouri/invitations) et clique sur **Accept invitation**.

### 1.2 Cloner le dépôt

```bash
git clone https://github.com/nell852/vigie-wouri.git
cd vigie-wouri
```
Si GitHub demande un mot de passe, utilise `gh auth login` (GitHub CLI) ou un jeton personnel : le mot de passe du compte ne fonctionne pas pour Git.

### 1.3 Ton identité Git (obligatoire)
Sans cette étape, **tes commits ne te sont pas attribués** et ta participation affiche 0 :

```bash
git config user.name  "Prénom Nom"
git config user.email "adresse-email-de-ton-compte-github"
```
Vérification : `git config user.email` doit afficher l'adresse de ton compte GitHub (Settings > Emails).

### 1.4 Activer les garde-fous
```bash
git config core.hooksPath .githooks
```
Ils refusent tout commit ou push sur `main`, et tout ajout de `.env`, de base SQLite ou d'image (hors `tests/fixtures/`).

### 1.5 Environnement Python (3.12 ou plus)
```bash
python -m venv .venv
# Windows : .venv\Scripts\activate      Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### 1.6 Fichier `.env` (jamais commité)
```bash
cp .env.example .env        # Windows PowerShell : Copy-Item .env.example .env
```
Puis remplir dans `.env` : `WOURI_GROUPE=G09`, `WOURI_MOT_DE_PASSE=vigie2026` et `VIGIE_COURRIEL` (le courriel du groupe, communiqué sur le groupe).
Chez toi, le site répond sur le port 8000 : laisse `WOURI_BASE_URL=http://127.0.0.1:8000`. Le code ne doit **jamais** écrire cette adresse en dur : en soutenance, le site tourne sur le PC de Nell, sur un autre port.

### 1.7 Lancer le site de TP chez toi
Le site **n'est pas dans ce dépôt** et ne doit jamais y entrer. Dans le dossier `wouri_marketplace` reçu du prof :

```powershell
pip install aiohttp pillow
Set-Content groupe.env "WOURI_GROUPE=G09" -Encoding ascii     # PowerShell (Windows)
# Linux / macOS / Git Bash :   echo WOURI_GROUPE=G09 > groupe.env
python serveur.py            # puis ouvrir http://127.0.0.1:8000
```
**Attention sous PowerShell** : ne crée **jamais** `groupe.env` ni `.env` avec `echo ... >`. PowerShell écrit alors en UTF-16, et le site plante avec `UnicodeDecodeError ... byte 0xff`. Pour réparer un fichier déjà créé : dans VS Code, clique en bas à droite sur « UTF-16 LE », puis « Save with Encoding » > « UTF-8 ».
Avec le même code G09, tout le monde a les mêmes données. **Règle du TP** : la Vigie ne lit ni n'importe aucun fichier de ce dossier. Elle passe uniquement par HTTP ou par Playwright.

---

## 2. Travailler sur une tâche (à chaque issue)

**Une issue = une branche = une pull request.** Une branche vit 2 à 3 h, pas plus.

### Étape 1 : partir d'un `main` à jour
```bash
git switch main
git pull
```

### Étape 2 : créer la branche de la tâche
Nom : `<prenom>/<sujet-court>`, en minuscules et sans accents.
```bash
git switch -c evra/pagination
```

### Étape 3 : coder et commiter souvent
Un commit par étape qui fonctionne, et pas un seul gros commit en fin de soirée :
```bash
git add vigie/scrapy_wouri/spider.py tests/test_pagination.py
git commit -m "m2: suit la pagination de la place de marché"
```
Le message commence par la mission ou le volet : `m1` … `m6`, `ia`, `cyber`, `asi`, `opt`, `tests`, `docs`. Il dit ce que fait le commit, au présent.

Évite `git add .` : ajoute tes fichiers par leur nom pour ne pas embarquer un fichier qui ne t'appartient pas.

### Étape 4 : ajouter une ligne à ton journal de bord
Dans `journal/<prenom>.md` (le tien uniquement), puis commiter :
```
| 29/11 23:40 | Pagination Scrapy (15 pages, 152 annonces) | #12 |
```

### Étape 5 : vérifier les tests puis pousser la branche
```bash
pytest
git push -u origin evra/pagination
```

### Étape 6 : ouvrir la pull request
1. Sur GitHub, bouton **Compare & pull request**.
2. Dans la description : `Closes #<numéro de l'issue>` (l'issue se fermera toute seule à la fusion).
3. **Reviewers** (à droite) : **nell852**.
4. Coche la liste de vérification du modèle.
5. Préviens sur le groupe : `PR #12 prête`.

### Étape 7 : validation et fusion (par Nell)
- **Seul Nell valide et fusionne les pull requests**, à chaque point d'avancement (toutes les 2 h) ou plus tôt si possible.
- S'il demande une correction en commentaire : corrige sur la **même branche**, commite et pousse. La PR se met à jour toute seule.
- Nell fusionne avec **« Create a merge commit »** quand le contrôle `tests` est vert. **Jamais « Squash and merge »** : il écraserait tous tes commits en un seul, et ta participation serait sous-comptée.
- Il supprime ensuite la branche sur GitHub.
- **Ne fusionne pas toi-même ta PR**, même si GitHub te le permet.

### Étape 8 : nettoyer chez toi et passer à la tâche suivante
```bash
git switch main
git pull
git branch -d evra/pagination
```
Puis on recommence à l'étape 2 avec l'issue suivante.

---

## 3. Situations courantes

### `main` a avancé pendant que je travaillais
```bash
git fetch origin
git rebase origin/main          # rejoue tes commits sur le main à jour
# en cas de conflit : ouvrir les fichiers indiqués, garder la bonne version,
# puis : git add <fichier> && git rebase --continue
git push --force-with-lease     # seulement sur TA branche, jamais sur main
```

### « Commit sur main refusé »
C'est le garde-fou. Tes modifications ne sont pas perdues : crée ta branche, puis commite.
```bash
git switch -c <prenom>/<sujet>
git commit -m "..."
```

### J'ai commité sur `main` avant d'activer les garde-fous (pas encore poussé)
```bash
git branch <prenom>/<sujet>          # garde tes commits dans une branche
git reset --hard origin/main         # remet ton main local comme sur GitHub
git switch <prenom>/<sujet>
```
Ensuite active les garde-fous (section 1.4).

### Mes commits n'apparaissent pas à mon nom sur GitHub
L'adresse de `git config user.email` ne correspond pas à ton compte GitHub. Corrige-la (section 1.3), puis préviens Nell pour le reste. Sur une branche non fusionnée, `git commit --amend --reset-author` corrige le dernier commit.

### J'ai besoin de modifier un fichier qui n'est pas à moi
Les fichiers `vigie/base/schema.sql`, `vigie/config.py`, `requirements.txt` et `vigie/__main__.py` sont partagés. Fais la modification dans ta PR et **signale-la dans sa description**, pour que Nell vérifie qu'elle ne casse pas le travail des autres.

### On a travaillé à deux sur le même code
Ajoute à la fin du message de commit, après une ligne vide :
```
Co-authored-by: Prénom Nom <adresse-github-de-l-autre>
```

---

## 4. Ce qui ne va JAMAIS dans Git

- `.env`, `groupe.env` (secrets) ;
- les images, captures et bases SQLite produites (elles sont rassemblées dans `livrables/`, hors Git, par `python outils/livrables.py`) ;
- le dossier du site du prof ;
- du code d'un autre groupe (éliminatoire).

---

## 5. Lancer la Vigie

```bash
python -m vigie                  # toutes les étapes, dans l'ordre
python -m vigie --etape <nom>    # une seule étape
python -m vigie --liste          # étapes, responsables, modules
python -m vigie --base-vide      # ⚠️ efface la base et les fichiers produits (soutenance)
python -m vigie.exploitation.mesures --comparer 1 2          # 304 et volume économisé
python outils/repetition.py --groupe G97 --secret essai      # répétition de la soutenance, données à part
python outils/journal.py         # réassemble JOURNAL_DE_BORD.md
pytest                           # tests hors ligne (sans le site)
```

## 6. Coordination

Point d'avancement **toutes les 2 h** sur le groupe, au même format pour tous :

```
[Evra] 23h00  ✅ pagination OK (PR #12)  🔄 pipelines SQLite  🚧 bloqué : rien  ⏭ prochaine PR vers 00h30
```

Un blocage de plus de 30 min se signale tout de suite, sans attendre le prochain point.
