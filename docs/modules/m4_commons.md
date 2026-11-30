# M4 : Wikimedia Commons (Nell, tâche reprise #21)

`python -m vigie --etape commons`. Code : `vigie/commons/etape.py`.

- **API Action** : `generator=categorymembers` sur les trois catégories, 50 fichiers par requête, **continuation** suivie jusqu'au bout.
- **Politique Wikimedia** (par M1) : User-Agent avec contact réel, 3 requêtes simultanées au plus, Retry-After respecté.
- **Licences** : expression régulière `LICENCE_AUTORISEE` (domaine public, CC0, CC BY, CC BY-SA, variantes locales et IGO). NC, ND, GFDL et licence absente sont refusés. Un fichier sans auteur alors que l'attribution est obligatoire est écarté.
- **Crédit** : auteur (HTML retiré), licence, lien vers la page de description.
- **Téléchargement** : même téléchargeur que les photos du site (ETag et 304, contrôle du type et de la taille, SHA-256, pHash, EXIF).
- Tous les fichiers listés sont dans la table `commons` ; `retenue = 1` pour les images téléchargées et affichées dans le rapport.

À savoir expliquer : le robots.txt de Wikimedia interdit `/w/` aux robots d'indexation ; l'usage de l'API relève de la politique d'utilisation des API (énoncé, § 3.2).
