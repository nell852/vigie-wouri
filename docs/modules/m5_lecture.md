# M5 : lecture des captures

`python -m vigie --etape lecture`. Code : `vigie/lecture/`. Tests : `tests/test_lecture_etape.py`, `tests/test_lecture_prix.py`.
Code de `prix.py` : Sammy. Code de `etape.py`, `doublons.py`, `jeton_visuel.py`, `ocr.py` : Nell. Présentation : Sammy.

| Fichier | Rôle |
|---|---|
| `ocr.py` | Accès à Tesseract (`TESSERACT_CMD`), message clair s'il est absent |
| `prix.py` | Texte lu → prix du bandeau, prix de la fiche, prix retenu (celui du bandeau s'il existe) |
| `doublons.py` | Photos presque identiques entre deux annonces différentes |
| `jeton_visuel.py` | Jeton « Contrôle visuel », visible seulement sur la capture |
| `etape.py` | Enchaîne le tout et remplit `verifications`, `doublons`, `controles` (source `visuel`) |

## Les statuts

- **conforme** : prix lu = prix saisi, et aucune photo réutilisée.
- **suspecte** : prix lu différent du prix saisi, **ou** photo presque identique à celle d'une autre annonce.
- **illisible** : aucun prix lu. Une annonce qu'on n'a pas su lire n'est jamais déclarée conforme.

`ecart` = prix lu − prix saisi. Un écart négatif : l'acheteur voit un prix plus bas que celui de la base.

## Photos presque identiques

Empreinte perceptuelle (pHash, 64 bits) de la mission 4, distance de Hamming (nombre de bits différents). Seuil : **8**.
Il a été vérifié à l'œil : les 8 paires de distance 0 à 8 sont bien la même photo, recadrée ou retouchée ; les suivantes, à 10, montrent deux livres différents.
Deux photos d'une même annonce ne sont jamais comparées. Les **deux** annonces d'une paire sont signalées : rien ne permet de savoir laquelle a copié l'autre.

## Jeton visuel

Tesseract lit mal ce code : le zéro barré devient @, 6, 8 ou disparaît, et 4 devient A. L'étape procède en deux temps :

1. lecture brute par Tesseract ;
2. auto-calibrage : la police est à chasse fixe, donc on découpe les 8 caractères. La forme moyenne de chacun des 16 chiffres (0 à F) est apprise sur les jetons lus, puis tous les jetons sont relus avec ces formes.

Un caractère ambigu donne « pas de jeton », jamais un jeton inventé.

## À savoir expliquer

- Pourquoi l'OCR et pas le HTML ? Le prix du bandeau est **dans l'image** : il n'existe pas dans le HTML.
- Une capture absente ou abîmée est inscrite dans `rejets` et n'arrête pas l'étape.
- Deux exécutions le même jour : `verifications` est mise à jour (clé annonce + jour), `doublons` est recalculée.
- Limite : sur le bandeau de a0082, Tesseract lit 49 000 au lieu de 19 000. L'annonce est bien signalée, mais le prix lu est faux. C'est l'objet des prétraitements du volet IA.
