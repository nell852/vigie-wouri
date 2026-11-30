"""Tests de la partie optionnelle (vision) : réponse invalide, deux exécutions, réponse menteuse,
adresse Ollama en ligne refusée. Le modèle est simulé : aucun appel réseau, aucun Ollama requis."""
import dataclasses
import json

import pytest

from vigie.vision import client, decision, etape

JOUR = "2026-11-30"
FICHE = {"modele": "qwen3-vl:2b", "taille_octets": 1, "empreinte": "abc",
         "parametres": "2B", "quantification": "Q4", "ollama": "0.0"}
VALIDE = json.dumps({"titre_lu": "Le chant du Wouri", "prix_affiche": 15000,
                     "bandeau_promo": False, "personne": False})
PRIX_NEGATIF = json.dumps({"titre_lu": "T", "prix_affiche": -500, "bandeau_promo": False, "personne": False})


class Ctx:
    """Le strict nécessaire pour etape.executer : base, config, jour, dossier, chemin()."""

    def __init__(self, base, config, dossier):
        self.base, self.config, self.jour, self.dossier = base, config, JOUR, dossier

    def chemin(self, *morceaux):
        p = self.dossier.joinpath(*morceaux)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


@pytest.fixture
def ctx(base_test, config_test, tmp_path, monkeypatch):
    monkeypatch.delenv("VISION_ANNONCES", raising=False)
    monkeypatch.setattr(client, "verifier", lambda config: dict(FICHE))
    base_test.enregistrer("captures", {"annonce": "A0001", "chemin": "captures/A0001.png",
                                       "url": "http://x/annonce/t-a0001", "jour": JOUR})
    return Ctx(base_test, config_test(), tmp_path)


def modele_repond(monkeypatch, brut):
    """Remplace l'appel à Ollama par une réponse enregistrée ; renvoie la liste des appels."""
    appels = []

    def faux(config, chemin):
        appels.append(chemin)
        return brut, 10
    monkeypatch.setattr(client, "interroger", faux)
    return appels


@pytest.mark.parametrize("brut", ["", "bonjour", PRIX_NEGATIF])
def test_reponse_invalide_journalisee_sans_bloquer(ctx, monkeypatch, brut):
    modele_repond(monkeypatch, brut)
    bilan = etape.executer(ctx)
    assert (bilan["invalides"], bilan["valides"]) == (1, 0)
    assert [r["valide"] for r in ctx.base.lire("SELECT valide FROM vision")] == [0]
    assert len(ctx.base.lire("SELECT * FROM rejets WHERE source = 'vision'")) == 1


def test_deux_executions_sans_doublon(ctx, monkeypatch):
    appels = modele_repond(monkeypatch, VALIDE)
    assert etape.executer(ctx)["captures"] == 1
    assert etape.executer(ctx)["captures"] == 0            # déjà analysée aujourd'hui
    assert len(appels) == 1                                # le modèle n'est pas rappelé
    assert len(ctx.base.lire("SELECT * FROM vision")) == 1


def test_reponse_menteuse_ne_change_pas_verifications(ctx, monkeypatch):
    # L'OCR a jugé l'annonce suspecte (9000 lu, 15000 saisi) ; le modèle, piégé, répond « 15000 ».
    ctx.base.enregistrer("verifications", {"annonce": "A0001", "prix_saisi": 15000, "prix_lu": 9000,
                                           "ecart": -6000, "statut": "suspecte", "jour": JOUR})
    avant = [tuple(r) for r in ctx.base.lire("SELECT * FROM verifications")]
    modele_repond(monkeypatch, VALIDE)
    etape.executer(ctx)
    assert [tuple(r) for r in ctx.base.lire("SELECT * FROM verifications")] == avant
    assert ctx.base.lire("SELECT valide FROM vision")[0]["valide"] == 1       # la réponse est bien enregistrée
    assert decision.statut_final("suspecte", 15000, 15000) == ("suspecte", "à revoir par un humain")


def test_adresse_ollama_en_ligne_refusee(config_test):    # pas de ctx
    config = dataclasses.replace(config_test(), ollama_url="https://exemple.com")
    with pytest.raises(client.ErreurOllama):
        client.verifier(config)