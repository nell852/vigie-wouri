"""Tests de Commons (M4), sans Internet : une fausse API locale."""
import dataclasses
import io
import json
from urllib.parse import parse_qs, urlsplit

import pytest
from PIL import Image

from tests.serveur_factice import ServeurFactice
from vigie import orchestrateur as o
from vigie.collecte import regles
from vigie.commons import etape

ETAG = '"c1"'


def _jpeg():
    buf = io.BytesIO()
    Image.new("RGB", (80, 60), (30, 120, 60)).save(buf, "JPEG")
    return buf.getvalue()


def _page(base, nom, licence="CC BY-SA 4.0", artiste="<a href='x'>Awa &amp; Jo</a>", mime="image/jpeg", attribution="true"):
    return {"title": f"File:{nom}", "imageinfo": [{
        "thumburl": f"{base}/thumb/{nom}?utm_source=x", "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{nom}",
        "sha1": "abc", "width": 2000, "mime": mime, "extmetadata": {
            "LicenseShortName": {"value": licence}, "Artist": {"value": artiste},
            "AttributionRequired": {"value": attribution}}}]}


@pytest.fixture
def serveur(monkeypatch):
    s = ServeurFactice({})

    def api(chemin, n):
        q = {k: v[0] for k, v in parse_qs(urlsplit(chemin).query).items()}
        if q["gcmtitle"] != "Category:Douala":
            return 200, {"Content-Type": "application/json"}, json.dumps({"batchcomplete": True}).encode()
        if "gcmcontinue" not in q:
            corps = {"continue": {"gcmcontinue": "suite", "continue": "gcmcontinue||"},
                     "query": {"pages": [_page(s.url, "a.jpg"), _page(s.url, "nc.jpg", "CC BY-NC 4.0")]}}
        else:
            corps = {"query": {"pages": [_page(s.url, "b.jpg", "CC0", "Paul"), _page(s.url, "doc.pdf", mime="application/pdf"),
                                         _page(s.url, "sans_auteur.jpg", artiste="")]}}
        return 200, {"Content-Type": "application/json"}, json.dumps(corps).encode()

    def image(chemin, n):
        if s.entetes[chemin].get("If-None-Match") == ETAG:
            return 304, {"ETag": ETAG}, b""
        return 200, {"Content-Type": "image/jpeg", "ETag": ETAG}, _jpeg()

    s.routes.update({"/w/api.php": api, "/thumb/a.jpg": image, "/thumb/b.jpg": image})
    monkeypatch.setattr(regles, "DOMAINES_COMMONS", ("127.0.0.1",))          # le serveur factice joue Commons
    yield s
    s.arreter()


@pytest.fixture
def ctx(serveur, config_test, base_test):
    cfg = dataclasses.replace(config_test(), commons_api_url=serveur.url + "/w/api.php")
    c = o.Contexte(cfg, base_test, execution=1)
    yield c
    c.fermer()


def test_continuation_licences_credit_et_304(ctx, serveur):
    bilan = etape.executer(ctx)
    assert bilan["fichiers"] == 5 and bilan["retenues"] == 2 and bilan["licence_refusee"] == 1
    lignes = {r["fichier"]: r for r in ctx.base.lire("SELECT * FROM commons")}
    assert {f for f, r in lignes.items() if r["retenue"]} == {"File:a.jpg", "File:b.jpg"}      # b.jpg : 2e page
    assert lignes["File:a.jpg"]["credit"] == ("Awa & Jo, CC BY-SA 4.0, via Wikimedia Commons : "
                                              "https://commons.wikimedia.org/wiki/File:a.jpg")
    assert (ctx.dossier / lignes["File:a.jpg"]["chemin"]).read_bytes() == _jpeg()
    assert "/thumb/nc.jpg" not in serveur.chemins() and "/thumb/doc.pdf" not in serveur.chemins()
    api = {k.lower(): v for k, v in serveur.entetes["/w/api.php"].items()}
    assert api["user-agent"] == ctx.config.user_agent_commons
    assert all("iiurlwidth=800" in c for c in serveur.chemins() if c.startswith("/w/api.php"))

    bilan = etape.executer(ctx)                                              # 2e exécution : rien n'est retéléchargé
    assert bilan["reponses_304"] == 2 and bilan["telechargees"] == 0
    assert bilan["octets_economises"] == 2 * len(_jpeg())
    assert ctx.base.lire("SELECT COUNT(*) n FROM commons")[0]["n"] == 5


def test_fichier_retire_n_est_plus_retenu(ctx):
    ctx.base.enregistrer("commons", {"fichier": "File:ancien.jpg", "ville": "Douala", "retenue": 1})
    etape.executer(ctx)
    assert ctx.base.lire("SELECT retenue FROM commons WHERE fichier = 'File:ancien.jpg'")[0]["retenue"] == 0


@pytest.mark.parametrize("licence, attendu", [
    ("CC0", True), ("Public domain", True), ("CC BY 4.0", True), ("CC BY-SA 3.0", True), ("CC BY-SA 3.0 igo", True),
    ("cc-by-sa-4.0", True), ("CC BY-SA 2.0 fr", True), ("CC BY-NC 4.0", False), ("CC BY-ND 2.0", False),
    ("CC BY-NC-SA 4.0", False), ("GFDL", False), ("FAL", False), ("", False), ("Fair use", False)])
def test_licences(licence, attendu):
    assert etape.licence_autorisee(licence) is attendu
