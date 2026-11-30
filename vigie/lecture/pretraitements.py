"""Volet IA (#16) : prétraitements d'une capture avant l'OCR, comparés sur l'échantillon de référence.

    python -m vigie.lecture.pretraitements       # tableau des taux, et meilleur prétraitement

Chaque prétraitement reçoit la capture (RGB) et renvoie l'image donnée à Tesseract. L'étape lecture utilise
MEILLEUR, celui qui obtient le meilleur taux de prix correctement lus.
"""
from __future__ import annotations

import sys
import time

import numpy as np
from PIL import Image, ImageOps

# --- réglages -------------------------------------------------------------------------
MEILLEUR = "recadrage_bandeau"
FACTEUR = 2                                # agrandissement
ZONE_PHOTO = (0, 0, 600, 440)              # photo principale de la fiche : c'est là que se trouve le bandeau
COLONNE_FICHE = 590                        # la fiche (titre, prix) est à droite de cette abscisse
BANDEAU_MIN = (100, 40)                    # largeur et hauteur minimales d'un bandeau, en pixels
INCLINAISONS = (-3, 2, 0)                  # degrés : essayés dans cet ordre tant que le prix du bandeau n'est pas lu
PRIX_MIN = 100                             # en dessous, ce n'est pas un prix (0 = chiffres perdus par l'OCR)
SEUIL_SOMBRE = 130                         # texte du bandeau : tous les canaux plus sombres (stable de 125 à 155)


def aucun(image: Image.Image) -> Image.Image:
    return image


def agrandissement(image: Image.Image) -> Image.Image:
    return image.resize((image.width * FACTEUR, image.height * FACTEUR), Image.Resampling.LANCZOS)


def seuil_otsu(gris: Image.Image) -> int:
    """Seuil qui sépare le mieux les pixels clairs des pixels foncés (méthode d'Otsu)."""
    histo = np.bincount(np.asarray(gris).ravel(), minlength=256) / (gris.width * gris.height)
    poids, moyenne = np.cumsum(histo), np.cumsum(histo * np.arange(256))
    produit = poids * (1 - poids)
    variance = np.divide((moyenne[-1] * poids - moyenne) ** 2, produit, out=np.zeros(256), where=produit > 1e-9)
    return int(variance.argmax())


def binarisation(image: Image.Image) -> Image.Image:
    gris = ImageOps.grayscale(image)
    seuil = seuil_otsu(gris)
    return gris.point(lambda v: 255 if v > seuil else 0)


def trouver_bandeau(image: Image.Image) -> tuple[int, int, int, int] | None:
    """Rectangle du bandeau promotionnel (fond jaune), ou None."""
    a = np.asarray(image.convert("RGB").crop(ZONE_PHOTO)).astype(int)
    r, v, b = a[..., 0], a[..., 1], a[..., 2]
    jaune = (r > 225) & (v > 170) & (b < 150) & (r - b > 90)
    lignes = np.where(jaune.sum(axis=1) > BANDEAU_MIN[0])[0]
    if len(lignes) < BANDEAU_MIN[1]:
        return None
    colonnes = np.where(jaune[lignes[0]:lignes[-1] + 1].sum(axis=0) > 15)[0]
    return int(colonnes[0]), int(lignes[0]), int(colonnes[-1]) + 1, int(lignes[-1]) + 1


def recadrage_bandeau(image: Image.Image, inclinaison: float = INCLINAISONS[0]) -> Image.Image:
    """Bandeau recadré, redressé et binarisé, posé au-dessus de la fiche. Sans bandeau : la capture entière."""
    boite = trouver_bandeau(image)
    if boite is None:
        return image
    z = image.convert("RGB").crop(boite).rotate(inclinaison, expand=True, fillcolor=(255, 214, 0), resample=Image.Resampling.BICUBIC)
    z = z.resize((z.width * FACTEUR, z.height * FACTEUR), Image.Resampling.LANCZOS)
    bandeau = Image.fromarray(np.where(np.asarray(z).max(axis=2) > SEUIL_SOMBRE, 255, 0).astype("uint8")).convert("RGB")
    fiche = image.convert("RGB").crop((COLONNE_FICHE, 0, image.width, min(ZONE_PHOTO[3], image.height)))
    page = Image.new("RGB", (max(bandeau.width, fiche.width) + 40, bandeau.height + fiche.height + 60), "white")
    page.paste(bandeau, (20, 20))
    page.paste(fiche, (20, bandeau.height + 40))
    return page


PRETRAITEMENTS = {f.__name__: f for f in (aucun, agrandissement, binarisation, recadrage_bandeau)}


def lire(image: Image.Image, nom: str) -> dict:
    """Prix lus sur la capture avec le prétraitement `nom`.

    recadrage_bandeau : tous les bandeaux ne penchent pas du même côté. On essaie plusieurs inclinaisons jusqu'à lire
    un prix de bandeau plausible ; à défaut, on lit la capture entière (une tache jaune n'est pas un bandeau)."""
    from vigie.lecture import ocr
    from vigie.lecture.prix import lire_prix
    if nom != "recadrage_bandeau":
        return lire_prix(ocr.texte(PRETRAITEMENTS[nom](image)))
    if trouver_bandeau(image) is not None:
        for inclinaison in INCLINAISONS:
            prix = lire_prix(ocr.texte(recadrage_bandeau(image, inclinaison)))
            if (prix["bandeau"] or 0) >= PRIX_MIN:
                return prix
    return lire_prix(ocr.texte(image))


def comparer(captures: dict, reference: dict[str, int]) -> list[dict]:
    """Taux de prix correctement lus par prétraitement. `captures` : {annonce: chemin de la capture}."""
    from concurrent.futures import ThreadPoolExecutor

    def prix_lu(annonce, nom):
        with Image.open(captures[annonce]) as img:
            return lire(img.convert("RGB"), nom)["lu"]

    resultats = []
    for nom in PRETRAITEMENTS:
        debut = time.perf_counter()
        with ThreadPoolExecutor(4) as fils:
            lus = dict(zip(reference, fils.map(lambda a: prix_lu(a, nom), reference)))
        faux = {a: lus[a] for a, prix in reference.items() if lus[a] != prix}
        resultats.append({"nom": nom, "justes": len(reference) - len(faux), "echantillon": len(reference), "faux": faux,
                          "duree": time.perf_counter() - debut})
    return resultats


def meilleur(resultats: list[dict]) -> str:
    """Le meilleur taux ; à égalité, le premier de la liste (le plus simple)."""
    return max(resultats, key=lambda r: r["justes"])["nom"]


def en_markdown(resultats: list[dict], reference: dict[str, int]) -> str:
    lignes = ["| Prétraitement | Prix justes | Taux | Erreurs (lu au lieu de vrai) |", "|---|---:|---:|---|"]
    for r in resultats:
        erreurs = ", ".join(f"{a} : {lu} au lieu de {reference[a]}" for a, lu in r["faux"].items()) or "aucune"
        lignes.append(f"| {r['nom']} | {r['justes']}/{r['echantillon']} | {100 * r['justes'] / r['echantillon']:.1f} % | {erreurs} |")
    return "\n".join(lignes)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from vigie.base import Base
    from vigie.config import RACINE, charger_config
    from vigie.lecture import ocr
    from vigie.vision.evaluation import lire_reference
    config = charger_config()
    ocr.configurer(config)
    reference = lire_reference(RACINE / "donnees" / "reference.csv")
    with Base(config.chemin_base) as b:
        captures = {r["annonce"]: config.dossier_donnees / r["chemin"] for r in b.lire(
            "SELECT annonce, chemin FROM captures WHERE jour = (SELECT MAX(jour) FROM captures)")}
    reference = {a: p for a, p in reference.items() if a in captures}
    if not reference:
        print("Aucune annonce de référence parmi les captures (reference.csv concerne le groupe G09).")
        return 1
    resultats = comparer(captures, reference)
    print(en_markdown(resultats, reference))
    print(f"\nMeilleur : {meilleur(resultats)} ; utilisé par la Vigie : {MEILLEUR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
