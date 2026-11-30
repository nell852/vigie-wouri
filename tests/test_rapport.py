"""Tests du rapport d'exécution (sans le site)."""
from PIL import Image

from vigie import orchestrateur as o
from vigie.rapport import etape as rapport


def _image(chemin, couleur):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (800, 600), couleur).save(chemin, "JPEG")


def _remplir(ctx):
    b, j = ctx.base, ctx.jour
    for i, titre in enumerate(["Le chant du Wouri", "<script>alert('x')</script>"]):
        b.enregistrer("annonces", {"id": f"a000{i}", "titre": titre, "partenaire": "Librairie des Peuples",
                                   "prix": 15500, "jour": j})
    _image(ctx.dossier / "captures" / "a0000.png", (200, 30, 30))
    b.enregistrer("captures", {"annonce": "a0000", "chemin": "captures/a0000.png", "jour": j, "date": "x"})
    b.enregistrer("verifications", {"annonce": "a0000", "prix_saisi": 15500, "prix_lu": 15000, "ecart": -500,
                                    "statut": "suspecte", "jour": j})
    b.enregistrer("verifications", {"annonce": "a0001", "prix_saisi": 15500, "prix_lu": 15500, "ecart": 0,
                                    "statut": "conforme", "jour": j})
    _image(ctx.dossier / "images" / "a0001" / "p1.jpg", (30, 30, 200))
    b.enregistrer("images", {"url": "http://x/p1.jpg", "annonce": "a0001", "origine": "wouri",
                             "chemin": "images/a0001/p1.jpg", "statut": 200, "jour": j})
    b.enregistrer("exif", {"url": "http://x/p1.jpg", "appareil": "itel S24", "latitude": 5.495978,
                           "longitude": 10.395736})
    b.enregistrer("commons", {"fichier": "File:Douala.jpg", "ville": "Douala", "page_url": "https://commons/x",
                              "licence": "CC BY-SA 4.0", "auteur": "Jean", "credit": "Jean, CC BY-SA 4.0, via Commons",
                              "retenue": 1})
    b.enregistrer("rejets", {"source": "telechargements", "url": "http://x/faux.jpg", "raison": "signature inconnue",
                             "jour": j})


def test_rapport_complet(config_test, base_test):
    _, lignes = o.executer(config_test(), [o.Etape("prep", "x", "t", "t"), o.Etape("casse", "x", "t", "t"),
                                           o.Etape("rapport", "vigie.rapport.etape", "Nell", "rapport")],
                           base_test, fonctions={"prep": _remplir, "casse": lambda ctx: 1 / 0})
    resume = lignes[-1]
    assert lignes[-1]["statut"] == "succes", lignes[-1]["erreur"]
    dossier = config_test().dossier_donnees / "rapports"
    page = (dossier / "rapport-dernier.html").read_text(encoding="utf-8")
    assert "15 500 FCFA" in page and "15 000 FCFA" in page                    # annonce signalée
    assert "5.49598" in page and "itel S24" in page and "Librairie des Peuples" in page   # GPS
    assert "Jean, CC BY-SA 4.0, via Commons" in page                          # crédit Commons
    assert "ZeroDivisionError" in page and "signature inconnue" in page       # erreurs de l'exécution
    miniatures = list((dossier / "miniatures").glob("*.jpg"))
    assert len(miniatures) == 2 and all(Image.open(m).width == 240 for m in miniatures)
    assert all(f'miniatures/{m.name}' in page for m in miniatures)          # liens relatifs : dossier livrable
    assert '"signalees": 1' in resume["resume"] and '"gps": 1' in resume["resume"]


def test_titre_piege_echappe(config_test, base_test):
    ctx = o.Contexte(config_test(), base_test, execution=1)
    _remplir(ctx)
    base_test.enregistrer("verifications", {"annonce": "a0001", "prix_saisi": 1, "prix_lu": 2, "ecart": 1,
                                            "statut": "suspecte", "jour": ctx.jour})
    page = rapport.generer(ctx, rapport.collecter(ctx))
    assert "<script>alert('x')</script>" not in page
    assert "&lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt;" in page


def test_rapport_sur_base_vide(config_test, base_test):
    ctx = o.Contexte(config_test(), base_test, execution=1)
    resume = rapport.executer(ctx)
    page = (ctx.dossier / resume["rapport"]).read_text(encoding="utf-8")
    assert "Aucune annonce signalée" in page and "Aucune photo avec position GPS" in page
