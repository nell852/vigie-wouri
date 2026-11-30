"""M4 : téléchargement asynchrone d'une image (asyncio + httpx2, via le client de la mission 1).

Pour chaque image :
- If-None-Match avec l'ETag connu : une image inchangée n'est pas retéléchargée (réponse 304) ;
- type (Content-Type + signature binaire) et taille (Content-Length + octets réellement reçus)
  vérifiés AVANT d'enregistrer : ce qui n'est pas une image est refusé ;
- écriture par blocs dans un fichier temporaire .part, renommé à la fin (jamais de fichier à moitié écrit),
  empreinte SHA-256 calculée pendant l'écriture : l'image n'est jamais entièrement en mémoire ;
- reprise après une erreur temporaire (coupure en cours de transfert) : nouvel essai.
Les 429/503 et erreurs réseau avant la réponse sont déjà gérés par ClientAsync (mission 1).
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import os
from dataclasses import dataclass
from pathlib import Path

import httpx2

log = logging.getLogger("vigie.images")

TYPES_AUTORISES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
TAILLE_MAX = 15 * 1024 * 1024          # 15 Mo : au-delà, refus (une photo d'annonce n'en fait pas autant)
TAILLE_BLOC = 64 * 1024
ESSAIS = 3                             # coupures en cours de transfert
SIGNATURES = {                         # premiers octets de chaque format (« nombre magique »)
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"GIF87a": "image/gif",
    b"GIF89a": "image/gif",
}


class ImageRefusee(Exception):
    """La réponse n'est pas une image acceptable (type, taille ou contenu)."""


@dataclass
class Resultat:
    url: str
    statut: int                 # 200, 304
    chemin: Path | None = None
    octets: int = 0
    sha256: str | None = None
    etag: str | None = None
    type_mime: str | None = None


def type_reel(debut: bytes) -> str | None:
    """Type d'après la signature binaire (le Content-Type annoncé peut mentir)."""
    for signature, type_mime in SIGNATURES.items():
        if debut.startswith(signature):
            return type_mime
    if debut[:4] == b"RIFF" and debut[8:12] == b"WEBP":
        return "image/webp"
    return None


def verifier_entetes(r: httpx2.Response) -> str:
    """Contrôles avant tout enregistrement : Content-Type et Content-Length annoncés."""
    type_mime = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
    if type_mime not in TYPES_AUTORISES:
        raise ImageRefusee(f"type annoncé non autorisé : {type_mime or 'absent'}")
    longueur = r.headers.get("Content-Length")
    if longueur is not None:
        if not longueur.isdigit() or int(longueur) == 0:
            raise ImageRefusee(f"taille annoncée invalide : {longueur}")
        if int(longueur) > TAILLE_MAX:
            raise ImageRefusee(f"taille annoncée {int(longueur)} o > {TAILLE_MAX} o")
    return type_mime


async def _ecrire(r: httpx2.Response, destination: Path, type_annonce: str) -> tuple[int, str]:
    """Écrit le corps par blocs dans destination.part ; renvoie (octets, sha256)."""
    temporaire = destination.with_name(destination.name + ".part")
    empreinte, total, premier = hashlib.sha256(), 0, True
    try:
        with open(temporaire, "wb") as f:
            async for bloc in r.aiter_bytes(TAILLE_BLOC):
                if premier:
                    reel = type_reel(bloc[:16])
                    if reel is None:
                        raise ImageRefusee("le contenu n'est pas une image (signature inconnue)")
                    if reel != type_annonce:
                        log.warning("%s : type annoncé %s mais contenu %s", r.url, type_annonce, reel)
                    premier = False
                total += len(bloc)
                if total > TAILLE_MAX:
                    raise ImageRefusee(f"plus de {TAILLE_MAX} o reçus")
                empreinte.update(bloc)
                f.write(bloc)
        attendu = r.headers.get("Content-Length")
        if attendu and attendu.isdigit() and int(attendu) != total:
            raise httpx2.ReadError(f"transfert incomplet : {total} o reçus sur {attendu}")
        if total == 0:
            raise ImageRefusee("corps vide")
        os.replace(temporaire, destination)                   # renommage atomique
        return total, empreinte.hexdigest()
    finally:
        temporaire.unlink(missing_ok=True)


async def telecharger(client, url: str, destination: Path, etag: str | None = None) -> Resultat:
    """Télécharge une image vers destination. Lève ImageRefusee si ce n'est pas une image acceptable."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    entetes = {"If-None-Match": etag} if etag and destination.exists() else {}
    for essai in range(1, ESSAIS + 1):
        try:
            async with client.stream(url, headers=entetes) as r:
                if r.status_code == 304:
                    return Resultat(url, 304, destination, 0, None, etag)
                if r.status_code != 200:
                    raise ImageRefusee(f"statut HTTP {r.status_code}")
                type_mime = verifier_entetes(r)
                octets, sha = await _ecrire(r, destination, type_mime)
                return Resultat(url, 200, destination, octets, sha, r.headers.get("ETag"), type_mime)
        except (httpx2.TransportError, httpx2.StreamError) as e:      # coupure pendant le transfert
            if essai == ESSAIS:
                raise
            log.warning("%s : %s, nouvel essai (%d/%d)", url, e, essai + 1, ESSAIS)
            await asyncio.sleep(2 * essai)
    raise RuntimeError("inaccessible")
