"""Tests de la mission 4 (téléchargeur d'images), sans le site : serveur factice et images générées."""
import io

import piexif
import pytest
from PIL import Image

from tests.serveur_factice import ROBOTS, ServeurFactice
from vigie import orchestrateur as o
from vigie.images import etape, metadonnees, telechargeur


def _jpeg(couleur=(200, 50, 50), gps=False, description="controle=abcdef1234567890", taille=(320, 240)):
    img = Image.new("RGB", taille, couleur)
    for x in range(0, taille[0], 40):                       # un motif, pour une empreinte perceptuelle utile
        for y in range(taille[1]):
            img.putpixel((x, y), (0, 0, 0))
    exif = {"0th": {piexif.ImageIFD.Make: b"Tecno", piexif.ImageIFD.Model: b"Camon 20",
                    piexif.ImageIFD.ImageDescription: description.encode()},
            "Exif": {piexif.ExifIFD.DateTimeOriginal: b"2026:11:02 10:15:00"}, "GPS": {}}
    if gps:                                                  # Douala : 4° 3' 0" N, 9° 42' 0" E
        exif["GPS"] = {piexif.GPSIFD.GPSLatitudeRef: b"N", piexif.GPSIFD.GPSLatitude: ((4, 1), (3, 1), (0, 1)),
                       piexif.GPSIFD.GPSLongitudeRef: b"E", piexif.GPSIFD.GPSLongitude: ((9, 1), (42, 1), (0, 1))}
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=piexif.dump(exif))
    return buf.getvalue()


PHOTO_GPS = _jpeg(gps=True)
PHOTO = _jpeg((40, 120, 200))
ETAG = '"v1"'


@pytest.fixture
def serveur():
    s = ServeurFactice({})

    def avec_etag(corps):
        def route(chemin, n):
            if s.entetes.get(chemin.split("?")[0], {}).get("If-None-Match") == ETAG:
                return 304, {"ETag": ETAG}, b""
            return 200, {"Content-Type": "image/jpeg", "ETag": ETAG}, corps
        return route

    s.routes.update({
        "/robots.txt": lambda c, n: (200, {"Content-Type": "text/plain"}, ROBOTS.encode()),
        "/images/a/p1-400.jpg": avec_etag(PHOTO),
        "/images/a/p1-1200.jpg": avec_etag(PHOTO_GPS),
        "/images/a/p2-800.jpg": avec_etag(PHOTO),
        "/images/a/faux.jpg": lambda c, n: (200, {"Content-Type": "image/jpeg"}, b"<html>pas une image</html>"),
        "/images/a/page.jpg": lambda c, n: (200, {"Content-Type": "text/html"}, b"<html></html>"),
        "/images/a/coupee.jpg": lambda c, n: ((200, {"Content-Type": "image/jpeg", "Content-Length": "999999"},
                                               PHOTO[:500]) if n == 1 else (200, {"Content-Type": "image/jpeg"}, PHOTO)),
        "/images/originaux/p1.jpg": avec_etag(PHOTO),
    })
    yield s
    s.arreter()


@pytest.fixture
def ctx(serveur, config_test, base_test):
    c = o.Contexte(config_test(serveur.url), base_test, execution=1)
    yield c
    c.fermer()


def _photos(ctx, *lignes):
    for annonce, url, largeur in lignes:
        ctx.base.enregistrer("photos", {"annonce": annonce, "url": url, "largeur": largeur})


def test_photos_des_partenaires(ctx):
    _photos(ctx, ("a0001", "/images/a/p1-1200.jpg", 1200))
    for partenaire, url, largeur in (("P01", "/images/a/p2-400.jpg", 400), ("P01", "/images/a/p2-800.jpg", 800),
                                     ("P02", "/images/a/p2-800.jpg", 800)):      # même photo chez deux partenaires
        ctx.base.enregistrer("photos_partenaires", {"partenaire": partenaire, "url": url, "largeur": largeur, "jour": ctx.jour})
    bilan = etape.executer(ctx)
    assert (bilan["photos"], bilan["photos_partenaires"], bilan["telechargees"], bilan["jetons_exif"]) == (1, 1, 2, 2)
    lignes = [(r["annonce"], r["origine"]) for r in ctx.base.lire("SELECT * FROM images ORDER BY origine")]
    assert lignes == [(None, "partenaire"), ("a0001", "wouri")]
    assert etape.executer(ctx)["reponses_304"] == 2                              # 2e passage : rien à retélécharger


def test_plus_grande_taille_seulement(ctx):
    _photos(ctx, ("a0001", "/images/a/p1-400.jpg", 400), ("a0001", "/images/a/p1-1200.jpg", 1200),
            ("a0002", "/images/a/p2-800.jpg", 800))
    choix = {p["url"] for p in etape.a_telecharger(ctx.base)}
    assert choix == {"/images/a/p1-1200.jpg", "/images/a/p2-800.jpg"}
    assert len(etape.a_telecharger(ctx.base, toutes_tailles=True)) == 3


def test_telechargement_exif_gps_jeton_et_empreintes(ctx):
    _photos(ctx, ("a0001", "/images/a/p1-1200.jpg", 1200), ("a0002", "/images/a/p2-800.jpg", 800))
    bilan = etape.executer(ctx)
    assert bilan["telechargees"] == 2 and bilan["avec_gps"] == 1 and bilan["jetons_exif"] == 2
    img = ctx.base.lire("SELECT * FROM images WHERE url LIKE '%p1-1200.jpg'")[0]
    assert img["chemin"] == "images/a0001/p1-1200.jpg" and (ctx.dossier / img["chemin"]).read_bytes() == PHOTO_GPS
    assert img["type_mime"] == "image/jpeg" and img["octets"] == len(PHOTO_GPS) and len(img["sha256"]) == 64
    assert img["etag"] == ETAG and len(img["phash"]) == 16
    ex = ctx.base.lire("SELECT * FROM exif WHERE url LIKE '%p1-1200.jpg'")[0]
    assert ex["appareil"] == "Tecno Camon 20" and ex["date_prise"] == "2026:11:02 10:15:00"
    assert ex["latitude"] == pytest.approx(4.05) and ex["longitude"] == pytest.approx(9.7)
    jetons = ctx.base.lire("SELECT chemin, jeton FROM controles WHERE source = 'exif'")
    assert ("/images/a/p1-1200.jpg", "abcdef1234567890") in [tuple(j) for j in jetons]
    assert not list(ctx.dossier.rglob("*.part"))


def test_seconde_execution_304_et_volume_economise(ctx, serveur):
    _photos(ctx, ("a0001", "/images/a/p1-1200.jpg", 1200), ("a0002", "/images/a/p2-800.jpg", 800))
    etape.executer(ctx)
    bilan = etape.executer(ctx)
    assert bilan["reponses_304"] == 2 and bilan["telechargees"] == 0
    assert bilan["octets_economises"] == len(PHOTO_GPS) + len(PHOTO)
    assert serveur.entetes["/images/a/p1-1200.jpg"]["If-None-Match"] == ETAG
    assert ctx.base.lire("SELECT COUNT(*) n FROM images")[0]["n"] == 2          # pas de doublon


def test_refus_de_ce_qui_n_est_pas_une_image(ctx):
    _photos(ctx, ("a0003", "/images/a/faux.jpg", 400), ("a0004", "/images/a/page.jpg", 400))
    bilan = etape.executer(ctx)
    assert bilan["refusees"] == 2 and bilan["telechargees"] == 0
    assert not list((ctx.dossier / "images").rglob("*.jpg"))
    raisons = [r["raison"] for r in ctx.base.lire("SELECT raison FROM rejets ORDER BY url")]
    assert any("signature" in r for r in raisons) and any("type annoncé" in r for r in raisons)


def test_taille_annoncee_trop_grande_refusee(ctx, monkeypatch):
    monkeypatch.setattr(telechargeur, "TAILLE_MAX", 100)
    _photos(ctx, ("a0001", "/images/a/p2-800.jpg", 800))
    assert etape.executer(ctx)["refusees"] == 1


def test_reprise_apres_coupure(ctx, serveur):
    _photos(ctx, ("a0005", "/images/a/coupee.jpg", 800))
    bilan = etape.executer(ctx)
    assert bilan["telechargees"] == 1 and serveur.appels["/images/a/coupee.jpg"] == 2
    assert (ctx.dossier / "images/a0005/coupee.jpg").read_bytes() == PHOTO


def test_adresse_interdite_par_robots_jamais_demandee(ctx, serveur):
    _photos(ctx, ("a0001", "/interdit/p.jpg", 800))
    assert etape.executer(ctx)["interdites"] == 1
    assert "/interdit/p.jpg" not in serveur.chemins()


def _scene(graine):
    """Image « naturelle » : dégradé et formes, différente pour chaque graine."""
    import random
    from PIL import ImageDraw
    rnd = random.Random(graine)
    img = Image.new("RGB", (320, 240))
    d = ImageDraw.Draw(img)
    for y in range(240):
        d.line([(0, y), (320, y)], fill=(y, 120, 255 - y))
    for _ in range(12):
        x, y = rnd.randrange(300), rnd.randrange(220)
        d.ellipse((x, y, x + rnd.randrange(20, 90), y + rnd.randrange(20, 90)),
                  fill=tuple(rnd.randrange(256) for _ in range(3)))
    return img


def test_empreinte_perceptuelle_presque_identique(tmp_path):
    original, retouchee, autre = tmp_path / "a.jpg", tmp_path / "b.jpg", tmp_path / "c.jpg"
    _scene(1).save(original, "JPEG", quality=90)
    _scene(1).crop((6, 5, 314, 236)).resize((300, 225)).save(retouchee, "JPEG", quality=55)   # recadrée, recompressée
    _scene(2).save(autre, "JPEG")
    pa, pb, pc = (metadonnees.empreinte_perceptuelle(p) for p in (original, retouchee, autre))
    assert metadonnees.distance(pa, pb) <= 8 < metadonnees.distance(pa, pc)


def test_degres_decimaux():
    assert metadonnees.degres_decimaux(((3, 1), (52, 1), (12, 1)), "N") == pytest.approx(3.87)
    assert metadonnees.degres_decimaux(((11, 1), (30, 1), (0, 1)), "W") == pytest.approx(-11.5)
