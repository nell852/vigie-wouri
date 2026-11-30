"""Accès à la base SQLite commune.

Usage dans les modules du groupe :

    from vigie.base import db
    db.enregistrer("photos", {"annonce": "A12", "url": u, "largeur": 400})
    lignes = db.lire("SELECT id, prix FROM annonces WHERE jour = ?", (jour,))

`enregistrer` fait une insertion OU une mise à jour (« upsert ») sur la clé d'unicité de la table,
lue directement dans le schéma : relancer la Vigie le même jour ne crée jamais de doublon.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

SCHEMA = Path(__file__).with_name("schema.sql")
# Colonnes ajoutées après la 1re version du schéma : ajoutées automatiquement aux bases existantes.
MIGRATIONS = [
    ("requetes", "etape", "TEXT"),
    ("etapes", "resume", "TEXT"), ("etapes", "fichiers", "INTEGER"),
    ("etapes", "octets", "INTEGER"), ("etapes", "requetes", "INTEGER"),
    ("partenaires", "adresse", "TEXT"), ("partenaires", "depuis", "TEXT"), ("partenaires", "nb_annonces", "INTEGER"),
]


def maintenant() -> str:
    return datetime.now().isoformat(timespec="seconds")


def aujourd_hui() -> str:
    return date.today().isoformat()


class Base:
    """Connexion SQLite partagée entre threads (un verrou sérialise les écritures)."""

    def __init__(self, chemin: str | Path):
        self.chemin = Path(chemin)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self._verrou = threading.RLock()
        self._cx = sqlite3.connect(self.chemin, check_same_thread=False, timeout=30)
        self._cx.row_factory = sqlite3.Row
        self._cx.execute("PRAGMA journal_mode=WAL")
        self._cx.executescript(SCHEMA.read_text(encoding="utf-8"))
        self._migrer()
        self._colonnes: dict[str, list[str]] = {}
        self._cles: dict[str, list[tuple[str, ...]]] = {}
        # Exécution et étape en cours : fixées par l'orchestrateur (M6), ou transmises à un
        # sous-processus (Scrapy) par les variables d'environnement VIGIE_EXECUTION et VIGIE_ETAPE.
        self.execution: int | None = int(os.environ["VIGIE_EXECUTION"]) if os.environ.get("VIGIE_EXECUTION") else None
        self.etape: str | None = os.environ.get("VIGIE_ETAPE") or None
        self.politique = None                  # Politique de collecte partagée (vigie.collecte)

    def _migrer(self) -> None:
        for table, colonne, type_sql in MIGRATIONS:
            existantes = {r["name"] for r in self._cx.execute(f"PRAGMA table_info({table!r})")}
            if colonne not in existantes:
                self._cx.execute(f"ALTER TABLE {table} ADD COLUMN {colonne} {type_sql}")
        self._cx.commit()

    # ------------------------------------------------------------------ introspection du schéma
    def colonnes(self, table: str) -> list[str]:
        if table not in self._colonnes:
            cols = [r["name"] for r in self._cx.execute(f"PRAGMA table_info({table!r})")]
            if not cols:
                raise ValueError(f"Table inconnue : {table} (voir vigie/base/schema.sql)")
            self._colonnes[table] = cols
        return self._colonnes[table]

    def cles_uniques(self, table: str) -> list[tuple[str, ...]]:
        """Clés d'unicité de la table (clé primaire texte et contraintes UNIQUE)."""
        if table not in self._cles:
            cles = []
            for idx in self._cx.execute(f"PRAGMA index_list({table!r})"):
                if idx["unique"]:
                    cles.append(tuple(r["name"] for r in self._cx.execute(f"PRAGMA index_info({idx['name']!r})")))
            self._cles[table] = cles
        return self._cles[table]

    # ------------------------------------------------------------------ écriture
    def enregistrer(self, table: str, ligne: dict[str, Any]) -> None:
        """Insère la ligne, ou met à jour la ligne existante qui a la même clé d'unicité."""
        cols = self.colonnes(table)
        inconnues = set(ligne) - set(cols)
        if inconnues:
            raise ValueError(f"Colonnes inconnues dans {table} : {sorted(inconnues)}. Colonnes : {cols}")
        noms = list(ligne)
        sql = f"INSERT INTO {table} ({', '.join(noms)}) VALUES ({', '.join('?' * len(noms))})"
        cle = next((k for k in self.cles_uniques(table) if set(k) <= set(noms)), None)
        if cle:
            a_mettre_a_jour = [n for n in noms if n not in cle]
            if a_mettre_a_jour:
                sql += (f" ON CONFLICT ({', '.join(cle)}) DO UPDATE SET "
                        + ", ".join(f"{n} = excluded.{n}" for n in a_mettre_a_jour))
            else:
                sql += f" ON CONFLICT ({', '.join(cle)}) DO NOTHING"
        with self._verrou:
            self._cx.execute(sql, [ligne[n] for n in noms])
            self._cx.commit()

    def enregistrer_plusieurs(self, table: str, lignes: Iterable[dict[str, Any]]) -> int:
        n = 0
        with self._verrou:
            for ligne in lignes:
                self.enregistrer(table, ligne)
                n += 1
        return n

    def executer(self, sql: str, parametres: Iterable[Any] = ()) -> int:
        """Requête d'écriture libre (UPDATE, DELETE...). Renvoie l'identifiant de la dernière ligne insérée."""
        with self._verrou:
            cur = self._cx.execute(sql, tuple(parametres))
            self._cx.commit()
            return cur.lastrowid

    def lire(self, sql: str, parametres: Iterable[Any] = ()) -> list[sqlite3.Row]:
        with self._verrou:
            return self._cx.execute(sql, tuple(parametres)).fetchall()

    # ------------------------------------------------------------------ raccourcis M1
    def journaliser_requete(self, source: str, url: str, statut: int | None, octets: int, duree_ms: int,
                            methode: str = "GET", erreur: str | None = None) -> None:
        self.executer("INSERT INTO requetes (source, url, statut, octets, duree_ms, date, methode, erreur, execution, "
                      "etape) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (source, url, statut, octets, duree_ms, maintenant(), methode, erreur, self.execution, self.etape))

    def enregistrer_jeton(self, chemin: str, jeton: str, source: str, jour: str | None = None) -> None:
        self.enregistrer("controles", {"chemin": chemin, "jeton": jeton, "jour": jour or aujourd_hui(),
                                       "source": source, "date": maintenant()})

    def fermer(self) -> None:
        with self._verrou:
            self._cx.close()

    def __enter__(self) -> "Base":
        return self

    def __exit__(self, *exc) -> None:
        self.fermer()


# ---------------------------------------------------------------------- base par défaut du module
_base: Base | None = None
_verrou_global = threading.Lock()


def base() -> Base:
    """Base de la configuration courante (donnees/vigie.db), ouverte au premier appel."""
    global _base
    with _verrou_global:
        if _base is None:
            from vigie.config import charger_config
            _base = Base(charger_config().chemin_base)
        return _base


def utiliser(b: Base | None) -> None:
    """Remplace la base par défaut (tests, base vide de répétition)."""
    global _base
    with _verrou_global:
        _base = b


def enregistrer(table: str, ligne: dict[str, Any]) -> None:
    base().enregistrer(table, ligne)


def enregistrer_plusieurs(table: str, lignes: Iterable[dict[str, Any]]) -> int:
    return base().enregistrer_plusieurs(table, lignes)


def lire(sql: str, parametres: Iterable[Any] = ()) -> list[sqlite3.Row]:
    return base().lire(sql, parametres)


def executer(sql: str, parametres: Iterable[Any] = ()) -> int:
    return base().executer(sql, parametres)


def enregistrer_jeton(chemin: str, jeton: str, source: str, jour: str | None = None) -> None:
    base().enregistrer_jeton(chemin, jeton, source, jour)
