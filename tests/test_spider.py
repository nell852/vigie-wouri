from pathlib import Path

from scrapy.http import HtmlResponse

from wouri_scraper.spiders.annonces import (
    chemin_complet, construire_annonce, construire_partenaire,
    extraire_jeton, nettoyer_prix, normaliser_etat, parse_srcset,
)

FIX = Path(__file__).parent / "fixtures"
BASE = "http://127.0.0.1:8000"


def reponse(nom, chemin):
    return HtmlResponse(url=BASE + chemin, body=(FIX / nom).read_bytes(), encoding="utf-8")


def test_srcset():
    assert parse_srcset("a.jpg 400w, b.jpg 800w") == [("a.jpg", 400), ("b.jpg", 800)]


def test_prix_et_etat():
    assert nettoyer_prix("15 500 FCFA") == 15500.0
    assert normaliser_etat("neuf") == "neuf"
    assert normaliser_etat("Bon état") == "bon état"
    assert normaliser_etat("usé") == "usé"


def test_chemin_complet_garde_la_pagination():
    assert chemin_complet(BASE + "/annonces/") == "/annonces/"
    assert chemin_complet(BASE + "/annonces/?page=2") == "/annonces/?page=2"


def test_liste():
    r = reponse("liste.html", "/annonces/")
    assert len(r.css("li.carte h2 a::attr(href)").getall()) == 12
    assert r.css("nav.pagination a[rel=next]::attr(href)").get() == "/annonces/?page=2"
    assert extraire_jeton(r) == "4851295c194ce6c0"


def test_fiche():
    r = reponse("fiche.html", "/annonce/le-chant-du-mont-cameroun-a0001")
    a = construire_annonce(r)
    assert a["id_annonce"] == "A0001"
    assert a["titre"] == "Le chant du Mont Cameroun"
    assert a["isbn"] == "9782752472700"
    assert a["partenaire"] == "Librairie des Peuples"
    assert a["prix"] == 15500.0
    assert a["etat"] == "neuf"
    assert a["description"] == "Couverture rigide, très bon état."
    assert [p["largeur"] for p in a["photos"]] == [400, 800, 1200]
    assert extraire_jeton(r) == "d488385b774155bd"
    assert r.css("p.vendeur a::attr(href)").get() == "/partenaire/librairie-des-peuples"


def test_liste_des_partenaires():
    r = reponse("partenaires.html", "/partenaires/")
    assert len(r.css("ul.partenaires li a::attr(href)").getall()) == 9


def test_page_partenaire():
    r = reponse("partenaire.html", "/partenaire/la-case-aux-livres")
    p = construire_partenaire(r)
    assert p["id_partenaire"] == "P01"
    assert p["nom"] == "La Case aux Livres"
    assert p["adresse"] == "Akwa, Douala"
    assert p["ville"] == "Douala"
    assert p["depuis"] == "2026-09-12"
    assert p["nb_annonces"] == 23
    assert p["description"].startswith("Librairie installée")
    assert len(p["photos"]) == 6                       # 2 photos de ville x 3 tailles
    assert {x["largeur"] for x in p["photos"]} == {400, 800, 1200}