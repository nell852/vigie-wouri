"""Tests du volet IA (#16) : prétraitements avant l'OCR. Images générées, Tesseract remplacé."""
import pytest
from PIL import Image, ImageDraw

from vigie.lecture import etape, ocr, pretraitements as p


def capture(bandeau=True):
    """Fausse capture : fiche à droite, bandeau jaune penché (ou non) sur la photo, texte très sombre."""
    img = Image.new("RGB", (1000, 760), "white")
    d = ImageDraw.Draw(img)
    d.rectangle((20, 20, 580, 440), fill=(120, 60, 160))
    d.text((604, 110), "Prix : 5 500 FCFA", fill=(20, 30, 60))
    if bandeau:
        d.rectangle((43, 40, 345, 135), fill=(255, 214, 0))
        d.rectangle((60, 90, 220, 110), fill=(20, 30, 60))
    return img


def test_bandeau_trouve_a_sa_place():
    assert p.trouver_bandeau(capture()) == (43, 40, 346, 136)
    assert p.trouver_bandeau(capture(bandeau=False)) is None


def test_petite_tache_jaune_ignoree():
    img = capture(bandeau=False)
    ImageDraw.Draw(img).rectangle((100, 100, 180, 130), fill=(255, 214, 0))
    assert p.trouver_bandeau(img) is None


def test_recadrage_texte_noir_sur_blanc_et_fiche_gardee():
    sortie = p.recadrage_bandeau(capture())
    bandeau = sortie.crop((20, 20, 600, 200))
    couleurs = {c for _, c in bandeau.getcolors(100000)}
    assert couleurs == {(0, 0, 0), (255, 255, 255)}              # plus de jaune : binarisé
    assert sortie.height > 440                                    # la fiche (prix saisi) est toujours là, en dessous
    fiche = sortie.crop((0, 240, sortie.width, sortie.height)).convert("L")
    assert fiche.getextrema()[0] < 60                             # le texte sombre du prix y est


def test_sans_bandeau_capture_entiere():
    img = capture(bandeau=False)
    assert p.recadrage_bandeau(img) is img


def test_agrandissement_et_binarisation():
    assert p.agrandissement(capture()).size == (2000, 1520)
    assert {v for _, v in p.binarisation(capture()).getcolors()} == {0, 255}
    assert 60 <= p.seuil_otsu(Image.linear_gradient("L")) <= 200


def test_au_moins_trois_pretraitements_et_le_meilleur_est_utilise():
    assert len(p.PRETRAITEMENTS) >= 4 and "aucun" in p.PRETRAITEMENTS       # 3 prétraitements + le témoin
    assert etape.PRETRAITEMENT == p.MEILLEUR and p.MEILLEUR in p.PRETRAITEMENTS


def lecteur(monkeypatch, textes):
    """Tesseract factice : renvoie les textes l'un après l'autre ; garde la taille des images reçues."""
    recues, suite = [], iter(textes)
    monkeypatch.setattr(ocr, "texte", lambda img, options="": (recues.append(img.size), next(suite))[1])
    return recues


def test_inclinaisons_essayees_jusqu_a_un_prix_plausible(monkeypatch):
    recues = lecteur(monkeypatch, ["PROMO 0 FCFA Prix : 5 000 FCFA", "PROMO 5 000 FCFA Prix : 5 000 FCFA"])
    assert p.lire(capture(), "recadrage_bandeau") == {"bandeau": 5000, "affiche": 5000, "lu": 5000}
    assert len(recues) == 2                                       # 0 FCFA refusé, 2e inclinaison acceptée


def test_bandeau_jamais_lu_capture_entiere(monkeypatch):
    recues = lecteur(monkeypatch, ["Prix : 5 500 FCFA"] * (len(p.INCLINAISONS) + 1))
    assert p.lire(capture(), "recadrage_bandeau")["lu"] == 5500
    assert len(recues) == len(p.INCLINAISONS) + 1 and recues[-1] == (1000, 760)


def test_sans_bandeau_une_seule_lecture(monkeypatch):
    recues = lecteur(monkeypatch, ["Prix : 5 500 FCFA"])
    assert p.lire(capture(bandeau=False), "recadrage_bandeau")["lu"] == 5500 and len(recues) == 1


def test_comparaison_et_choix(tmp_path, monkeypatch):
    capture(bandeau=False).save(tmp_path / "a.png")
    captures = {"a0001": tmp_path / "a.png", "a0002": tmp_path / "a.png"}
    monkeypatch.setattr(ocr, "texte", lambda img, options="": "Prix : 5 500 FCFA" if img.mode == "L" else "Prix : 9 500 FCFA")
    reference = {"a0001": 5500, "a0002": 5500}
    resultats = p.comparer(captures, reference)
    assert {r["nom"]: r["justes"] for r in resultats} == {"aucun": 0, "agrandissement": 0, "binarisation": 2, "recadrage_bandeau": 0}
    assert p.meilleur(resultats) == "binarisation"
    assert "a0001 : 9500 au lieu de 5500" in p.en_markdown(resultats, reference)


@pytest.mark.parametrize("scores, attendu", [((49, 48), "x"), ((49, 49), "x"), ((48, 50), "y")])
def test_egalite_le_plus_simple(scores, attendu):
    assert p.meilleur([{"nom": n, "justes": s} for n, s in zip("xy", scores)]) == attendu
