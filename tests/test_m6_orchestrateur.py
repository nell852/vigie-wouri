"""Tests de la mission 6 (orchestrateur), sans le site : étapes factices."""
import subprocess
import sys

import pytest

from vigie import orchestrateur as o
from vigie.__main__ import main

E = o.Etape


def _etapes(*noms, indispensable=("a",)):
    return [E(n, f"vigie.inexistant_{n}", "test", "étape de test", indispensable=n in indispensable) for n in noms]


def _collecte(ctx):
    """Étape factice : écrit des annonces et des photos, un fichier, et journalise une requête."""
    for i in range(3):
        ctx.base.enregistrer("annonces", {"id": f"a{i}", "titre": f"Livre {i}", "prix": 1000 + i, "jour": ctx.jour})
        ctx.base.enregistrer("photos", {"annonce": f"a{i}", "url": f"/images/a/p{i}-400.jpg", "largeur": 400})
    ctx.chemin("images", "p0.jpg").write_bytes(b"x" * 100)
    ctx.base.journaliser_requete("wouri", "http://x/annonces/", 200, 5000, 12)
    return {"annonces": 3}


def _plante(ctx):
    raise ValueError("panne simulée")


def test_etape_en_echec_n_interrompt_pas_les_suivantes(config_test, base_test):
    _, lignes = o.executer(config_test(), _etapes("a", "b", "c"), base_test,
                           fonctions={"a": _collecte, "b": _plante, "c": _collecte})
    assert [(x["etape"], x["statut"]) for x in lignes] == [("a", "succes"), ("b", "echec"), ("c", "succes")]
    assert "panne simulée" in lignes[1]["erreur"]
    stockees = base_test.lire("SELECT etape, statut, erreur FROM etapes ORDER BY rowid")
    assert [r["statut"] for r in stockees] == ["succes", "echec", "succes"]
    assert base_test.lire("SELECT statut FROM executions")[0]["statut"] == "partiel"


def test_module_absent_n_est_pas_un_echec(config_test, base_test):
    _, lignes = o.executer(config_test(), _etapes("x"), base_test)
    assert lignes[0]["statut"] == "absente"


def test_dependance_manquante_dans_un_module_est_un_echec(tmp_path, monkeypatch):
    (tmp_path / "etape_cassee.py").write_text("import paquet_qui_n_existe_pas\ndef executer(ctx): pass\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(ModuleNotFoundError):
        o.charger_fonction("etape_cassee")
    with pytest.raises(o.ModuleAbsent):
        o.charger_fonction("vigie.module_pas_encore_livre")


def test_seconde_execution_meme_jour_sans_doublon(config_test, base_test):
    cfg = config_test()
    for _ in range(2):
        o.executer(cfg, _etapes("a"), base_test, fonctions={"a": _collecte})
    assert base_test.lire("SELECT COUNT(*) n FROM annonces")[0]["n"] == 3
    assert base_test.lire("SELECT COUNT(*) n FROM photos")[0]["n"] == 3
    assert base_test.lire("SELECT COUNT(*) n FROM executions")[0]["n"] == 2       # le journal, lui, s'allonge


def test_mesures_par_etape(config_test, base_test):
    _, lignes = o.executer(config_test(), _etapes("a"), base_test, fonctions={"a": _collecte})
    ligne = lignes[0]
    assert ligne["fichiers"] == 1 and ligne["octets"] == 100
    assert ligne["requetes"] == 1 and ligne["duree_s"] >= 0
    req = base_test.lire("SELECT execution, etape FROM requetes")[0]
    assert req["etape"] == "a" and req["execution"] == ligne["execution"]
    assert '"annonces": 3' in ligne["resume"]


def test_verrou_refuse_une_seconde_execution(config_test, tmp_path):
    cfg = config_test()
    autre = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"])
    try:
        cfg.dossier_donnees.mkdir(parents=True, exist_ok=True)
        (cfg.dossier_donnees / ".vigie.lock").write_text(str(autre.pid))
        with pytest.raises(RuntimeError, match="déjà en cours"):
            with o.verrou(cfg.dossier_donnees):
                pass
        assert autre.poll() is None, "le test d'existence ne doit jamais tuer le processus"
    finally:
        autre.kill()
        autre.wait()
    with o.verrou(cfg.dossier_donnees):          # processus terminé : verrou abandonné, repris
        pass
    assert not (cfg.dossier_donnees / ".vigie.lock").exists()


def test_base_vide_garde_reference_csv(config_test):
    cfg = config_test()
    d = cfg.dossier_donnees
    (d / "images").mkdir(parents=True)
    (d / "images" / "p.jpg").write_bytes(b"x")
    (d / "vigie.db").write_bytes(b"x")
    (d / "reference.csv").write_text("annonce,prix_affiche\n")
    supprimes = o.vider(cfg)
    assert set(supprimes) == {"images/", "vigie.db"}
    assert (d / "reference.csv").exists() and not (d / "vigie.db").exists()


def test_alerte_si_collecte_en_echec(config_test, base_test, caplog):
    with caplog.at_level("CRITICAL", logger="vigie"):
        o.executer(config_test(), _etapes("a", "b"), base_test, fonctions={"a": _plante, "b": _collecte})
    assert any("ALERTE" in r.message for r in caplog.records)


def test_ordre_et_responsables_des_etapes():
    assert o.NOMS[0] == "collecte" and o.ETAPES[0].indispensable
    assert o.NOMS.index("captures") < o.NOMS.index("lecture") < o.NOMS.index("rapport")
    assert o.NOMS.index("telechargements") < o.NOMS.index("lecture")      # empreintes avant les doublons
    assert len(set(o.NOMS)) == len(o.NOMS)


def test_ligne_de_commande_liste(capsys):
    assert main(["--liste"]) == 0
    assert "collecte" in capsys.readouterr().out
