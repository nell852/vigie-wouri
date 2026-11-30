# Journal de bord : Nell

| Date et heure | Ce que j'ai fait | PR |
|---|---|---|
| 29/11 21:45 | Dépôt, organisation du groupe, issues et garde-fous Git | #29, #30 |
| 29/11 22:25 | M1 : configuration .env, schéma SQLite commun, règles de politesse, politique partagée, clients requests et httpx2 | M1 |
| 29/11 22:35 | Tests M1 (30 tests, serveur factice) et essai sur le site G09 : robots.txt lu en premier, /images/originaux/ refusé, jetons enregistrés | M1 |
| 29/11 22:55 | M6 : orchestrateur python -m vigie (étapes isolées, mesures par étape, verrou, --base-vide, alerte) + 10 tests | M6 |
| 29/11 23:20 | Volet ASI (1/2) : mesures par étape et par catégorie, purge avec garde-fous, alerte (fichiers + webhook) + 9 tests | ASI |
| 29/11 23:40 | Volet ASI (2/2) : timer systemd et cron, sauvegarde + test de restauration, alerte OnFailure, logrotate, installation WSL | #34 |
| 29/11 23:55 | Aide au groupe : connexion CSRF (Sammy), encodage de groupe.env sous PowerShell (Evra), correction du README | #35 |
| 30/11 00:25 | Suivi de l'avancement du groupe ; correction des faux positifs du contrôle garde-main | garde-main |
| 30/11 00:40 | Répartition des 40 annonces du relevé manuel (10 par membre, lignes alternées), installation de Tesseract sur la machine de soutenance | reference |
| 30/11 02:05 | M4 repris (Mylène bloquée) : téléchargeur asynchrone httpx2 (If-None-Match, contrôle type/taille, écriture par blocs, reprise), SHA-256, pHash, EXIF/GPS, jetons EXIF + correction du 304 dans ClientAsync | M4 |
| 30/11 02:15 | Rapport d'exécution HTML repris (rééquilibrage) : chiffres, annonces signalées avec capture, doublons, photos GPS, crédits Commons, erreurs, miniatures ; modèle de PR plus clair | rapport |
| 30/11 03:00 | M1 : navigateur Playwright soumis à la politique (robots, Crawl-delay, UA, journal, jetons, cache statique) pour les captures de Sammy ; test de la collecte d'Evra corrigée (160 annonces) | navigateur |
| 30/11 04:00 | Relevé manuel des 30 annonces restantes de reference.csv (40/40, dont 4 photos reprises d'autres annonces) ; colonnes remises dans le format documenté | relevé |
| 30/11 04:15 | Intégrations n° 1 et 2 (mesures ASI : 325 réponses 304, 23,5 Mo économisés), resultats.md (M1, M4, M6, ASI), procédure du jour J et script de répétition de la soutenance | soutenance |
| 30/11 10:55 | Relevé de reference.csv revu (a0001 et a0017 corrigées) et complété par 10 annonces à bandeau : 50 annonces, 9 suspectes | relevé |
| 30/11 11:36 | M1 : pont Scrapy / Politique (PolitiqueM1Middleware) ; correction : après un 429, les requêtes déjà planifiées attendent aussi | #8 |
| 30/11 11:48 | Volet cyber repris : robot du 14 novembre, liste des photos avec GPS, nettoyage des métadonnées, 7 tests | #22, #23 |
| 30/11 11:58 | Commons repris : API avec continuation, licences, crédits, 36 miniatures, 304 au 2e passage, 16 cas de test | #21 |
| 30/11 12:58 | Partie optionnelle, ma part : photos pièges (4 trouvées), règle de décision, comparaison modèle / OCR ; sauvegarde et exécution complète vérifiées sous WSL | #12 |
| 30/11 13:23 | Étape vision : appel local d'Ollama, réponse imposée par schéma et validée par Pydantic, raisonnement coupé ; mesure lancée sur les 50 annonces de référence | #12 |
| 30/11 13:55 | resultats.md complété (M2, M3, vision, WSL), commande outils/montrer.py, export JSON facultatif | #6 |
| 30/11 14:18 | Test du rythme de Scrapy rendu moins sensible à la charge de la CI (échec une fois sur 25) | #63 |
| 30/11 14:43 | Mission 5 : étape lecture (OCR, statuts, photos en double, 160 jetons visuels sur 160), 15 tests ; fiches M2, M5 et vision | #15, #12 |
| 30/11 15:30 | Photos des partenaires téléchargées ; M1 : pas de rafale après une mise en veille (défaut trouvé en répétition) ; assemblage des livrables et versions PDF (outils/livrables.py) | #6 |
| 30/11 17:03 | Volet IA : quatre prétraitements comparés, recadrage du bandeau retenu (50 prix justes sur 50, 3 fraudes de plus trouvées) ; branche de Mylène intégrée (conflit résolu, licence CC0 1.0) | #16 |
