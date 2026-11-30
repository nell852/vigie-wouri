# Module `vigie.commons` (M4 - D3)

- **Ce qu'il fait :** Interroge l'Action API de Wikimedia Commons pour les catégories Douala, Yaoundé et Bafoussam (avec gestion de la continuation), filtre les licences libres (`Public domain`, `CC0`, `CC BY`, `CC BY-SA`), génère la mention de crédit et télécharge les miniatures (800 px au plus) via `ClientAsync` et `telecharger`.
- **Comment le lancer :** `python -m vigie --etape commons` (ou `python -m vigie`).
- **Paramètres modifiables (`vigie/commons/etape.py`) :** `CATEGORIES`, `LARGEUR` (800 px), `MAX_PAR_VILLE` (12), `LICENCE_AUTORISEE`.
- **Pièges :** Respecter la limite Wikimedia (3 requêtes simultanées au plus, gérée par `ClientAsync`) et exclure les licences `-NC` et `-ND`.