import pytest

from vigie.lecture.prix import lire_prix

A0001 = "Le chant du Mont Cameroun\n\nClarisse Eto'o\n\nPrix : 15 500 FCFA\n\nEtat : neuf"
A0003 = "Le marché d'Ebolowa\nPROMO\n\n21.000 FCFA : Sandrine Zambo\nPrix : 22000 FCFA\n\nEtat : bon état"
A0016 = "Le jardin d'Ebolowa\nPROMO\n\n3500 FCFA\n\nBertrand Ngono\n\nPrix : 5500 FCFA\n\nEtat : usé"


@pytest.mark.parametrize("texte, bandeau, affiche, lu", [
    (A0001, None, 15500, 15500),
    (A0003, 21000, 22000, 21000),
    (A0016, 3500, 5500, 3500),
])
def test_lire_prix(texte, bandeau, affiche, lu):
    assert lire_prix(texte) == {"bandeau": bandeau, "affiche": affiche, "lu": lu}


def test_texte_illisible():
    assert lire_prix("") == {"bandeau": None, "affiche": None, "lu": None}
