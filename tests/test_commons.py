"""Tests hors ligne du module Wikimedia Commons (M4 - D3, Mylène)."""
from __future__ import annotations

from vigie.commons.api import extraire_fiche, licence_autorisee, mention_credit, nettoyer_html


def test_licences_autorisees_et_refusees():
    assert licence_autorisee("CC BY-SA 4.0") is True
    assert licence_autorisee("CC BY 3.0") is True
    assert licence_autorisee("CC0 1.0") is True
    assert licence_autorisee("Public domain") is True
    # Licences non libres ou non commerciales refusées
    assert licence_autorisee("CC BY-NC-SA 4.0") is False
    assert licence_autorisee("CC BY-ND 4.0") is False
    assert licence_autorisee("All rights reserved") is False
    assert licence_autorisee("") is False


def test_nettoyage_html_et_credit():
    artiste = nettoyer_html('<a href="https://commons.wikimedia.org/wiki/User:Jean">Jean</a>')
    assert artiste == "Jean"
    credit = mention_credit(artiste, "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Douala.jpg")
    assert "Jean" in credit
    assert "CC BY-SA 4.0" in credit
    assert "https://commons.wikimedia.org/wiki/File:Douala.jpg" in credit


def test_extraire_fiche_commons():
    page_api = {
        "title": "File:Port_de_Douala.jpg",
        "imageinfo": [{
            "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Port_de_Douala.jpg",
            "thumburl": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Port_de_Douala.jpg/800px-Port_de_Douala.jpg",
            "width": 2000,
            "thumbwidth": 800,
            "sha1": "1234567890abcdef",
            "descriptionurl": "https://commons.wikimedia.org/wiki/File:Port_de_Douala.jpg",
            "extmetadata": {
                "LicenseShortName": {"value": "CC BY-SA 4.0"},
                "Artist": {"value": "<span>Photographe Cameroun</span>"},
                "AttributionRequired": {"value": "true"},
            },
        }],
    }
    fiche = extraire_fiche(page_api, "Douala")
    assert fiche is not None
    assert fiche["ville"] == "Douala"
    assert fiche["largeur"] == 800
    assert fiche["retenue"] == 1
    assert fiche["attribution_requise"] == 1
    assert "Photographe Cameroun" in fiche["credit"]