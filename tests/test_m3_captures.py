"""Tests M3 : captures visuelles des fiches annonces."""

import hashlib
import json

from vigie.orchestrateur import Contexte
from tests.serveur_factice import ROBOTS, ServeurFactice


PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d4944415478da63f8cfc0f01f0005000201a5a3e8f4"
    "0000000049454e44ae426082"
)

PAGE = b"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="wouri-controle" content="jetonpage01" data-groupe="G99">
<style>
body { margin: 0; }
.espace { height: 1200px; }
article.annonce { width: 600px; padding: 20px; }
img { display: block; max-width: 400px; }
</style>
</head>
<body>
<article class="annonce" data-id="A0001">
<h1>Le chant du Mont Cameroun</h1>
<img src="/images/principale.png">
<div class="espace"></div>
<div class="galerie-suite" data-annonce="A0001" data-nb="2">
<p class="attente">Autres photos.</p>
</div>
</article>
<script>
const galerie = document.querySelector(".galerie-suite");
const observateur = new IntersectionObserver(async entries => {
    if (!entries.some(e => e.isIntersecting)) return;
    observateur.disconnect();
    const reponse = await fetch("/api/photos");
    const donnees = await reponse.json();
    for (const source of donnees.photos) {
        const image = document.createElement("img");
        image.src = source;
        galerie.appendChild(image);
    }
    galerie.querySelector(".attente")?.remove();
});
observateur.observe(galerie);
</script>
</body>
</html>"""


def test_capture_fiche_et_enregistrement(base_test, config_test):
    from vigie.rendu.captures import executer

    serveur = ServeurFactice({
        "/robots.txt": lambda c, n: (
            200, {"Content-Type": "text/plain"}, ROBOTS.encode()
        ),
        "/fiche/A0001": lambda c, n: (
            200, {"Content-Type": "text/html; charset=utf-8"}, PAGE
        ),
        "/api/photos": lambda c, n: (
            200,
            {"Content-Type": "application/json"},
            json.dumps({
                "photos": ["/images/photo2.png", "/images/photo3.png"]
            }).encode(),
        ),
        "/images/principale.png": lambda c, n: (
            200, {"Content-Type": "image/png"}, PNG
        ),
        "/images/photo2.png": lambda c, n: (
            200, {"Content-Type": "image/png"}, PNG
        ),
        "/images/photo3.png": lambda c, n: (
            200, {"Content-Type": "image/png"}, PNG
        ),
    })

    try:
        config = config_test(serveur.url)
        ctx = Contexte(config, base_test, execution=1, options={"limite": 1})

        base_test.enregistrer("annonces", {
            "id": "A0001",
            "url": serveur.url + "/fiche/A0001",
            "jour": ctx.jour,
        })

        resultat = executer(ctx)

        assert resultat == {"captures": 1}

        fichier = config.dossier_donnees / "captures" / f"A0001-{ctx.jour}.png"
        assert fichier.is_file()
        assert fichier.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

        lignes = base_test.lire(
            "SELECT * FROM captures WHERE annonce = ? AND jour = ?",
            ("A0001", ctx.jour),
        )
        assert len(lignes) == 1

        capture = lignes[0]
        assert capture["chemin"] == f"captures/A0001-{ctx.jour}.png"
        assert capture["sha256"] == hashlib.sha256(fichier.read_bytes()).hexdigest()
        assert capture["url"] == serveur.url + "/fiche/A0001"
        assert capture["navigateur"].startswith("chromium ")

        chemins = serveur.chemins()
        assert "/api/photos" in chemins
        assert "/images/photo2.png" in chemins
        assert "/images/photo3.png" in chemins

        photos = base_test.lire("SELECT url FROM photos WHERE annonce = ?", ("A0001",))
        assert len(photos) >= 2

        photos = base_test.lire("SELECT url FROM photos WHERE annonce = ?", ("A0001",))
        assert len(photos) >= 2

    finally:
        serveur.arreter()
