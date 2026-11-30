"""Captures visuelles des fiches annonces (M3)."""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from urllib.parse import urljoin

from vigie.collecte.navigateur import aller, description, navigateur

log = logging.getLogger(__name__)


def _charger_galerie(page) -> None:
    """Fait défiler la fiche jusqu'en bas, puis attend la fin des chargements."""
    page.locator("article.annonce").wait_for(state="visible")
    hauteur_precedente = -1
    stabilite = 0
    for _ in range(40):
        page.evaluate("window.scrollBy(0, window.innerHeight)")
        page.wait_for_timeout(350)
        hauteur = page.evaluate("document.body.scrollHeight")
        en_bas = page.evaluate(
            "window.scrollY + window.innerHeight >= document.body.scrollHeight - 2"
        )
        if en_bas and hauteur == hauteur_precedente:
            stabilite += 1
        else:
            stabilite = 0
        hauteur_precedente = hauteur
        if stabilite >= 3:
            break
    page.wait_for_load_state("networkidle")
    page.wait_for_function(
        """() => Array.from(
            document.querySelectorAll("article.annonce img")
        ).every(img => img.complete)""",
        timeout=30000,
    )


def _lire_photos(page) -> dict:
    """Adresses absolues des images de la fiche, avec leur largeur si connue."""
    brutes = page.eval_on_selector_all(
        "article.annonce img",
        "els => els.map(e => [e.getAttribute('src') || '', "
        "e.getAttribute('srcset') || '', e.naturalWidth])",
    )
    photos: dict = {}
    for src, srcset, largeur_naturelle in brutes:
        candidats = []
        for morceau in srcset.split(","):
            parties = morceau.strip().split()
            if not parties:
                continue
            largeur = None
            if len(parties) > 1 and parties[1].endswith("w") and parties[1][:-1].isdigit():
                largeur = int(parties[1][:-1])
            candidats.append((parties[0], largeur))
        if src:
            candidats.append((src, largeur_naturelle or None))
        for adresse, largeur in candidats:
            url = urljoin(page.url, adresse)
            photos.setdefault(url, largeur)
            if photos[url] is None:
                photos[url] = largeur
    return photos


def executer(ctx) -> dict:
    """Capture les fiches du jour et enregistre leurs métadonnées."""
    annonces = ctx.base.lire(
        "SELECT id, url FROM annonces WHERE jour = ? ORDER BY id",
        (ctx.jour,),
    )
    if not annonces:
        raise RuntimeError("Aucune annonce disponible pour ce jour : lancer d'abord la collecte.")

    limite = ctx.options.get("limite")
    if limite is not None:
        limite = int(limite)
        if limite < 1:
            raise ValueError("La limite de captures doit être supérieure à zéro.")
        annonces = annonces[:limite]

    log.info("%d fiche(s) à capturer", len(annonces))
    nombre = 0
    echecs = 0

    with navigateur(ctx.config, ctx.base) as page:
        navigateur_utilise = description(page)
        for annonce in annonces:
            identifiant = annonce["id"]
            url = annonce["url"]
            log.info("Capture de %s : %s", identifiant, url)
            try:
                aller(page, url)
                _charger_galerie(page)
                fichier = ctx.chemin("captures", f"{identifiant}-{ctx.jour}.png")
                page.locator("article.annonce").screenshot(path=str(fichier))
                empreinte = hashlib.sha256(fichier.read_bytes()).hexdigest()
                chemin_relatif = fichier.relative_to(ctx.dossier).as_posix()
                ctx.base.enregistrer("captures", {
                    "annonce": identifiant,
                    "chemin": chemin_relatif,
                    "sha256": empreinte,
                    "date": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "url": url,
                    "navigateur": navigateur_utilise,
                    "jour": ctx.jour,
                })
                nombre += 1
            except Exception:
                echecs += 1
                log.exception("Capture impossible pour %s", identifiant)
                continue
            try:
                for adresse, largeur in _lire_photos(page).items():
                    ctx.base.enregistrer("photos", {
                        "annonce": identifiant, "url": adresse, "largeur": largeur,
                    })
            except Exception:
                log.exception("Photos non enregistrées pour %s", identifiant)

    if nombre == 0:
        raise RuntimeError(f"Aucune capture réussie ({echecs} échec(s)).")
    return {"captures": nombre}
