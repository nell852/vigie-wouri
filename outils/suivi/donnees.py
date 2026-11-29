"""Collecte et calcul des indicateurs de participation à partir de l'API GitHub.

Toutes les règles de calcul sont dans `agreger()` (fonction pure, testée) : le barème des points est
celui fixé AVANT le projet dans ORGANISATION.md (étiquette pts-N de chaque issue), et l'étiquette au
prénom désigne le responsable. Une tâche compte comme livrée quand son issue est fermée.
"""
from __future__ import annotations

import base64
import csv
import io
import re
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone

import requests

DEPOT = "nell852/vigie-wouri"
API = "https://api.github.com"
# login GitHub -> (prénom affiché, étiquette des issues, fichier de journal)
MEMBRES = {
    "nell852": ("Nell", "nell", "journal/nell.md"),
    "evra667": ("Evra", "evra", "journal/evra.md"),
    "Sammyntouh": ("Sammy", "sammy", "journal/sammy.md"),
    "berthe23": ("Mylène", "mylene", "journal/mylene.md"),
}
# Valeurs possibles de la colonne releve_par de reference.csv -> login
ALIAS_RELEVE = {"nell": "nell852", "evra": "evra667", "sammy": "Sammyntouh", "mylene": "berthe23",
                "mylène": "berthe23"}


def jeton_github() -> str:
    """Jeton de la session `gh` de Nell (jamais envoyé au navigateur)."""
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


class GitHub:
    def __init__(self, jeton: str):
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {jeton}", "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "vigie-suivi"})
        self._stats: dict[str, tuple[int, int]] = {}     # sha -> (ajouts, suppressions) : ne change jamais

    def get(self, chemin: str, **params):
        r = self.s.get(f"{API}/{chemin}", params=params, timeout=20)
        r.raise_for_status()
        return r.json()

    def tout(self, chemin: str, **params) -> list:
        """Toutes les pages d'une liste."""
        resultats, page = [], 1
        while True:
            lot = self.get(chemin, per_page=100, page=page, **params)
            resultats += lot
            if len(lot) < 100:
                return resultats
            page += 1

    def stats_commit(self, sha: str) -> tuple[int, int]:
        if sha not in self._stats:
            st = self.get(f"repos/{DEPOT}/commits/{sha}").get("stats", {})
            self._stats[sha] = (st.get("additions", 0), st.get("deletions", 0))
        return self._stats[sha]

    def fichier(self, chemin: str) -> str:
        try:
            return base64.b64decode(self.get(f"repos/{DEPOT}/contents/{chemin}")["content"]).decode("utf-8")
        except requests.HTTPError:
            return ""


def collecter(gh: GitHub) -> dict:
    """Récupère les données brutes du dépôt (≈ 20 requêtes, puis 1 par nouveau commit)."""
    issues = [i for i in gh.tout(f"repos/{DEPOT}/issues", state="all") if "pull_request" not in i]
    prs = gh.tout(f"repos/{DEPOT}/pulls", state="all")
    branches = [b["name"] for b in gh.tout(f"repos/{DEPOT}/branches")]
    sur_main = {c["sha"] for c in gh.tout(f"repos/{DEPOT}/commits", sha="main")}
    commits = {}
    for b in branches:
        for c in gh.tout(f"repos/{DEPOT}/commits", sha=b):
            commits.setdefault(c["sha"], c)
    for sha, c in commits.items():
        c["_stats"] = gh.stats_commit(sha)
        c["_sur_main"] = sha in sur_main
    runs = gh.get(f"repos/{DEPOT}/actions/workflows/garde-main.yml/runs", per_page=100).get("workflow_runs", [])
    for r in runs:
        if r.get("conclusion") == "failure":
            # Revérification : la fusion d'une PR peut être signalée à tort (lien commit/PR pas encore créé
            # au moment du contrôle). Le tout premier commit (création du dépôt) n'a pas de PR possible.
            r["_pr_associee"] = bool(gh.get(f"repos/{DEPOT}/commits/{r['head_sha']}/pulls"))
            r["_creation_depot"] = not gh.get(f"repos/{DEPOT}/commits/{r['head_sha']}").get("parents")
    return {
        "issues": issues, "prs": prs, "branches": branches, "commits": list(commits.values()), "garde_main": runs,
        "reference": gh.fichier("donnees/reference.csv"),
        "journaux": {login: gh.fichier(j) for login, (_, _, j) in MEMBRES.items()},
    }


def _points(issue) -> int:
    for lab in issue["labels"]:
        m = re.fullmatch(r"pts-(\d+)", lab["name"])
        if m:
            return int(m.group(1))
    return 0


def _date(texte: str | None) -> datetime | None:
    return datetime.fromisoformat(texte.replace("Z", "+00:00")) if texte else None


def agreger(brut: dict, maintenant: datetime | None = None) -> dict:
    """Calcule les indicateurs par membre et pour l'équipe (fonction pure)."""
    maintenant = maintenant or datetime.now(timezone.utc)
    par_etiquette = {etiq: login for login, (_, etiq, _) in MEMBRES.items()}
    m = {login: {"login": login, "prenom": p, "points_attribues": 0, "points_livres": 0, "taches": [],
                 "commits": 0, "commits_main": 0, "ajouts": 0, "suppressions": 0, "prs_ouvertes": 0,
                 "prs_fusionnees": 0, "reference": 0, "journal": 0, "derniere_activite": None,
                 "activite_heures": Counter()}
         for login, (p, _, _) in MEMBRES.items()}

    # 1. Responsabilités et points (barème fixé à l'avance)
    for i in brut["issues"]:
        etiquettes = {lab["name"] for lab in i["labels"]}
        login = next((par_etiquette[e] for e in etiquettes if e in par_etiquette), None)
        if login is None:
            continue
        pts, livree = _points(i), i["state"] == "closed"
        m[login]["points_attribues"] += pts
        m[login]["points_livres"] += pts if livree else 0
        mission = next((e for e in sorted(etiquettes) if not e.startswith("pts-") and e not in par_etiquette), "")
        m[login]["taches"].append({"numero": i["number"], "titre": i["title"], "points": pts, "livree": livree,
                                   "mission": mission, "url": i["html_url"]})

    # 2. Commits (toutes branches) ; ceux sans compte GitHub associé = identité Git mal configurée
    non_attribues = Counter()
    for c in brut["commits"]:
        login = (c.get("author") or {}).get("login")
        fusion = len(c.get("parents", [])) > 1
        if login not in m:
            non_attribues[c["commit"]["author"]["name"]] += 1
            continue
        if fusion:                                     # les fusions de PR ne sont pas du travail de code
            continue
        x = m[login]
        x["commits"] += 1
        x["commits_main"] += c["_sur_main"]
        x["ajouts"] += c["_stats"][0]
        x["suppressions"] += c["_stats"][1]
        quand = _date(c["commit"]["author"]["date"])
        x["derniere_activite"] = max(filter(None, [x["derniere_activite"], quand]))
        x["activite_heures"][quand.astimezone().strftime("%d/%m %Hh")] += 1

    # 3. Pull requests
    for pr in brut["prs"]:
        login = pr["user"]["login"]
        if login in m:
            m[login]["prs_ouvertes"] += 1
            m[login]["prs_fusionnees"] += bool(pr.get("merged_at"))

    # 4. Travail hors code : reference.csv (colonne releve_par) et journal de bord (lignes de tableau datées)
    for ligne in csv.DictReader(io.StringIO(brut.get("reference", ""))):
        login = ALIAS_RELEVE.get((ligne.get("releve_par") or "").strip().lower())
        if login in m:
            m[login]["reference"] += 1
    for login, texte in brut.get("journaux", {}).items():
        if login in m:
            m[login]["journal"] = sum(1 for lj in texte.splitlines() if re.match(r"\|\s*\d{1,2}/\d{1,2}", lj))

    # 5. Synthèse équipe
    total_livres = sum(x["points_livres"] for x in m.values()) or 0
    membres = []
    for x in m.values():
        x["realisation"] = round(100 * x["points_livres"] / x["points_attribues"]) if x["points_attribues"] else 0
        x["part_equipe"] = round(100 * x["points_livres"] / total_livres) if total_livres else 0
        x["inactif_depuis_min"] = (int((maintenant - x["derniere_activite"]).total_seconds() // 60)
                                   if x["derniere_activite"] else None)
        x["derniere_activite"] = x["derniere_activite"].isoformat() if x["derniere_activite"] else None
        x["activite_heures"] = dict(sorted(x["activite_heures"].items()))
        x["taches"].sort(key=lambda t: (t["livree"], t["numero"]))
        membres.append(x)

    pushes_directs = [{"auteur": r["actor"]["login"], "date": r["created_at"], "url": r["html_url"]}
                      for r in brut.get("garde_main", []) if r.get("conclusion") == "failure"
                      and not r.get("_pr_associee") and not r.get("_creation_depot")]
    return {
        "maj": maintenant.isoformat(timespec="seconds"),
        "depot": DEPOT,
        "membres": membres,
        "equipe": {"points_attribues": sum(x["points_attribues"] for x in membres), "points_livres": total_livres,
                   "commits": sum(x["commits"] for x in membres),
                   "prs_fusionnees": sum(x["prs_fusionnees"] for x in membres),
                   "branches": brut.get("branches", [])},
        "alertes": {"commits_non_attribues": dict(non_attribues), "pushes_directs_main": pushes_directs},
    }
