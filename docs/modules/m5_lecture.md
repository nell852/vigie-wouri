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
- Pourquoi un prétraitement ? Sans lui, Tesseract lit 49 000 au lieu de 19 000 sur a0082 et rate le bandeau de a0031, a0086 et a0104.

## Volet IA : les prétraitements (`pretraitements.py`, code de Nell) et la matrice (`evaluation.py`, code de Sammy)

- **agrandissement** (× 2), **binarisation** (noir et blanc, seuil d'Otsu), **recadrage_bandeau**, et **aucun** comme témoin.
- `recadrage_bandeau` : le bandeau est repéré par sa couleur jaune, redressé, passé en noir et blanc, puis posé au-dessus de la fiche. Trois inclinaisons sont essayées jusqu'à lire un prix plausible ; à défaut, ou sans bandeau, la capture est lue telle quelle.
- Résultats : 49, 48, 47 et **50 sur 50** pour le recadrage, que la Vigie utilise.
- Modifications simples : `SEUIL_SOMBRE`, `FACTEUR`, `INCLINAISONS`, `MEILLEUR`.
- Matrice de confusion : 9 vrais positifs, 1 faux positif (a0105), 0 faux négatif, 40 vrais négatifs. Précision 90 %, rappel 100 %.
