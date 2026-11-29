"""Tests du calcul des indicateurs de participation (sans appel à GitHub)."""
from datetime import datetime, timezone

from outils.suivi.donnees import agreger

MAINTENANT = datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)


def _issue(n, membre, pts, fermee, mission="m2"):
    return {"number": n, "title": f"tâche {n}", "state": "closed" if fermee else "open", "html_url": f"u/{n}",
            "labels": [{"name": membre}, {"name": f"pts-{pts}"}, {"name": mission}]}


def _commit(sha, login, quand="2026-11-30T09:30:00Z", parents=1, sur_main=True, stats=(10, 2), nom="X"):
    return {"sha": sha, "author": {"login": login} if login else None, "parents": [{}] * parents,
            "commit": {"author": {"name": nom, "date": quand}}, "_stats": stats, "_sur_main": sur_main}


BRUT = {
    "issues": [_issue(1, "evra", 4, True), _issue(2, "evra", 3, False), _issue(3, "sammy", 5, True),
               _issue(4, "nell", 5, True, "m1"), _issue(5, "mylene", 2, False)],
    "prs": [{"user": {"login": "evra667"}, "merged_at": "2026-11-30T09:00:00Z"},
            {"user": {"login": "evra667"}, "merged_at": None}],
    "branches": ["main", "evra/pagination"],
    "commits": [
        _commit("a", "evra667"), _commit("b", "evra667", sur_main=False, stats=(5, 0)),
        _commit("c", "nell852", parents=2),                         # fusion de PR : non comptée
        _commit("d", None, nom="Evra PC"),                          # identité Git mal configurée
        _commit("e", "Sammyntouh", quand="2026-11-30T02:00:00Z"),
    ],
    "garde_main": [
        {"conclusion": "failure", "actor": {"login": "evra667"}, "created_at": "t", "html_url": "x"},
        {"conclusion": "failure", "actor": {"login": "nell852"}, "created_at": "t", "html_url": "y",
         "_pr_associee": True},                                     # faux positif écarté
        {"conclusion": "success", "actor": {"login": "nell852"}, "created_at": "t", "html_url": "z"},
    ],
    "reference": "annonce,prix_affiche,suspecte,releve_par,remarque\na1,1000,non,Evra,\na2,900,oui,mylène,\n",
    "journaux": {"evra667": "| Date | Fait | PR |\n|---|---|---|\n| 29/11 23:00 | pagination | #12 |\n"},
}


def _membre(d, prenom):
    return next(m for m in d["membres"] if m["prenom"] == prenom)


def test_points_livres_sur_attribues():
    d = agreger(BRUT, MAINTENANT)
    evra = _membre(d, "Evra")
    assert (evra["points_livres"], evra["points_attribues"], evra["realisation"]) == (4, 7, 57)
    assert _membre(d, "Mylène")["realisation"] == 0
    assert d["equipe"]["points_livres"] == 14 and d["equipe"]["points_attribues"] == 19
    assert evra["part_equipe"] == round(100 * 4 / 14)


def test_commits_et_fusions():
    d = agreger(BRUT, MAINTENANT)
    evra = _membre(d, "Evra")
    assert (evra["commits"], evra["commits_main"], evra["ajouts"]) == (2, 1, 15)
    assert _membre(d, "Nell")["commits"] == 0                     # le commit de fusion n'est pas du code


def test_activite_recente():
    d = agreger(BRUT, MAINTENANT)
    assert _membre(d, "Evra")["inactif_depuis_min"] == 30
    assert _membre(d, "Sammy")["inactif_depuis_min"] == 480
    assert _membre(d, "Mylène")["inactif_depuis_min"] is None


def test_travail_hors_code():
    d = agreger(BRUT, MAINTENANT)
    assert _membre(d, "Evra")["reference"] == 1 and _membre(d, "Mylène")["reference"] == 1
    assert _membre(d, "Evra")["journal"] == 1
    assert _membre(d, "Evra")["prs_fusionnees"] == 1 and _membre(d, "Evra")["prs_ouvertes"] == 2


def test_alertes_de_tracabilite():
    d = agreger(BRUT, MAINTENANT)
    assert d["alertes"]["commits_non_attribues"] == {"Evra PC": 1}
    assert [p["auteur"] for p in d["alertes"]["pushes_directs_main"]] == ["evra667"]
