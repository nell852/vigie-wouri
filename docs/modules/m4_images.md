# M4 : téléchargement des photos des annonces (reprise par Nell)

Tâches #19 et #20, réattribuées à Nell, car elles bloquaient la M5. Commons (#21) reste à Mylène.

## Commande

```bash
python -m vigie --etape telechargements
```

L'étape a besoin de la table `photos`, remplie par la collecte (M2) et par les captures (M3).

## Ce que l'énoncé demande, et où c'est fait

| Exigence | Réalisation (`vigie/images/`) |
|---|---|
| asyncio + httpx2, via le module de la mission 1 | `ClientAsync` de M1. Le nombre de requêtes simultanées, le Crawl-delay, robots.txt, Retry-After et le journal `requetes` sont tous appliqués. |
| Reprendre après une erreur temporaire | 429/503 et erreurs réseau avant la réponse : gérés par M1. Coupure pendant le transfert (taille reçue ≠ `Content-Length`) : nouvel essai (`telechargeur.ESSAIS`). |
| `If-None-Match` pour ne pas retélécharger une image inchangée | L'ETag est gardé dans `images.etag`. Le site répond 304 avec 0 octet, et le volume économisé est compté. |
| Vérifier type et taille annoncés avant d'enregistrer, refuser ce qui n'est pas une image | `Content-Type` dans la liste autorisée, `Content-Length` ≤ 15 Mo, **signature binaire** du premier bloc (un HTML servi en `image/jpeg` est refusé). Les refus vont dans `rejets`. |
| Écrire par blocs, sans tout charger en mémoire | Blocs de 64 Ko vers `fichier.part`, renommé à la fin (jamais de fichier à moitié écrit) |
| SHA-256 et empreinte perceptuelle | SHA-256 calculé **pendant** l'écriture, pHash 64 bits (`imagehash`) |
| EXIF (appareil, date, GPS) en base | Table `exif` : appareil (Make + Model), date de prise de vue, latitude et longitude en degrés décimaux, toutes les balises dans `brut` |
| Jetons de contrôle | Le site place `controle=…` dans `ImageDescription` : enregistré dans `controles`, source `exif` |

## Choix

- **Une taille par photo, la plus grande.** Chaque photo existe en 400, 800 et 1200 px (toutes listées dans `photos`). La plus grande est la plus utile pour l'EXIF et l'empreinte. Avec un Crawl-delay de 1 s, les 3 tailles tripleraient la durée (environ 25 min au lieu de 8). `ctx.options["toutes_tailles"] = True` les télécharge toutes.
- Les fichiers vont dans `donnees/images/<annonce>/<fichier>`. `images.chemin` est relatif à `donnees/`.

## Mesure sur le site G09 (12 annonces)

| Passage | Durée | Résultat |
|---|---|---|
| 1ᵉʳ | 12,1 s | 12 photos, 931 Ko, 3 avec GPS, 12 jetons EXIF |
| 2ᵉ | 11,9 s | 12 réponses 304, 0 octet transféré, 931 Ko économisés |

## Bug trouvé dans M1 grâce aux tests

httpx2 considère 304 comme une « redirection », contrairement à requests. `ClientAsync` cherchait alors un en-tête `Location` absent : toutes les 2ᵉ exécutions auraient échoué. La correction (`_redirection()` dans `client_async.py`) suit les seuls 301, 302, 303, 307 et 308 qui ont un `Location`.

## Tests (`tests/test_m4_images.py`, sans le site)

Les tests couvrent :
- le choix de la plus grande taille ;
- l'EXIF, avec appareil, date, GPS (Douala, 4,05° N, 9,70° E) et jeton ;
- la 2ᵉ exécution en 304, avec le volume économisé ;
- le refus d'un HTML déguisé et d'un `text/html` ;
- la taille maximale ;
- la reprise après une coupure ;
- une adresse interdite par robots.txt, jamais demandée ;
- l'empreinte perceptuelle : une image recadrée et recompressée est proche, une autre image est loin.
