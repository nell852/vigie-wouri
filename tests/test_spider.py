from pathlib import Path

import pytest
from scrapy.http import HtmlResponse

from wouri_scraper.spiders.annonces import (
    extraire_jeton, nettoyer_prix, normaliser_etat, parse_srcset,
)

FIX = Path(__file__).parent / "fixtures"


def reponse(nom, url):
    return HtmlResponse(url=url, body=(FIX / nom).read_bytes(), encoding="utf-8")


def test_srcset():
    assert parse_srcset("a.jpg 400w, b.jpg 800w") == [("a.jpg", 400), ("b.jpg", 800)]


def test_prix_et_etat():
    assert nettoyer_prix("15 500 FCFA") == 15500.0
    assert normaliser_etat("https://schema.org/NewCondition") == "neuf"
    assert normaliser_etat("Bon état") == "bon état"


def test_liste():
    r = reponse("liste.html", "http://127.0.0.1:8000/annonces/")
    assert len(r.css("li.carte h2 a::attr(href)").getall()) == 12
    assert r.css("nav.pagination a[rel=next]::attr(href)").get() == "/annonces/?page=2"
    assert extraire_jeton(r)


@pytest.mark.skipif(not (FIX / "fiche.html").exists(), reason="fiche.html absente")
def test_fiche():
    from wouri_scraper.spiders.annonces import construire_annonce
    r = reponse("fiche.html", "http://127.0.0.1:8000/annonce/le-chant-du-mont-cameroun-a0001")
    a = construire_annonce(r)
    assert a["id_annonce"] == "A0001"
    assert a["titre"] and a["isbn"] and a["prix"] and a["etat"] and a["partenaire"]
    assert len(a["photos"]) >= 1