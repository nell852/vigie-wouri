# Module `vigie.commons` (M4 - D3)

- **Ce qu'il fait :** Interroge l'Action API de Wikimedia Commons pour les catégories Douala, Yaoundé et Bafoussam (avec gestion de la continuation), filtre les licences libres (`Public domain`, `CC0`, `CC BY`, `CC BY-SA`), génère la mention de crédit et télécharge les miniatures ($\le 800\text{ px}$) via `ClientAsync` et `telecharger`.
- **Comment le lancer :** `python -m vigie --etape commons` (ou `python -m vigie`).
- **Paramètres modifiables (`vigie/commons/api.py`) :** `VILLES`, `LARGEUR_MAX` (800 px), `MAX_PAR_VILLE` (10), `LICENCES_AUTORISEES`.
- **Pièges :** Respecter la limite Wikimedia ($\le 3$ requêtes simultanées, gérée par `ClientAsync`) et exclure les licences `-NC` et `-ND`.