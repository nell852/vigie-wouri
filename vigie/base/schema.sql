-- Schéma commun de la Vigie (contrat du groupe : on ne le modifie pas sans prévenir).
-- Chaque table de données a une clé d'unicité : une 2e exécution le même jour met à jour
-- les lignes existantes au lieu de créer des doublons (voir db.enregistrer).
-- Dates au format ISO 8601 ; « jour » = AAAA-MM-JJ.

-- ------------------------------------------------------------------ exécution (Nell)
CREATE TABLE IF NOT EXISTS executions (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    debut     TEXT NOT NULL,
    fin       TEXT,
    statut    TEXT,               -- en_cours | succes | partiel | echec
    groupe    TEXT
);

CREATE TABLE IF NOT EXISTS etapes (
    execution INTEGER NOT NULL REFERENCES executions(id),
    etape     TEXT NOT NULL,
    debut     TEXT,
    fin       TEXT,
    duree_s   REAL,
    statut    TEXT,               -- succes | echec | absente (module pas encore livré)
    erreur    TEXT,
    resume    TEXT,               -- JSON renvoyé par l'étape (ses propres chiffres)
    fichiers  INTEGER,            -- fichiers créés ou modifiés dans donnees/ pendant l'étape
    octets    INTEGER,            -- taille de ces fichiers
    requetes  INTEGER,            -- requêtes HTTP envoyées pendant l'étape
    UNIQUE (execution, etape)
);

-- ------------------------------------------------------------------ M1 : chaque requête envoyée (Nell)
-- Journal : une ligne par requête réellement envoyée (y compris robots.txt et redirections).
CREATE TABLE IF NOT EXISTS requetes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    source    TEXT NOT NULL,      -- wouri | commons | autre
    url       TEXT NOT NULL,
    statut    INTEGER,            -- NULL si erreur réseau
    octets    INTEGER NOT NULL DEFAULT 0,
    duree_ms  INTEGER NOT NULL DEFAULT 0,
    date      TEXT NOT NULL,
    methode   TEXT NOT NULL DEFAULT 'GET',
    erreur    TEXT,
    execution INTEGER,
    etape     TEXT                -- étape de la Vigie qui a envoyé la requête
);
CREATE INDEX IF NOT EXISTS idx_requetes_source ON requetes(source, statut);

-- ------------------------------------------------------------------ jetons de contrôle (tous)
CREATE TABLE IF NOT EXISTS controles (
    chemin    TEXT NOT NULL,      -- chemin + requête de la ressource, ex. /annonces/?page=2 ou /images/a/xxx-1200.jpg
    jeton     TEXT NOT NULL,
    jour      TEXT NOT NULL,
    source    TEXT NOT NULL,      -- html | json | exif | visuel
    date      TEXT,
    UNIQUE (chemin, jour, source)
);

-- ------------------------------------------------------------------ M2 : Scrapy (Evra)
CREATE TABLE IF NOT EXISTS partenaires (
    id            TEXT PRIMARY KEY,   -- data-id de la page partenaire (ou fin de l'adresse)
    nom           TEXT,
    ville         TEXT,
    url           TEXT,
    description   TEXT,
    adresse       TEXT,
    depuis        TEXT,
    nb_annonces   INTEGER,
    date_collecte TEXT,
    jour          TEXT
);

CREATE TABLE IF NOT EXISTS photos_partenaires (
    partenaire TEXT NOT NULL,         -- partenaires.id
    url        TEXT NOT NULL,
    largeur    INTEGER,
    jour       TEXT,
    UNIQUE (partenaire, url)
);

CREATE TABLE IF NOT EXISTS annonces (
    id            TEXT PRIMARY KEY,
    titre         TEXT,
    isbn          TEXT,
    partenaire    TEXT,
    prix          INTEGER,        -- prix saisi, en FCFA
    etat          TEXT,           -- neuf | bon état | usé
    description   TEXT,
    url           TEXT,
    date_collecte TEXT,
    jour          TEXT
);

CREATE TABLE IF NOT EXISTS photos (
    annonce   TEXT NOT NULL,
    url       TEXT NOT NULL,
    largeur   INTEGER,
    source    TEXT,               -- scrapy | playwright | api
    jour      TEXT,
    UNIQUE (annonce, url)
);

CREATE TABLE IF NOT EXISTS rejets (
    source    TEXT NOT NULL,      -- étape qui rejette (scrapy, vision...)
    url       TEXT NOT NULL,
    raison    TEXT NOT NULL,
    donnees   TEXT,               -- JSON de l'élément rejeté
    jour      TEXT NOT NULL,
    date      TEXT,
    UNIQUE (source, url, raison, jour)
);

-- ------------------------------------------------------------------ M3 : rendu (Sammy)
CREATE TABLE IF NOT EXISTS captures (
    annonce    TEXT NOT NULL,
    chemin     TEXT NOT NULL,
    sha256     TEXT,
    date       TEXT,
    url        TEXT,
    navigateur TEXT,              -- ex. chromium 140.0, 1280x900 @1x
    jour       TEXT NOT NULL,
    UNIQUE (annonce, jour)
);

CREATE TABLE IF NOT EXISTS stats_partenaire (
    annonce   TEXT NOT NULL,
    donnees   TEXT,               -- JSON renvoyé par l'API interne pour cette annonce
    jour      TEXT NOT NULL,
    date      TEXT,
    UNIQUE (annonce, jour)
);

-- ------------------------------------------------------------------ M4 : images (Mylène)
CREATE TABLE IF NOT EXISTS images (
    url       TEXT PRIMARY KEY,
    annonce   TEXT,               -- NULL pour Commons et les partenaires
    origine   TEXT,               -- wouri | partenaire | commons
    chemin    TEXT,               -- fichier local
    type_mime TEXT,
    octets    INTEGER,
    etag      TEXT,
    sha256    TEXT,
    phash     TEXT,               -- empreinte perceptuelle (hexadécimal)
    statut    INTEGER,            -- dernier statut HTTP (200, 304...)
    date      TEXT,
    jour      TEXT
);

CREATE TABLE IF NOT EXISTS exif (
    url       TEXT PRIMARY KEY,
    appareil  TEXT,
    date_prise TEXT,
    latitude  REAL,
    longitude REAL,
    brut      TEXT                -- JSON de toutes les balises lues
);

CREATE TABLE IF NOT EXISTS commons (
    fichier       TEXT PRIMARY KEY,   -- File:....jpg
    ville         TEXT,
    page_url      TEXT,               -- page de description
    url_miniature TEXT,
    largeur       INTEGER,
    sha1          TEXT,
    licence       TEXT,
    auteur        TEXT,
    credit        TEXT,               -- mention de crédit générée
    attribution_requise INTEGER,
    retenue       INTEGER,            -- 1 si licence autorisée
    chemin        TEXT,
    date          TEXT
);

-- ------------------------------------------------------------------ M5 et volet IA (Sammy)
CREATE TABLE IF NOT EXISTS verifications (
    annonce       TEXT NOT NULL,
    prix_saisi    INTEGER,
    prix_lu       INTEGER,
    ecart         INTEGER,
    statut        TEXT,           -- conforme | suspecte | illisible
    pretraitement TEXT,
    jour          TEXT NOT NULL,
    UNIQUE (annonce, jour)
);

CREATE TABLE IF NOT EXISTS doublons (
    url_a     TEXT NOT NULL,
    url_b     TEXT NOT NULL,
    annonce_a TEXT,
    annonce_b TEXT,
    distance  INTEGER,
    jour      TEXT,
    UNIQUE (url_a, url_b)
);

-- ------------------------------------------------------------------ partie optionnelle (Evra)
CREATE TABLE IF NOT EXISTS vision (
    annonce   TEXT NOT NULL,
    modele    TEXT NOT NULL,
    titre_lu  TEXT,
    prix_lu   INTEGER,
    bandeau   INTEGER,
    personne  INTEGER,
    valide    INTEGER,            -- 1 si la réponse respecte le schéma Pydantic
    erreur    TEXT,
    duree_ms  INTEGER,
    jour      TEXT NOT NULL,
    UNIQUE (annonce, modele, jour)
);
