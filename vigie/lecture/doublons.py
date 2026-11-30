"""M5 : photos presque identiques entre deux annonces différentes (empreinte perceptuelle de la mission 4).

SEUIL = 8, vérifié à l'œil le 30/11 : les 8 paires à distance 0 à 8 sont bien la même photo (recadrée, éclaircie
ou recompressée) ; les paires suivantes (distance 10) montrent deux livres différents.
"""
from __future__ import annotations

from itertools import combinations

SEUIL = 8


def ecart_bits(phash_a: str, phash_b: str) -> int:
    """Distance de Hamming entre deux empreintes : nombre de bits différents sur 64."""
    return (int(phash_a, 16) ^ int(phash_b, 16)).bit_count()


def paires(images: list[dict], seuil: int = SEUIL) -> list[dict]:
    """Photos proches appartenant à deux annonces différentes. `images` : dicts annonce, url, phash."""
    trouvees = []
    for a, b in combinations(sorted(images, key=lambda i: (i["annonce"], i["url"])), 2):
        if a["annonce"] == b["annonce"]:
            continue                                  # deux vues du même livre : normal
        d = ecart_bits(a["phash"], b["phash"])
        if d <= seuil:
            trouvees.append({"url_a": a["url"], "url_b": b["url"], "annonce_a": a["annonce"],
                             "annonce_b": b["annonce"], "distance": d})
    return trouvees
