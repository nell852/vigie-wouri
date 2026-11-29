# Vigie Wouri Marketplace (groupe G09)

Plateforme qui collecte chaque jour les annonces de Wouri Marketplace et leurs images, capture les pages
telles que l'acheteur les voit, lit le prix affiché, le compare au prix saisi et produit un rapport
pour la modération et la DSI.

**Organisation du groupe, règles Git et répartition : [ORGANISATION.md](ORGANISATION.md).**

## Démarrage (chaque membre)

```bash
git clone git@github.com:nell852/vigie-wouri.git
cd vigie-wouri
git config core.hooksPath .githooks      # garde-fous : pas de commit/push sur main
pip install -r requirements.txt
playwright install chromium
cp .env.example .env                     # puis remplir
```

Le site de TP se lance à part (hors de ce dépôt) : `python serveur.py` dans `wouri_marketplace`,
avec `groupe.env` contenant `WOURI_GROUPE=G09`.

## Lancer la Vigie

```bash
python -m vigie                  # toutes les étapes
python -m vigie --etape <nom>    # une seule étape
pytest                           # tests hors ligne (sans le site)
```

## Membres

| Membre | Rôle |
|---|---|
| Nell (chef) | M1 collecte, schéma, M6 orchestrateur, volet ASI |
| Evra | M2 Scrapy, partie optionnelle (vision) |
| Sammy | M3 captures, M5 OCR, volet IA, rapport |
| Mylène | M4 téléchargeur, Commons, volet cyber |
