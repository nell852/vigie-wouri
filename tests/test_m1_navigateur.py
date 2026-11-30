"""Tests du navigateur piloté (M1) : les requêtes de Chromium suivent la politique de collecte."""
import json

import pytest

from tests.serveur_factice import ROBOTS, ServeurFactice

playwright = pytest.importorskip("playwright.sync_api")

PAGE = b"""<!doctype html><html><head><meta charset="utf-8">
<meta name="wouri-controle" content="jetonpage01" data-groupe="G99">
<link rel="stylesheet" href="/static/style.css"></head><body>
<article class="annonce"><h1>Livre</h1><img src="/images/a/p1.png"><img src="/interdit/secret.png">
<img src="https://tiers.example.org/pistage.png"><div id="galerie"></div></article>
<script src="/static/annonce.js"></script></body></html>"""
JS = b"fetch('/api/photos').then(r => r.json()).then(d => { document.getElementById('galerie').textContent = d.n; });"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d4944415478da63f8cfc0f01f0005000201a5a3e8f40000000049454e44ae426082")


@pytest.fixture
def serveur():
    s = ServeurFactice({
        "/robots.txt": lambda c, n: (200, {"Content-Type": "text/plain"}, ROBOTS.encode()),
        "/fiche": lambda c, n: (200, {"Content-Type": "text/html; charset=utf-8"}, PAGE),
        "/fiche2": lambda c, n: (200, {"Content-Type": "text/html; charset=utf-8"}, PAGE),
        "/static/style.css": lambda c, n: (200, {"Content-Type": "text/css"}, b"h1{color:red}"),
        "/static/annonce.js": lambda c, n: (200, {"Content-Type": "application/javascript"}, JS),
        "/api/photos": lambda c, n: (200, {"Content-Type": "application/json"},
                                     json.dumps({"n": 2, "controle": "jetonapi02"}).encode()),
        "/images/a/p1.png": lambda c, n: (200, {"Content-Type": "image/png"}, PNG),
        "/interdit/secret.png": lambda c, n: (200, {"Content-Type": "image/png"}, PNG),
    })
    yield s
    s.arreter()


@pytest.fixture
def ouvrir(serveur, config_test, base_test):
    from vigie.collecte.navigateur import navigateur
    try:
        with playwright.sync_playwright() as pw:
            pw.chromium.launch().close()
    except Exception as e:                                       # noqa: BLE001
        pytest.skip(f"Chromium non installé : {e}")
    return lambda: navigateur(config_test(serveur.url), base_test)


def test_regles_appliquees_aux_requetes_du_navigateur(ouvrir, serveur, base_test):
    from vigie.collecte.navigateur import aller, description
    with ouvrir() as page:
        aller(page, "/fiche")
        page.wait_for_function("document.getElementById('galerie').textContent === '2'")
        aller(page, "/fiche2")
        bloquees = page.vigie_interception.bloquees
        assert description(page).startswith("chromium ") and "1280x900 @1x" in description(page)
        assert page.viewport_size == {"width": 1280, "height": 900}
    chemins = serveur.chemins()
    assert chemins[0] == "/robots.txt"                                  # robots.txt lu en premier
    assert "/interdit/secret.png" not in chemins                        # interdit : jamais demandé
    assert any("tiers.example.org" in u for u in bloquees)              # site tiers bloqué
    assert chemins.count("/static/style.css") == 1                      # ressources statiques en cache
    entetes = {k.lower(): v for k, v in serveur.entetes["/fiche"].items()}
    assert entetes["user-agent"] == "VigieWouri/1.0 (+G99; test@example.org)"
    jetons = {(r["chemin"], r["jeton"]) for r in base_test.lire("SELECT chemin, jeton FROM controles")}
    assert ("/fiche", "jetonpage01") in jetons and ("/api/photos", "jetonapi02") in jetons
    n = base_test.lire("SELECT COUNT(*) n FROM requetes WHERE source = 'wouri'")[0]["n"]
    assert n == len(chemins)                                            # chaque requête journalisée


def test_crawl_delay_entre_requetes_du_navigateur(ouvrir, serveur):
    from vigie.collecte.navigateur import aller
    with ouvrir() as page:
        aller(page, "/fiche")
    instants = sorted(t for t, _, c in serveur.recues if c != "/robots.txt")
    assert all(b - a >= 0.2 - 0.05 for a, b in zip(instants, instants[1:]))   # Crawl-delay 0.2 du robots.txt
