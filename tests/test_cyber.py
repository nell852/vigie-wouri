"""Tests du volet cybersécurité, sans le site : journal et images générés."""
import piexif
import pytest
from PIL import Image, PngImagePlugin

from vigie import orchestrateur as o
from vigie.securite import etape, robot
from vigie.securite.nettoyage import metadonnees_restantes, nettoyer

ROBOTS = "User-agent: *\nDisallow: /images/originaux/\nCrawl-delay: 1\n"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/141.0.0.0 Safari/537.36"


def _l(ip, h, m, s, chemin, statut=200, ref="-"):
    return f'{ip} - - [14/Nov/2026:{h:02}:{m:02}:{s:02} +0100] "GET {chemin} HTTP/1.1" {statut} 1000 "{ref}" "{UA}"\n'


def _journal():
    lignes = [_l("10.0.0.1", 14, i // 60, i % 60, f"/images/a/p{i}-800.jpg") for i in range(100)]          # robot
    lignes += [_l("10.0.0.1", 14, 2, i, f"/images/originaux/p{i % 5}.jpg", 429 if i > 7 else 200) for i in range(10)]
    for clic in range(30):                                                                               # humain rapide
        s = 2 * clic
        for chemin in (f"/annonce/x-{clic}", "/static/style.css", "/static/annonce.js", f"/images/a/q{clic}-800.jpg"):
            lignes.append(_l("10.0.0.2", 11, s // 60, s % 60, chemin, ref="https://wouri.cm/annonces/"))
    lignes += [_l("10.0.0.3", 9, i, 0, f"/images/a/r{i}-400.jpg", ref="https://wouri.cm/") for i in range(20)]   # lent
    return lignes + ["ligne illisible\n"]


def test_robot_signale_et_aucun_humain():
    profils, illisibles = robot.profiler(_journal(), ROBOTS)
    assert [p.ip for p in robot.detecter(profils)] == ["10.0.0.1"] and illisibles == 1
    assert {p.ip for p in robot.debit_seul(profils)} == {"10.0.0.1", "10.0.0.2"}      # le débit seul accuse l'humain


def test_mesures_du_robot():
    r = robot.profiler(_journal(), ROBOTS)[0]["10.0.0.1"].resume()
    assert r["requetes"] == 110 and r["debit_max_60s"] == 60 and r["debit_max_minute"] == 60
    assert r["part_images"] == 1.0 and r["requetes_interdites"] == 10 and r["adresses_interdites"] == 5
    assert r["reponses_429"] == 2 and r["user_agent"] == UA


def test_analyse_et_markdown(tmp_path):
    f = tmp_path / "acces-2026-11-14.log"
    f.write_text("".join(_journal()), encoding="utf-8")
    texte = robot.en_markdown(robot.analyser(f, ROBOTS))
    assert "10.0.0.1" in texte and "aurait aussi accusé 10.0.0.2" in texte


def _photo(chemin, orientation=1):
    exif = {"0th": {piexif.ImageIFD.Make: b"itel", piexif.ImageIFD.Orientation: orientation,
                    piexif.ImageIFD.ImageDescription: b"controle=abcdef12"},
            "GPS": {piexif.GPSIFD.GPSLatitudeRef: b"N", piexif.GPSIFD.GPSLatitude: ((4, 1), (3, 1), (0, 1)),
                    piexif.GPSIFD.GPSLongitudeRef: b"E", piexif.GPSIFD.GPSLongitude: ((9, 1), (42, 1), (0, 1))}}
    Image.new("RGB", (60, 40), (200, 30, 30)).save(chemin, "JPEG", exif=piexif.dump(exif), comment=b"pris chez moi",
                                                   xmp=b"<x:xmpmeta>auteur</x:xmpmeta>")


def test_aucune_metadonnee_apres_nettoyage(tmp_path):
    sale, propre = tmp_path / "a.jpg", tmp_path / "propre" / "a.jpg"
    _photo(sale)
    assert len(metadonnees_restantes(sale)) >= 3
    nettoyer(sale, propre)
    assert metadonnees_restantes(propre) == []
    with Image.open(propre) as img:
        assert not img.getexif() and img.size == (60, 40)
    brut = propre.read_bytes()
    assert not any(x in brut for x in (b"Exif", b"GPS", b"xmpmeta", b"pris chez moi", b"controle="))


def test_orientation_appliquee_avant_nettoyage(tmp_path):
    _photo(tmp_path / "a.jpg", orientation=6)                          # prise verticale
    nettoyer(tmp_path / "a.jpg", tmp_path / "b.jpg")
    with Image.open(tmp_path / "b.jpg") as img:
        assert img.size == (40, 60)


def test_png_nettoye(tmp_path):
    info = PngImagePlugin.PngInfo()
    info.add_text("Auteur", "Nell")
    Image.new("RGBA", (10, 10), (1, 2, 3, 128)).save(tmp_path / "a.png", pnginfo=info)
    nettoyer(tmp_path / "a.png", tmp_path / "b.png")
    assert metadonnees_restantes(tmp_path / "b.png") == []
    with Image.open(tmp_path / "b.png") as img:
        assert img.getpixel((0, 0)) == (1, 2, 3, 128)                  # transparence conservée


@pytest.fixture
def ctx(config_test, base_test):
    c = o.Contexte(config_test(), base_test, execution=1)
    yield c
    c.fermer()


def test_liste_gps_et_copies_propres(ctx):
    ctx.base.enregistrer("annonces", {"id": "a0001", "partenaire": "Librairie des Peuples", "jour": ctx.jour})
    for nom, lat in (("gps.jpg", 4.05), ("sans.jpg", None)):
        _photo(ctx.chemin("images", "a0001", nom))
        ctx.base.enregistrer("images", {"url": f"http://x/{nom}", "annonce": "a0001", "origine": "wouri",
                                        "chemin": f"images/a0001/{nom}"})
        ctx.base.enregistrer("exif", {"url": f"http://x/{nom}", "appareil": "itel S24", "latitude": lat,
                                      "longitude": 9.7 if lat else None})
    assert etape.traiter_gps(ctx) == {"photos_gps": 1, "photos_nettoyees": 1}
    texte = (ctx.dossier / "securite" / "photos_gps.csv").read_text(encoding="utf-8")
    assert "a0001,Librairie des Peuples,4.05,9.7,itel S24" in texte
    assert metadonnees_restantes(ctx.dossier / "securite" / "photos_propres" / "a0001" / "gps.jpg") == []
