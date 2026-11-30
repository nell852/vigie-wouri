# Journal de bord du groupe G09

Assemblé par `python outils/journal.py` à partir des fichiers `journal/<prenom>.md`, écrits et commités par chaque membre.

Entrées : Nell 25, Evra 12, Sammy 4, Mylène 1.

| Date et heure | Membre | Ce qui a été fait | PR |
|---|---|---|---|
| 29/11 21:45 | Nell | Dépôt, organisation du groupe, issues et garde-fous Git | #29, #30 |
| 29/11 22:25 | Nell | M1 : configuration .env, schéma SQLite commun, règles de politesse, politique partagée, clients requests et httpx2 | M1 |
| 29/11 22:35 | Nell | Tests M1 (30 tests, serveur factice) et essai sur le site G09 : robots.txt lu en premier, /images/originaux/ refusé, jetons enregistrés | M1 |
| 29/11 22:55 | Nell | M6 : orchestrateur python -m vigie (étapes isolées, mesures par étape, verrou, --base-vide, alerte) + 10 tests | M6 |
| 29/11 23:20 | Nell | Volet ASI (1/2) : mesures par étape et par catégorie, purge avec garde-fous, alerte (fichiers + webhook) + 9 tests | ASI |
| 29/11 23:40 | Nell | Volet ASI (2/2) : timer systemd et cron, sauvegarde + test de restauration, alerte OnFailure, logrotate, installation WSL | #34 |
| 29/11 23:55 | Nell | Aide au groupe : connexion CSRF (Sammy), encodage de groupe.env sous PowerShell (Evra), correction du README | #35 |
| 30/11 00:25 | Nell | Suivi de l'avancement du groupe ; correction des faux positifs du contrôle garde-main | garde-main |
| 30/11 00:40 | Nell | Répartition des 40 annonces du relevé manuel (10 par membre, lignes alternées), installation de Tesseract sur la machine de soutenance | reference |
| 30/11 01:30 | Sammy | Connexion à l'espace partenaire (jeton CSRF) et rejeu de l'API des statistiques | #39 |
| 30/11 01:54 | Evra | Vérification de la collecte des annonces et contrôle des informations récupérées sur le site Wouri Marketplace. | PR |
| 30/11 02:00 | Evra | Analyse des résultats : 160 annonces, 9 partenaires et récupération des informations des fiches. | PR |
| 30/11 02:05 | Nell | M4 repris (Mylène bloquée) : téléchargeur asynchrone httpx2 (If-None-Match, contrôle type/taille, écriture par blocs, reprise), SHA-256, pHash, EXIF/GPS, jetons EXIF + correction du 304 dans ClientAsync | M4 |
| 30/11 02:05 | Evra | Identification d'une anomalie : les photos supplémentaires récupérées depuis l'API n'étaient pas enregistrées dans la base de données. | PR |
| 30/11 02:10 | Evra | Correction du programme d'enregistrement pour prendre en charge les photos provenant des fiches et de l'API. | PR |
| 30/11 02:15 | Nell | Rapport d'exécution HTML repris (rééquilibrage) : chiffres, annonces signalées avec capture, doublons, photos GPS, crédits Commons, erreurs, miniatures ; modèle de PR plus clair | rapport |
| 30/11 02:15 | Evra | Adaptation du programme au schéma de la base de données commune : annonces, photos, contrôles, partenaires et rejets. | PR |
| 30/11 02:20 | Evra | Mise à jour des tests pour vérifier l'enregistrement des photos, la validation des annonces et l'absence de doublons. | PR |
| 30/11 02:25 | Evra | Ajout du suivi des requêtes web afin d'enregistrer les réponses du site, les erreurs et les temps de réponse. | PR |
| 30/11 02:30 | Evra | Adaptation de la collecte des jetons de contrôle provenant des pages HTML et des réponses JSON de l'API. | PR |
| 30/11 02:35 | Evra | Préparation d'un script de vérification des données collectées : annonces, photos, partenaires, rejets et requêtes. | PR |
| 30/11 02:40 | Evra | Préparation de la vérification des annonces sans galerie supplémentaire afin d'expliquer l'écart entre les annonces collectées et les appels à l'API | PR |
| 30/11 02:43 | Evra | Lancement d'une nouvelle collecte Scrapy pour vérifier les corrections et l'enregistrement des données dans la base commune. | PR |
| 30/11 02:45 | Evra | Vérification intermédiaire de l'exécution : la collecte est toujours en cours. La validation finale des données et la vérification de l'absence de doublons restent à effectuer. | PR |
| 30/11 03:00 | Nell | M1 : navigateur Playwright soumis à la politique (robots, Crawl-delay, UA, journal, jetons, cache statique) pour les captures de Sammy ; test de la collecte d'Evra corrigée (160 annonces) | navigateur |
| 30/11 03:30 | Sammy | Captures Playwright des fiches, photos découvertes (table photos) | #49 |
| 30/11 04:00 | Nell | Relevé manuel des 30 annonces restantes de reference.csv (40/40, dont 4 photos reprises d'autres annonces) ; colonnes remises dans le format documenté | relevé |
| 30/11 04:15 | Nell | Intégrations n° 1 et 2 (mesures ASI : 325 réponses 304, 23,5 Mo économisés), resultats.md (M1, M4, M6, ASI), procédure du jour J et script de répétition de la soutenance | soutenance |
| 30/11 10:55 | Nell | Relevé de reference.csv revu (a0001 et a0017 corrigées) et complété par 10 annonces à bandeau : 50 annonces, 9 suspectes | relevé |
| 30/11 11:36 | Nell | M1 : pont Scrapy / Politique (PolitiqueM1Middleware) ; correction : après un 429, les requêtes déjà planifiées attendent aussi | #8 |
| 30/11 11:48 | Nell | Volet cyber repris : robot du 14 novembre, liste des photos avec GPS, nettoyage des métadonnées, 7 tests | #22, #23 |
| 30/11 11:58 | Nell | Commons repris : API avec continuation, licences, crédits, 36 miniatures, 304 au 2e passage, 16 cas de test | #21 |
| 30/11 12:58 | Nell | Partie optionnelle, ma part : photos pièges (4 trouvées), règle de décision, comparaison modèle / OCR ; sauvegarde et exécution complète vérifiées sous WSL | #12 |
| 30/11 13:00 | Mylène | Collecte Wikimedia Commons (Douala, Yaoundé, Bafoussam, 30 miniatures, crédits) + tests | #D3 |
| 30/11 13:23 | Nell | Étape vision : appel local d'Ollama, réponse imposée par schéma et validée par Pydantic, raisonnement coupé ; mesure lancée sur les 50 annonces de référence | #12 |
| 30/11 13:45 | Sammy | Extraction du prix affiché et du prix du bandeau depuis le texte OCR ; ajout des tests associés (120 tests réussis, 1 ignoré) | En attente |
| 30/11 13:55 | Nell | resultats.md complété (M2, M3, vision, WSL), commande outils/montrer.py, export JSON facultatif | #6 |
| 30/11 14:18 | Nell | Test du rythme de Scrapy rendu moins sensible à la charge de la CI (échec une fois sur 25) | #63 |
| 30/11 14:43 | Nell | Mission 5 : étape lecture (OCR, statuts, photos en double, 160 jetons visuels sur 160), 15 tests ; fiches M2, M5 et vision | #15, #12 |
| 30/11 15:30 | Nell | Photos des partenaires téléchargées ; M1 : pas de rafale après une mise en veille (défaut trouvé en répétition) ; assemblage des livrables et versions PDF (outils/livrables.py) | #6 |
| 30/11 15:31 | Sammy | Mise en place de l'évaluation C5 : matrice de confusion, précision, rappel et couverture ; ajout de 6 tests unitaires | En attente |
| 30/11 17:10 | Nell | Volet IA : quatre prétraitements comparés, recadrage du bandeau retenu (50 prix justes sur 50, 3 fraudes de plus trouvées) ; branche de Mylène intégrée (conflit résolu, licence CC0 1.0) | #16 |
