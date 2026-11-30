# Branche de Evra

Missions prévues : M2 (Scrapy) et partie optionnelle (vision).

Cette branche part des commits du membre et contient la version finale du code (`main`). L'auteur de chaque fichier se vérifie avec `git log --format=%an -- <fichier>`.

| Partie | Fichiers | Tests (`tests/`) | Code écrit par |
|---|---|---|---|
| M2 : spider, modèles, pipelines | `wouri_scraper/` | `test_spider.py`, `test_models.py`, `test_pipeline.py` | Evra |
| M2 : étape de la Vigie | `vigie/scrapy_wouri/etape.py` | `test_m1_scrapy.py` | Evra, Nell |
| Partie optionnelle : tests | `tests/test_vision.py` | `test_vision.py` | Evra |
| Partie optionnelle : code | `vigie/vision/` | `test_vision_nell.py` | Nell |

Branches de travail : `evra/collecte_an`, `evra/scrapy-m1`, `evra/vision-tests`.
