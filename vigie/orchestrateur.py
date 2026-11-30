"""M6 : orchestrateur de la Vigie (Nell).

Enchaîne toutes les étapes dans l'ordre. Une étape en échec est journalisée (fichier + table etapes)
et n'interrompt pas les suivantes. Chaque étape est une fonction `executer(ctx)` fournie par son
responsable, dans le module indiqué dans ETAPES ; elle peut renvoyer un dict de chiffres (son résumé).

Une étape dont le module n'existe pas encore est marquée « absente » : ce n'est pas une erreur,
le module sera livré par son responsable.
"""
from __future__ import annotations

import importlib
import json
import logging
import os
import shutil
import time
import traceback
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from vigie.base import Base, aujourd_hui, maintenant
from vigie.config import Config

log = logging.getLogger("vigie")


@dataclass(frozen=True)
class Etape:
    nom: str
    module: str              # module qui expose executer(ctx)
    responsable: str
    description: str
    indispensable: bool = False   # son échec déclenche l'alerte et un code de sortie non nul


# Ordre d'exécution. Les dépendances vont toujours vers le haut de la liste.
ETAPES: list[Etape] = [
    Etape("collecte", "vigie.scrapy_wouri.etape", "Evra",
          "annonces, partenaires, photos, jetons (Scrapy)", indispensable=True),
    Etape("captures", "vigie.rendu.captures", "Sammy", "captures Playwright des fiches"),
    Etape("espace_partenaire", "vigie.rendu.espace_partenaire", "Sammy", "statistiques de l'API interne"),
    Etape("telechargements", "vigie.images.etape", "Nell", "photos des annonces, empreintes, EXIF"),
    Etape("commons", "vigie.commons.etape", "Mylène", "images libres de Wikimedia Commons"),
    Etape("lecture", "vigie.lecture.etape", "Sammy", "OCR des prix, vérifications, suspectes"),
    Etape("securite", "vigie.securite.etape", "Nell", "photos avec GPS, robot du 14 novembre"),
    Etape("vision", "vigie.vision.etape", "Evra", "modèle de vision local (optionnel)"),
    Etape("rapport", "vigie.rapport.etape", "Nell", "rapport HTML de l'exécution"),
    Etape("purge", "vigie.exploitation.purge", "Nell", "captures > 30 jours, images des annonces retirées"),
    Etape("mesures", "vigie.exploitation.mesures", "Nell", "fichiers, durées, 304 et volume économisé"),
]
NOMS = [e.nom for e in ETAPES]
# Fichiers et dossiers produits par la Vigie, supprimés par --base-vide (jamais reference.csv).
PRODUITS = ["vigie.db", "vigie.db-wal", "vigie.db-shm", "images", "commons", "captures", "cache",
            "miniatures", "rapports", "mesures", "securite"]


class ModuleAbsent(Exception):
    """Le module de l'étape n'a pas encore été livré."""


@dataclass
class Contexte:
    """Ce que chaque étape reçoit : configuration, base, exécution en cours et dossiers."""
    config: Config
    base: Base
    execution: int
    etape: str = ""
    jour: str = field(default_factory=aujourd_hui)
    options: dict = field(default_factory=dict)
    _client: object = None

    @property
    def dossier(self) -> Path:
        return self.config.dossier_donnees

    def chemin(self, *parties: str) -> Path:
        """Chemin dans donnees/ (le dossier parent est créé)."""
        p = self.config.dossier_donnees.joinpath(*parties)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def client(self):
        """Client HTTP synchrone partagé par les étapes (même politique de collecte)."""
        if self._client is None:
            from vigie.collecte import Client
            self._client = Client(self.config, self.base)
        return self._client

    def env_sous_processus(self) -> dict:
        """Variables à transmettre à un sous-processus (ex. Scrapy) pour qu'il écrive dans la même
        base et rattache ses requêtes à la bonne exécution et à la bonne étape."""
        return {**os.environ, "VIGIE_EXECUTION": str(self.execution), "VIGIE_ETAPE": self.etape,
                "VIGIE_DOSSIER_DONNEES": str(self.config.dossier_donnees),
                "VIGIE_DOSSIER_JOURNAUX": str(self.config.dossier_journaux)}

    def fermer(self) -> None:
        if self._client is not None:
            self._client.fermer()


# ---------------------------------------------------------------------- outils
def charger_fonction(module: str) -> Callable:
    try:
        mod = importlib.import_module(module)
    except ModuleNotFoundError as e:
        # Seul le module de l'étape manquant compte comme « absent » ; une dépendance manquante
        # à l'intérieur du module (ex. pytesseract) est une vraie erreur.
        if e.name and (module == e.name or module.startswith(e.name + ".")):
            raise ModuleAbsent(module) from e
        raise
    if not hasattr(mod, "executer"):
        raise ModuleAbsent(f"{module} n'expose pas encore executer(ctx)")
    return mod.executer


def inventaire(dossier: Path) -> dict[str, tuple[int, float]]:
    """{chemin: (taille, date de modification)} de tous les fichiers de donnees/."""
    if not dossier.exists():
        return {}
    return {str(p): (p.stat().st_size, p.stat().st_mtime) for p in dossier.rglob("*") if p.is_file()}


def produits_entre(avant: dict, apres: dict) -> tuple[int, int]:
    """Fichiers créés ou modifiés entre deux inventaires (la base SQLite est exclue) : (nombre, octets)."""
    nouveaux = [(c, t) for c, (t, m) in apres.items()
                if avant.get(c) != (t, m) and not Path(c).name.startswith("vigie.db")]
    return len(nouveaux), sum(t for _, t in nouveaux)


@contextmanager
def verrou(dossier: Path):
    """Empêche deux exécutions simultanées (ex. timer + lancement manuel)."""
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / ".vigie.lock"
    if fichier.exists():
        try:
            pid = int(fichier.read_text().strip() or 0)
        except ValueError:
            pid = 0
        if pid and _processus_actif(pid):
            raise RuntimeError(f"Une exécution de la Vigie est déjà en cours (PID {pid}, {fichier})")
        log.warning("Verrou abandonné par le PID %s : repris", pid)
    fichier.write_text(str(os.getpid()))
    try:
        yield
    finally:
        fichier.unlink(missing_ok=True)


def _processus_actif(pid: int) -> bool:
    """Le processus existe-t-il encore ? (sans jamais lui envoyer de signal)"""
    if pid == os.getpid():
        return False
    if os.name == "nt":
        # Attention : sous Windows, os.kill(pid, 0) TERMINE le processus. On interroge son état.
        import ctypes
        noyau = ctypes.windll.kernel32
        poignee = noyau.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
        if not poignee:
            return False
        code = ctypes.c_ulong()
        lu = noyau.GetExitCodeProcess(poignee, ctypes.byref(code))
        noyau.CloseHandle(poignee)
        return bool(lu) and code.value == 259                  # STILL_ACTIVE
    try:
        os.kill(pid, 0)                                        # Linux : signal 0 = simple test d'existence
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def configurer_journal(config: Config, verbeux: bool = False) -> Path:
    """Journal texte dans journaux/vigie.log (tourné par logrotate) et sur la console."""
    config.dossier_journaux.mkdir(parents=True, exist_ok=True)
    chemin = config.dossier_journaux / "vigie.log"
    racine = logging.getLogger()
    if not any(getattr(h, "_vigie", False) for h in racine.handlers):
        fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s : %(message)s", "%Y-%m-%d %H:%M:%S")
        for h in (logging.FileHandler(chemin, encoding="utf-8"), logging.StreamHandler()):
            h.setFormatter(fmt)
            h._vigie = True
            racine.addHandler(h)
    racine.setLevel(logging.DEBUG if verbeux else logging.INFO)
    return chemin


def vider(config: Config) -> list[str]:
    """--base-vide : supprime la base et les fichiers produits (soutenance : nouveau code, base vide)."""
    supprimes = []
    for nom in PRODUITS:
        p = config.dossier_donnees / nom
        if p.is_dir():
            shutil.rmtree(p)
            supprimes.append(nom + "/")
        elif p.exists():
            p.unlink()
            supprimes.append(nom)
    return supprimes


# ---------------------------------------------------------------------- exécution
def executer_etape(ctx: Contexte, etape: Etape, fonction: Callable | None = None) -> dict:
    """Exécute une étape, en mesure la durée et les fichiers produits, et la journalise dans etapes."""
    b = ctx.base
    ctx.etape = b.etape = etape.nom
    debut, t0 = maintenant(), time.perf_counter()
    avant = inventaire(ctx.dossier)
    n_req_avant = b.lire("SELECT COUNT(*) n FROM requetes WHERE execution = ?", (ctx.execution,))[0]["n"]
    statut, erreur, resume = "succes", None, None
    log.info("── Étape %s (%s) : %s", etape.nom, etape.responsable, etape.description)
    try:
        resume = (fonction or charger_fonction(etape.module))(ctx)
    except ModuleAbsent as e:
        statut, erreur = "absente", f"module non livré : {e}"
        log.warning("Étape %s absente (%s)", etape.nom, e)
    except Exception as e:                                 # noqa: BLE001 : une étape ne doit jamais tout arrêter
        statut, erreur = "echec", f"{type(e).__name__}: {e}"
        log.error("Étape %s en échec : %s\n%s", etape.nom, erreur, traceback.format_exc())
    duree = time.perf_counter() - t0
    fichiers, octets = produits_entre(avant, inventaire(ctx.dossier))
    n_req = b.lire("SELECT COUNT(*) n FROM requetes WHERE execution = ?", (ctx.execution,))[0]["n"] - n_req_avant
    ligne = {"execution": ctx.execution, "etape": etape.nom, "debut": debut, "fin": maintenant(),
             "duree_s": round(duree, 2), "statut": statut, "erreur": erreur,
             "resume": json.dumps(resume, ensure_ascii=False, default=str) if resume else None,
             "fichiers": fichiers, "octets": octets, "requetes": n_req}
    b.enregistrer("etapes", ligne)
    if statut == "succes":
        log.info("Étape %s terminée en %.1f s : %d fichier(s), %d requête(s)%s", etape.nom, duree, fichiers, n_req,
                 f", {resume}" if resume else "")
    b.etape = None
    return ligne


def executer(config: Config, etapes: list[Etape] | None = None, base: Base | None = None,
             fonctions: dict[str, Callable] | None = None, options: dict | None = None) -> tuple[int, list[dict]]:
    """Exécute les étapes demandées (toutes par défaut). Renvoie (id d'exécution, lignes etapes)."""
    etapes = etapes if etapes is not None else ETAPES
    fonctions = fonctions or {}
    b = base or Base(config.chemin_base)
    ctx = None
    with verrou(config.dossier_donnees):
        id_exec = b.executer("INSERT INTO executions (debut, statut, groupe) VALUES (?, 'en_cours', ?)",
                             (maintenant(), config.groupe))
        b.execution = id_exec
        ctx = Contexte(config, b, id_exec, options=options or {})
        log.info("Vigie : exécution n° %d, groupe %s, site %s, %d étape(s)", id_exec, config.groupe,
                 config.base_url, len(etapes))
        lignes = []
        try:
            for etape in etapes:
                lignes.append(executer_etape(ctx, etape, fonctions.get(etape.nom)))
        finally:
            ctx.fermer()
            statuts = {ligne["statut"] for ligne in lignes}
            if not lignes or statuts == {"echec"}:
                statut_global = "echec"
            else:
                statut_global = "partiel" if "echec" in statuts else "succes"
            b.executer("UPDATE executions SET fin = ?, statut = ? WHERE id = ?", (maintenant(), statut_global, id_exec))
            b.execution = None
    _alerter_si_besoin(ctx, etapes, lignes)
    return id_exec, lignes


def _alerter_si_besoin(ctx: Contexte, etapes: list[Etape], lignes: list[dict]) -> None:
    """Volet ASI : alerte si une étape indispensable (la collecte) a échoué."""
    indispensables = {e.nom for e in etapes if e.indispensable}
    echecs = [ligne for ligne in lignes if ligne["etape"] in indispensables and ligne["statut"] == "echec"]
    if not echecs:
        return
    message = "; ".join(f"{ligne['etape']} : {ligne['erreur']}" for ligne in echecs)
    log.critical("ALERTE : échec de %s", message)
    try:
        from vigie.exploitation.alerte import alerter
        alerter(ctx, message)
    except ModuleNotFoundError:
        pass


def resume_texte(lignes: list[dict]) -> str:
    symboles = {"succes": "OK  ", "echec": "ÉCHEC", "absente": "--  "}
    largeur = max((len(ligne["etape"]) for ligne in lignes), default=5)
    sortie = [f"{'étape':<{largeur}}  statut  durée    fichiers  requêtes"]
    for ligne in lignes:
        sortie.append(f"{ligne['etape']:<{largeur}}  {symboles.get(ligne['statut'], ligne['statut']):<6}  "
                      f"{ligne['duree_s']:>6.1f} s  {ligne['fichiers']:>8}  {ligne['requetes']:>8}"
                      + (f"   {ligne['erreur']}" if ligne["statut"] == "echec" else ""))
    sortie.append(f"Total : {sum(ligne['duree_s'] for ligne in lignes):.1f} s  —  {datetime.now():%d/%m/%Y %H:%M}")
    return "\n".join(sortie)
