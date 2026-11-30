import pytest
from pydantic import ValidationError
from wouri_scraper.models import AnnonceModel

BASE = dict(id_annonce="a0001", titre="Le chant du Wouri", isbn="978-2-07-061275-8",
            partenaire="Bouquinerie Ndé", prix=15500, etat="neuf",
            url="http://127.0.0.1:8000/annonce/le-chant-du-wouri-a0001")


def test_annonce_valide():
    a = AnnonceModel(**BASE)
    assert a.isbn == "9782070612758"


def test_isbn_invalide():
    with pytest.raises(ValidationError):
        AnnonceModel(**{**BASE, "isbn": "123"})


def test_prix_nul():
    with pytest.raises(ValidationError):
        AnnonceModel(**{**BASE, "prix": 0})