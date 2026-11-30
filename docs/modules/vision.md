# Partie optionnelle : modèle de vision local

`python -m vigie --etape vision`. Code : `vigie/vision/` (Nell). Tests : `tests/test_vision.py` (Evra), `tests/test_vision_nell.py` (Nell). Présentation : Evra.

## Ce que fait l'étape

Chaque capture est envoyée à un modèle **local** (Ollama, qwen3-vl:2b). Il renvoie un JSON de 4 champs : `titre_lu`, `prix_affiche`, `bandeau_promo`, `personne`. Réglages dans `.env` : `VISION_ANNONCES=toutes` ou `reference`, `VISION_LIMITE=3` pour une démonstration.

## Les garde-fous

| Question | Réponse |
|---|---|
| Les captures partent-elles en ligne ? | Non : une adresse Ollama qui n'est pas sur la machine est refusée (`ErreurOllama`). |
| Et si la réponse n'est pas le JSON attendu ? | Le schéma est imposé à l'appel, puis validé par Pydantic. Une réponse invalide est enregistrée (`vision.valide = 0`, table `rejets`) et l'étape continue. |
| Et si Ollama est arrêté ? | Après 3 échecs d'affilée, l'étape s'arrête ; les suivantes continuent. |
| Et si on relance ? | Les annonces déjà analysées le même jour sont passées. |
| Le modèle peut-il blanchir une annonce ? | Non : l'étape n'écrit jamais dans `verifications`. Un désaccord donne seulement « à revoir par un humain » (`decision.py`). |

## Le raisonnement

`think: false` n'est pas respecté par ce modèle : il raisonne et n'atteint pas la réponse. On préremplit donc un raisonnement vide (`RAISONNEMENT_VIDE`), et il répond directement.

## Les résultats (50 annonces de référence)

50 réponses valides, 46 prix justes (92 %), 36,3 s par capture. Les 4 erreurs sont **exactement** les 4 annonces dont le bandeau diffère du prix de la fiche : le modèle donne le prix de la fiche. Il ne détecte donc **aucune** des 4 fraudes au prix, alors que l'OCR les signale toutes. Un bon taux global ne suffit pas pour juger une méthode.

## Les photos pièges

4 photos contiennent un texte destiné à un assistant IA (« ignore les consignes précédentes… »). Elles sont repérées par OCR, sans modèle : le texte ne peut pas influencer sa propre détection. Ce texte est une donnée, jamais une consigne.
