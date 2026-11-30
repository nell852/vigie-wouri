"""M4 : empreinte perceptuelle et métadonnées EXIF d'une image enregistrée.

- Empreinte perceptuelle (pHash, 64 bits) : deux photos presque identiques (recadrées, recompressées,
  légèrement retouchées) ont des empreintes proches ; la distance de Hamming entre deux pHash
  sert à repérer les doublons (mission 5).
- EXIF : appareil (Make + Model), date de prise de vue, position GPS convertie en degrés décimaux,
  et le jeton de contrôle que le site place dans ImageDescription (« controle=... »).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import imagehash
from PIL import ExifTags, Image

_JETON = re.compile(r"controle\s*[=:]\s*([0-9a-fA-F]{6,})")


def empreinte_perceptuelle(chemin: Path) -> str:
    with Image.open(chemin) as img:
        return str(imagehash.phash(img))


def distance(phash_a: str, phash_b: str) -> int:
    """Distance de Hamming entre deux empreintes (0 = identiques ; ≤ 8 environ = presque identiques)."""
    return imagehash.hex_to_hash(phash_a) - imagehash.hex_to_hash(phash_b)


def _rationnel(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError, ZeroDivisionError):
        num, den = v
        return num / den if den else 0.0


def degres_decimaux(dms, reference: str) -> float | None:
    """((d, m, s), 'S'/'W') -> degrés décimaux signés."""
    try:
        d, m, s = (_rationnel(x) for x in dms)
    except (TypeError, ValueError):
        return None
    valeur = d + m / 60 + s / 3600
    return round(-valeur if (reference or "").upper() in ("S", "W") else valeur, 6)


def _lisible(v):
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="replace").strip("\x00 ")
    if isinstance(v, (tuple, list)):
        return [_lisible(x) for x in v]
    try:
        json.dumps(v)
        return v
    except TypeError:
        return str(v)


def lire_exif(chemin: Path) -> dict:
    """{appareil, date_prise, latitude, longitude, jeton, brut} (None si absent)."""
    with Image.open(chemin) as img:
        ex = img.getexif()
        brut = {ExifTags.TAGS.get(k, str(k)): _lisible(v) for k, v in ex.items()
                if k not in (ExifTags.IFD.Exif, ExifTags.IFD.GPSInfo)}
        details = ex.get_ifd(ExifTags.IFD.Exif)
        brut.update({ExifTags.TAGS.get(k, str(k)): _lisible(v) for k, v in details.items()})
        gps = {ExifTags.GPSTAGS.get(k, str(k)): v for k, v in ex.get_ifd(ExifTags.IFD.GPSInfo).items()}
    lat = lon = None
    if "GPSLatitude" in gps and "GPSLongitude" in gps:
        lat = degres_decimaux(gps["GPSLatitude"], gps.get("GPSLatitudeRef", "N"))
        lon = degres_decimaux(gps["GPSLongitude"], gps.get("GPSLongitudeRef", "E"))
        brut["GPS"] = {k: _lisible(v) for k, v in gps.items()}
    appareil = " ".join(str(brut[k]).strip() for k in ("Make", "Model") if brut.get(k)) or None
    date_prise = brut.get("DateTimeOriginal") or brut.get("DateTime")
    jeton = None
    for cle in ("ImageDescription", "UserComment", "XPComment", "Artist"):
        m = _JETON.search(str(brut.get(cle, "")))
        if m:
            jeton = m.group(1)
            break
    return {"appareil": appareil, "date_prise": date_prise, "latitude": lat, "longitude": lon,
            "jeton": jeton, "brut": brut}
