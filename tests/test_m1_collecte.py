"""Tests de la mission 1 (module de collecte responsable), sans le site : serveur factice local.

Les deux tests exigés par l'énoncé :
- test_adresse_interdite_jamais_demandee ;
- test_429_retarde_la_requete_suivante.
"""
import asyncio
import json
import time
from pathlib import Path

import pytest

from vigie.collecte import AccesInterdit, Client, ClientAsync, Politique, regles
from tests.serveur_factice import ROBOTS, ServeurFactice

HTML = b'<html><head><meta name="wouri-controle" content="abc123def456" data-groupe="G99"></head><body>ok</body></html>'


def _limite(chemin, n):
    """1er appel : 429 avec Retry-After: 2 ; ensuite : 200."""
    return (429, {"Retry-After": "2", "Content-Type": "application/json"}, b'{"erreur":"trop"}') if n == 1 \
        else (200, {"Content-Type": "text/plain"}, b"ok")


def _lent(chemin, n):
    time.sleep(0.3)
    return 200, {"Content-Type": "text/plain"}, b"lent"


ROUTES = {
    "/robots.txt": lambda c, n: (200, {"Content-Type": "text/plain"}, ROBOTS.encode()),
    "/page": lambda c, n: (200, {"Content-Type": "text/html; charset=utf-8"}, HTML),
    "/api": lambda c, n: (200, {"Content-Type": "application/json"},
                          json.dumps({"controle": "jsontok42", "x": 1}).encode()),
    "/interdit": lambda c, n: (200, {}, b"secret"),
    "/vers-interdit": lambda c, n: (302, {"Location": "/interdit"}, b""),
    "/limite": _limite,
    "/lent": _lent,
}


@pytest.fixture
def serveur():
    s = ServeurFactice(dict(ROUTES))
    yield s
    s.arreter()


@pytest.fixture
def client(serveur, config_test, base_test):
    c = Client(config_test(serveur.url), base_test)
    yield c
    c.fermer()


# ---------------------------------------------------------------------- exigences de l'énoncé
def test_adresse_interdite_jamais_demandee(client, serveur):
    with pytest.raises(AccesInterdit):
        client.get("/interdit")
    with pytest.raises(AccesInterdit):          # une redirection vers une adresse interdite est aussi bloquée
        client.get("/vers-interdit")
    assert "/robots.txt" == serveur.chemins()[0], "le robots.txt doit être lu avant la 1re requête"
    assert "/interdit" not in serveur.chemins()
    assert client.politique.compteurs["refus_robots"] == 2


def test_429_retarde_la_requete_suivante(serveur, config_test, base_test):
    # Sans nouvel essai : la réponse 429 est rendue, mais la requête SUIVANTE doit attendre Retry-After (2 s).
    with Client(config_test(serveur.url), base_test, essais_max=1) as c:
        assert c.get("/limite").status_code == 429
        c.get("/page")
    t_429 = serveur.instants("/limite")[0]
    t_suivante = serveur.instants("/page")[0]
    assert t_suivante - t_429 >= 2.0 - 0.05


def test_429_reessaye_apres_retry_after(client, serveur):
    r = client.get("/limite")
    assert r.status_code == 200
    t1, t2 = serveur.instants("/limite")
    assert t2 - t1 >= 2.0 - 0.05


# ---------------------------------------------------------------------- autres règles
def test_crawl_delay_applique(client, serveur):
    for _ in range(3):
        client.get("/page")
    t = serveur.instants("/page")
    assert client.politique.delais["wouri"] == pytest.approx(0.2)
    assert all(b - a >= 0.2 - 0.03 for a, b in zip(t, t[1:]))


def test_attente_sans_retry_after_au_moins_5_s():
    assert regles.attente_apres_refus(503, None, 1) >= 5
    assert regles.attente_apres_refus(429, None, 1) >= 5
    assert regles.attente_apres_refus(429, None, 3) > regles.attente_apres_refus(429, None, 2)   # croissante
    assert regles.attente_apres_refus(429, "2", 1) == 2


def test_penalite_retarde_le_creneau(config_test):
    horloge = [100.0]
    p = Politique(config_test(), horloge=lambda: horloge[0])
    p.delais["commons"] = 0
    assert p.reserver("commons") == 0
    p.penaliser("commons", 5)                    # 503 sans Retry-After
    assert p.reserver("commons") == pytest.approx(5)


def test_retry_after_date_http():
    from datetime import datetime, timezone
    maintenant = datetime(2026, 11, 14, 10, 0, 0, tzinfo=timezone.utc)
    assert regles.duree_retry_after("Sat, 14 Nov 2026 10:00:30 GMT", maintenant) == 30
    assert regles.duree_retry_after(None) is None


def test_crawl_delay_decimal_et_request_rate():
    ua = "VigieWouri/1.0 (+G09; x@y.z)"
    assert regles.crawl_delay("User-agent: *\nCrawl-delay: 0.5\n", ua) == 0.5
    assert regles.crawl_delay("User-agent: *\nRequest-rate: 1/5s\n", ua) == 5
    assert regles.crawl_delay("User-agent: *\nCrawl-delay: 1\n\nUser-agent: VigieWouri\nCrawl-delay: 3\n", ua) == 3
    assert regles.crawl_delay("User-agent: *\nDisallow: /x\n", ua) is None


def test_user_agents(client, serveur):
    cfg = client.config
    assert cfg.user_agent_wouri == "VigieWouri/1.0 (+G99; test@example.org)"
    assert "test@example.org" in cfg.user_agent_commons and cfg.user_agent_commons.startswith("VigieWouri/1.0")
    assert client.politique.user_agent("commons") == cfg.user_agent_commons


def test_source_des_adresses(config_test):
    p = Politique(config_test("http://127.0.0.1:8009"))
    assert p.source("http://127.0.0.1:8009/annonces/") == "wouri"
    assert p.source("https://commons.wikimedia.org/w/api.php") == "commons"
    assert p.source("https://upload.wikimedia.org/x.jpg") == "commons"
    assert p.source("https://exemple.org/") == "autre"


# ---------------------------------------------------------------------- journal et jetons
def test_chaque_requete_journalisee(client, base_test):
    client.get("/page")
    client.get("/api")
    lignes = base_test.lire("SELECT source, url, statut, octets, duree_ms, date FROM requetes ORDER BY id")
    assert [ligne["url"].rsplit("/", 1)[1] for ligne in lignes] == ["robots.txt", "page", "api"]
    assert all(x["source"] == "wouri" and x["statut"] == 200 and x["octets"] > 0 and x["date"] for x in lignes)


def test_jetons_html_et_json_enregistres(client, base_test):
    client.get("/page")
    client.get("/api?x=1")
    jetons = {(r["chemin"], r["jeton"], r["source"]) for r in base_test.lire("SELECT * FROM controles")}
    assert ("/page", "abc123def456", "html") in jetons
    assert ("/api?x=1", "jsontok42", "json") in jetons


# ---------------------------------------------------------------------- client asynchrone (httpx2)
def test_async_limite_commons_a_3_simultanees(serveur, config_test, base_test):
    async def scenario():
        async with ClientAsync(config_test(serveur.url), base_test) as c:
            c.politique.source = lambda url: "commons"     # le serveur factice joue le rôle de Commons
            c.politique.delais["commons"] = 0
            await asyncio.gather(*(c.get(serveur.url + "/lent") for _ in range(8)))
    asyncio.run(scenario())
    assert serveur.appels["/lent"] == 8
    assert serveur.max_simultanees <= 3


def test_async_interdit_et_429(serveur, config_test, base_test):
    async def scenario():
        async with ClientAsync(config_test(serveur.url), base_test) as c:
            with pytest.raises(AccesInterdit):
                await c.get("/interdit")
            r = await c.get("/limite")
            async with c.stream("/page") as flux:
                morceaux = [b async for b in flux.aiter_bytes(16)]
            return r.status_code, b"".join(morceaux)
    statut, corps = asyncio.run(scenario())
    assert statut == 200 and corps == HTML
    assert "/interdit" not in serveur.chemins()
    t1, t2 = serveur.instants("/limite")
    assert t2 - t1 >= 2.0 - 0.05
    assert base_test.lire("SELECT COUNT(*) n FROM requetes WHERE url LIKE '%/page'")[0]["n"] == 1


def test_politique_partagee_entre_clients(serveur, config_test, base_test):
    """requests et httpx2 dans la même exécution : un seul robots.txt, un seul rythme."""
    cfg = config_test(serveur.url)
    with Client(cfg, base_test) as c:
        c.get("/page")

    async def scenario():
        async with ClientAsync(cfg, base_test) as ca:
            assert ca.politique is c.politique
            await ca.get("/api")
    asyncio.run(scenario())
    assert serveur.chemins().count("/robots.txt") == 1
    t_page, t_api = serveur.instants("/page")[0], serveur.instants("/api")[0]
    assert t_api - t_page >= 0.2 - 0.03


# ---------------------------------------------------------------------- base commune
def test_enregistrer_sans_doublon(base_test):
    from vigie.base import db
    for prix in (1000, 1200):                     # 2e exécution le même jour : mise à jour, pas de doublon
        db.enregistrer("annonces", {"id": "A1", "titre": "Livre", "prix": prix, "jour": "2026-11-30"})
        db.enregistrer("photos", {"annonce": "A1", "url": "/img/a1-400.jpg", "largeur": 400})
    assert db.lire("SELECT COUNT(*) n FROM photos")[0]["n"] == 1
    assert db.lire("SELECT prix FROM annonces WHERE id='A1'")[0]["prix"] == 1200


def test_enregistrer_colonne_inconnue(base_test):
    with pytest.raises(ValueError, match="Colonnes inconnues"):
        base_test.enregistrer("photos", {"annonce": "A1", "url": "u", "taille": 3})


def test_env_absent_du_depot():
    racine = Path(__file__).resolve().parent.parent
    ignores = (racine / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in ignores
    assert (racine / ".env.example").exists()


def test_partenaires_et_photos_partenaires(base_test):
    from vigie.base import db
    for _ in range(2):
        db.enregistrer("partenaires", {"id": "librairie-des-peuples", "nom": "Librairie des Peuples",
                                       "ville": "Bafoussam", "adresse": "Marché A, Bafoussam", "depuis": "2026-09",
                                       "nb_annonces": 12, "jour": "2026-11-30"})
        db.enregistrer("photos_partenaires", {"partenaire": "librairie-des-peuples", "url": "/images/v/v1-800.jpg",
                                              "largeur": 800, "jour": "2026-11-30"})
    assert db.lire("SELECT nb_annonces FROM partenaires")[0]["nb_annonces"] == 12
    assert db.lire("SELECT COUNT(*) n FROM photos_partenaires")[0]["n"] == 1


def test_429_retarde_aussi_les_requetes_deja_en_attente(serveur, config_test, base_test):
    """Plusieurs requêtes en parallèle : aucune ne part pendant la pause demandée, même déjà planifiée."""
    async def scenario():
        async with ClientAsync(config_test(serveur.url), base_test) as c:
            await asyncio.gather(c.get("/limite"), *(c.get("/page") for _ in range(3)))
    asyncio.run(scenario())
    t_429 = serveur.instants("/limite")[0]
    suivantes = [t for t, _, _ in serveur.recues if t > t_429]
    assert len(suivantes) == 4 and min(suivantes) - t_429 >= 2.0 - 0.05


def test_mise_en_veille_pas_de_rafale_au_reveil(config_test, monkeypatch):
    """Au réveil, tous les créneaux réservés sont dépassés : les requêtes doivent quand même rester espacées."""
    heure, vrai_sleep, gel = [0.0], asyncio.sleep, [True]

    async def faux_sleep(secondes):
        reveil = heure[0] + secondes
        await vrai_sleep(0)
        heure[0] = max(heure[0], 1000.0 if gel[0] else reveil)       # l'ordinateur se rendort jusqu'à t = 1000 s

    monkeypatch.setattr("vigie.collecte.politique.asyncio.sleep", faux_sleep)
    p = Politique(config_test(), horloge=lambda: heure[0])
    p.delais["wouri"] = 1.0
    envois = []

    async def requete():
        await p.attendre_async("wouri")
        gel[0] = False
        envois.append(heure[0])

    async def rafale():
        await asyncio.gather(*(requete() for _ in range(10)))

    asyncio.run(rafale())
    assert len(envois) == 10 and envois[0] >= 1000
    assert min(b - a for a, b in zip(envois, envois[1:])) >= 1.0
