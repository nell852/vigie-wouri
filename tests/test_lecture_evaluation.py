import pytest

from vigie.lecture.evaluation import evaluer


def test_matrice_de_confusion_complete():
    reference = {
        "a001": "oui",
        "a002": "oui",
        "a003": "non",
        "a004": "non",
    }
    predictions = {
        "a001": "suspecte",
        "a002": "conforme",
        "a003": "suspecte",
        "a004": "conforme",
    }

    resultat = evaluer(reference, predictions)

    assert resultat["vp"] == 1
    assert resultat["fn"] == 1
    assert resultat["fp"] == 1
    assert resultat["vn"] == 1
    assert resultat["precision"] == 0.5
    assert resultat["rappel"] == 0.5
    assert resultat["couverture"] == 1.0


def test_annonces_illisibles_et_absentes():
    reference = {
        "a001": "oui",
        "a002": "non",
        "a003": "oui",
    }
    predictions = {
        "a001": "illisible",
        "a002": "conforme",
    }

    resultat = evaluer(reference, predictions)

    assert resultat["illisibles"] == 1
    assert resultat["absentes"] == 1
    assert resultat["evaluees"] == 1
    assert resultat["vn"] == 1
    assert resultat["couverture"] == pytest.approx(1 / 3)


def test_aucune_prediction_positive():
    reference = {"a001": "oui"}
    predictions = {"a001": "conforme"}

    resultat = evaluer(reference, predictions)

    assert resultat["precision"] is None
    assert resultat["rappel"] == 0.0


def test_reference_vide():
    resultat = evaluer({}, {})

    assert resultat["echantillon"] == 0
    assert resultat["precision"] is None
    assert resultat["rappel"] is None
    assert resultat["couverture"] == 0.0


def test_etiquette_reference_invalide():
    with pytest.raises(ValueError):
        evaluer({"a001": "inconnu"}, {"a001": "suspecte"})


def test_statut_prediction_invalide():
    with pytest.raises(ValueError):
        evaluer({"a001": "oui"}, {"a001": "inconnu"})
