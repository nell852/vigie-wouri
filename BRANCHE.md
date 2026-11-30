# Branche de Sammy

Missions prévues : M3 (captures), M5 (lecture) et volet IA.

Cette branche part des commits du membre et contient la version finale du code (`main`). L'auteur de chaque fichier se vérifie avec `git log --format=%an -- <fichier>`.

| Partie | Fichiers | Tests (`tests/`) | Code écrit par |
|---|---|---|---|
| M3 : captures, espace partenaire | `vigie/rendu/` | `test_m3_captures.py`, `test_m3_espace_partenaire.py` | Sammy, Nell |
| M5 : lecture du prix | `vigie/lecture/prix.py` | `test_lecture_prix.py` | Sammy |
| Volet IA : matrice de confusion | `vigie/lecture/evaluation.py` | `test_lecture_evaluation.py` | Sammy |
| M5 : étape, doublons, jetons | `vigie/lecture/etape.py`, `doublons.py`, `jeton_visuel.py`, `ocr.py` | `test_lecture_etape.py` | Nell |
| Volet IA : prétraitements | `vigie/lecture/pretraitements.py` | `test_lecture_pretraitements.py` | Nell |

Branches de travail : `sammy/espace-partenaire`, `sammy/captures`, `sammy/ocr`, `sammy/ia-evaluation`.
