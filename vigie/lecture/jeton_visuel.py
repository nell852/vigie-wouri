"""M5 : lecture du jeton « Contrôle visuel : XXXXXXXX », visible seulement sur la capture.

Tesseract confond souvent les caractères de ce code : le zéro barré devient @, 6, 8 ou disparaît, 4 devient A.
On procède donc en deux temps :

1. lecture brute par Tesseract, qui laisse des jetons incomplets ou faux ;
2. auto-calibrage : la police est à chasse fixe, on découpe les 8 caractères ; la forme moyenne de chacun des
   16 chiffres hexadécimaux est apprise sur les jetons lus, puis tous les jetons sont relus avec ces 16 formes.
   Les rares erreurs de Tesseract sont noyées dans la moyenne.

Un caractère ambigu (deux formes presque aussi proches) : pas de jeton plutôt qu'un jeton faux.
"""
from __future__ import annotations

import re
from collections import defaultdict

import numpy as np
from PIL import Image, ImageOps

from vigie.lecture import ocr

# --- réglages -------------------------------------------------------------------------
BAS, HAUT, LARGEUR = 20, 50, 420       # bande du jeton : de 50 à 20 px au-dessus du bas de la capture
ENCRE = 55                             # au-dessus : pixel considéré comme écrit (0 = blanc, 255 = noir)
BLOCS_LIBELLE = 15                     # « Contrôle visuel : » = 8 + 6 + 1 caractères
N = 8                                  # caractères du jeton
CASE_L = 14                            # largeur d'une case normalisée
MARGE_MIN = 0.01                       # écart de ressemblance minimal entre les deux meilleures formes
MIN_JETONS = 20                        # en dessous, pas assez d'exemples pour apprendre les formes
OPTIONS = "--psm 7 -c tessedit_char_whitelist=0123456789ABCDEF@"


def bande(image: Image.Image) -> Image.Image:
    return image.convert("L").crop((0, image.height - HAUT, min(LARGEUR, image.width), image.height - BAS))


def _encre(image: Image.Image) -> np.ndarray:
    return 255 - np.asarray(bande(image)).astype(float)


def _blocs(encre: np.ndarray) -> list[tuple[int, int]]:
    """Suites de colonnes écrites : un bloc par caractère, sauf caractères collés."""
    blocs, debut = [], None
    for x, ecrit in enumerate([*(encre > ENCRE).any(axis=0), False]):
        if ecrit and debut is None:
            debut = x
        elif not ecrit and debut is not None:
            blocs.append((debut, x))
            debut = None
    return blocs


def decouper(image: Image.Image) -> list[np.ndarray] | None:
    """Les 8 caractères du jeton, chacun centré dans une case ; None si la ligne n'a pas la forme attendue."""
    encre = _encre(image)
    blocs = _blocs(encre)
    if len(blocs) <= BLOCS_LIBELLE:
        return None
    # « C » ouvre la ligne, « : » en est le 17e caractère : on en déduit la largeur d'un caractère.
    deux_points = sum(blocs[BLOCS_LIBELLE - 1]) / 2
    pas = (deux_points - blocs[0][0] + 0.7) / 16.5
    origine = deux_points + 1.5 * pas
    if origine + N * pas + 2 > encre.shape[1]:
        return None
    coupes = [round(origine) - 1]
    for j in range(1, N):                              # on coupe là où il y a le moins d'encre
        centre = round(origine + j * pas)
        coupes.append(min(range(centre - 2, centre + 3), key=lambda x: (encre[:, x].sum(), abs(x - centre))))
    coupes.append(round(origine + N * pas) + 2)
    cases = []
    for gauche, droite in zip(coupes, coupes[1:]):
        z = encre[:, gauche:droite]
        if not z.sum():
            return None
        case = np.zeros((z.shape[0], CASE_L))
        decalage = round(CASE_L / 2 - (z.sum(axis=0) * np.arange(z.shape[1])).sum() / z.sum())
        for x in range(z.shape[1]):
            if 0 <= x + decalage < CASE_L:
                case[:, x + decalage] = z[:, x]
        cases.append(case.ravel() / (np.linalg.norm(case) or 1))
    return cases


def lecture_brute(image: Image.Image) -> str | None:
    """Jeton lu par Tesseract, ou None si ce n'est pas 8 caractères hexadécimaux."""
    blocs = _blocs(_encre(image))
    if len(blocs) <= BLOCS_LIBELLE:
        return None
    z = bande(image).crop((blocs[BLOCS_LIBELLE - 1][1] + 4, 0, min(blocs[-1][1] + 30, LARGEUR), HAUT - BAS))
    z = ImageOps.autocontrast(z.resize((z.width * 3, z.height * 3), Image.Resampling.LANCZOS))
    lu = ocr.texte(ImageOps.expand(z, 20, 255), OPTIONS)
    lu = re.sub(r"\s", "", lu).replace("@", "0")       # zéro barré
    return lu if re.fullmatch(rf"[0-9A-F]{{{N}}}", lu) else None


def apprendre(exemples: list[tuple[str, list[np.ndarray]]]) -> dict[str, np.ndarray]:
    """Forme moyenne de chaque chiffre hexadécimal, d'après les jetons lus."""
    vues = defaultdict(list)
    for jeton, cases in exemples:
        for caractere, case in zip(jeton, cases):
            vues[caractere].append(case)
    formes = {c: np.mean(v, axis=0) for c, v in vues.items()}
    return {c: f / np.linalg.norm(f) for c, f in formes.items()}


def relire(formes: dict[str, np.ndarray], cases: list[np.ndarray]) -> str | None:
    """Jeton relu avec les formes apprises ; None si un caractère est ambigu."""
    jeton = ""
    for case in cases:
        scores = sorted(((float(case @ f), c) for c, f in formes.items()), reverse=True)
        if len(scores) > 1 and scores[0][0] - scores[1][0] < MARGE_MIN:
            return None
        jeton += scores[0][1]
    return jeton


def relire_tous(bruts: dict[str, str | None], cases: dict[str, list[np.ndarray] | None]) -> dict[str, str | None]:
    """Jeton définitif de chaque annonce, à partir des lectures brutes et des caractères découpés."""
    exemples = [(j, cases[a]) for a, j in bruts.items() if j and cases.get(a)]
    formes = apprendre(exemples)
    if len(exemples) < MIN_JETONS or len(formes) < 16:
        return dict(bruts)                             # trop peu d'exemples : on garde la lecture brute
    return {a: relire(formes, cases[a]) if cases.get(a) else j for a, j in bruts.items()}
