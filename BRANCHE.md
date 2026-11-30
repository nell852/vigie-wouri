# Branche de Nell

Missions prévues : M1, M6 et volet ASI ; missions reprises : M4, Commons, volet cyber, rapport, étape de la M5, prétraitements.

Cette branche part des commits du membre et contient la version finale du code (`main`). L'auteur de chaque fichier se vérifie avec `git log --format=%an -- <fichier>`.

| Partie | Fichiers | Tests (`tests/`) | Code écrit par |
|---|---|---|---|
| M1 : collecte responsable | `vigie/collecte/`, `vigie/config.py`, `vigie/base/` | `test_m1_collecte.py`, `test_m1_navigateur.py`, `test_m1_scrapy.py` | Nell |
| M6 : orchestrateur et rapport | `vigie/orchestrateur.py`, `vigie/rapport/` | `test_m6_orchestrateur.py`, `test_rapport.py` | Nell |
| Volet ASI | `vigie/exploitation/`, `deploy/` | `test_asi_exploitation.py` | Nell |
| M4 (reprise) | `vigie/images/`, `vigie/commons/` | `test_m4_images.py`, `test_m4_commons.py` | Nell |
| Volet cyber (repris) | `vigie/securite/` | `test_cyber.py` | Nell |
| M5 et volet IA (en partie) | `vigie/lecture/etape.py`, `doublons.py`, `jeton_visuel.py`, `pretraitements.py` | `test_lecture_etape.py`, `test_lecture_pretraitements.py` | Nell |
| Partie optionnelle | `vigie/vision/` | `test_vision_nell.py` | Nell |
