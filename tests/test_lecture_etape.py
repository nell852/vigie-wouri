"""Tests de la mission 5 : statuts, photos en double, jeton visuel, étape complète.

Tesseract est remplacé par des lectures enregistrées : aucun site, aucun OCR requis.
tests/fixtures/jetons_visuels.png : 32 lignes « Contrôle visuel : … » découpées dans de vraies captures.
"""
import json
from pathlib import Path

import pytest
from PIL import Image

from vigie.images.metadonnees import distance
from vigie.lecture import doublons, etape, jeton_visuel, ocr
from vigie.orchestrateur import Contexte

FIXTURES = Path(__file__).parent / "fixtures"
JOUR = "2026-11-30"


# ------------------------------------------------------------------ statut
@pytest.mark.parametrize("saisi, lu, reutilisee, attendu", [
    (5500, 5500, False, "conforme"),
    (5500, 3500, False, "suspecte"),        # bandeau différent du prix saisi
    (5500, 5500, True, "suspecte"),         # bon prix, mais photo d'une autre annonce
    (5500, None, False, "illisible"),       # rien lu : jamais déclarée conforme
    (None, 5500, False, "illisible"),       # pas de prix saisi : comparaison impossible
    (5500, None, True, "suspecte"),
])
def test_statut(saisi, lu, reutilisee, attendu):
    assert etape.statut(saisi, lu, reutilisee) == attendu


# ------------------------------------------------------------------ photos presque identiques
def photo(annonce, phash, n=1):
    return {"annonce": annonce, "url": f"/images/{annonce}-{n}.jpg", "phash": phash}


def test_distance_identique_a_celle_de_la_mission_4():
    a, b = "ffd8a0019c3be47f", "0fd8a0019c3be470"
    assert doublons.ecart_bits(a, b) == int(distance(a, b)) == 8


def test_doublons_entre_annonces_differentes_seulement():
    images = [photo("a0001", "ffff000000000000"), photo("a0001", "ffff000000000000", 2),   # deux vues du même livre
              photo("a0002", "ffff0000000000ff"),                                          # 8 bits : presque identique
              photo("a0003", "ffff0000000001ff"),                                          # 9 bits de a0001
              photo("a0004", "0000ffffffffffff")]
    trouvees = {(p["annonce_a"], p["annonce_b"], p["distance"]) for p in doublons.paires(images)}
    assert trouvees == {("a0001", "a0002", 8), ("a0002", "a0003", 1)}


# ------------------------------------------------------------------ jeton visuel
def lignes_de_jetons():
    """Vraies lignes de jetons, chacune replacée au bas d'une capture blanche ; vérité relevée à l'œil."""
    verite = json.loads((FIXTURES / "jetons_visuels.json").read_text(encoding="utf-8"))
    planche = Image.open(FIXTURES / "jetons_visuels.png")
    images = {}
    for n, annonce in enumerate(verite):
        capture = Image.new("L", (1000, 200), 255)
        capture.paste(planche.crop((0, n * 30, 420, (n + 1) * 30)), (0, 200 - 50))
        images[annonce] = capture
    return images, verite


def test_jetons_relus_malgre_les_erreurs_de_tesseract():
    images, verite = lignes_de_jetons()
    cases = {a: jeton_visuel.decouper(i) for a, i in images.items()}
    bruts = dict(verite)
    faux, absent = list(verite)[:2], list(verite)[2:5]
    for a in faux:                                     # zéro barré pris pour un 8, 4 pris pour un A...
        bruts[a] = verite[a].translate(str.maketrans("048", "8A6"))
    for a in absent:                                   # jetons que Tesseract n'a pas su lire
        bruts[a] = None
    assert bruts != verite
    assert jeton_visuel.relire_tous(bruts, cases) == verite


def test_trop_peu_de_jetons_lecture_brute_conservee():
    images, verite = lignes_de_jetons()
    quelques = dict(list(verite.items())[:3])
    cases = {a: jeton_visuel.decouper(images[a]) for a in quelques}
    assert jeton_visuel.relire_tous(quelques, cases) == quelques


def test_capture_sans_jeton():
    vide = Image.new("RGB", (1000, 400), "white")
    assert jeton_visuel.decouper(vide) is None and jeton_visuel.lecture_brute(vide) is None


def test_zero_barre_et_lecture_incomplete(monkeypatch):
    images, _ = lignes_de_jetons()
    image = next(iter(images.values()))
    monkeypatch.setattr(ocr, "texte", lambda img, options="": "AC8D@526\n")
    assert jeton_visuel.lecture_brute(image) == "AC8D0526"
    monkeypatch.setattr(ocr, "texte", lambda img, options="": "AC8D526")
    assert jeton_visuel.lecture_brute(image) is None   # 7 caractères : refusé, pas inventé


# ------------------------------------------------------------------ étape complète
TEXTES = {"a0001": "Prix : 5 500 FCFA", "a0002": "PROMO\n\n3500 FCFA\n\nPrix : 5500 FCFA",
          "a0003": "Prix : 9 000 FCFA", "a0004": "rien de lisible"}


@pytest.fixture
def ctx(base_test, config_test, monkeypatch):
    config = config_test()
    (config.dossier_donnees / "captures").mkdir(parents=True)
    for n, (a, prix, phash) in enumerate([("a0001", 5500, "ffff000000000000"), ("a0002", 5500, "0f0f0f0f0f0f0f0f"),
                                          ("a0003", 9000, "ffff000000000001"), ("a0004", 2000, "3333333333333333"),
                                          ("a0005", 2000, "5555555555555555")]):
        base_test.enregistrer("annonces", {"id": a, "titre": a, "prix": prix, "url": f"http://x/annonce/t-{a}", "jour": JOUR})
        base_test.enregistrer("captures", {"annonce": a, "chemin": f"captures/{a}.png", "url": f"http://x/annonce/t-{a}",
                                           "jour": JOUR})
        base_test.enregistrer("images", {"annonce": a, "url": f"http://x/{a}.jpg", "phash": phash, "origine": "wouri"})
        if a != "a0005":                               # a0005 : fichier de capture absent
            Image.new("RGB", (1000, 400 + n), "white").save(config.dossier_donnees / "captures" / f"{a}.png")
    hauteurs = {400 + n: a for n, a in enumerate(TEXTES)}
    monkeypatch.setattr(ocr, "configurer", lambda config: "5.0")
    monkeypatch.setattr(ocr, "texte", lambda img, options="": TEXTES[hauteurs[img.height]])
    monkeypatch.setattr(jeton_visuel, "lecture_brute", lambda img: "0A487F97" if hauteurs[img.height] == "a0001" else None)
    return Contexte(config=config, base=base_test, execution=1, etape="lecture", jour=JOUR)


def test_etape_complete(ctx):
    bilan = etape.executer(ctx)
    lignes = {r["annonce"]: (r["prix_lu"], r["ecart"], r["statut"]) for r in ctx.base.lire("SELECT * FROM verifications")}
    assert lignes == {"a0001": (5500, 0, "suspecte"),          # photo réutilisée par a0003
                      "a0002": (3500, -2000, "suspecte"),      # bandeau moins cher que le prix saisi
                      "a0003": (9000, 0, "suspecte"),
                      "a0004": (None, None, "illisible"),
                      "a0005": (None, None, "illisible")}      # capture absente : signalée, sans arrêter l'étape
    assert (bilan["captures"], bilan["suspectes"], bilan["illisibles"], bilan["erreurs"]) == (5, 3, 2, 1)
    assert [r["url"] for r in ctx.base.lire("SELECT url FROM rejets WHERE source = 'lecture'")] == ["http://x/annonce/t-a0005"]
    jetons = [(r["chemin"], r["jeton"]) for r in ctx.base.lire("SELECT * FROM controles WHERE source = 'visuel'")]
    assert jetons == [("/annonce/t-a0001", "0A487F97")]


def test_seconde_execution_sans_doublon(ctx):
    etape.executer(ctx)
    tables = ("verifications", "doublons", "rejets")
    avant = {t: [tuple(r) for r in ctx.base.lire(f"SELECT * FROM {t}")] for t in tables}
    ctx.base.enregistrer("doublons", {"url_a": "vieille-a", "url_b": "vieille-b", "annonce_a": "a0002", "annonce_b": "a0004",
                                      "distance": 3, "jour": JOUR})     # paire périmée : doit disparaître
    etape.executer(ctx)
    apres = {t: [tuple(r) for r in ctx.base.lire(f"SELECT * FROM {t}")] for t in tables}
    assert {t: apres[t] for t in ("verifications", "doublons")} == {t: avant[t] for t in ("verifications", "doublons")}
    assert len(apres["rejets"]) == len(avant["rejets"]) == 1


def test_tesseract_absent_message_clair(config_test):
    import dataclasses
    import pytesseract
    ancien = pytesseract.pytesseract.tesseract_cmd
    try:
        with pytest.raises(ocr.TesseractAbsent, match="TESSERACT_CMD"):
            ocr.configurer(dataclasses.replace(config_test(), tesseract_cmd="/nulle/part/tesseract"))
    finally:
        pytesseract.pytesseract.tesseract_cmd = ancien
