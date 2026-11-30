"""Extraction des prix depuis le texte lu par l'OCR sur une capture."""
import re

NOMBRE = r"(\d[\d .\u00a0]*\d|\d)"
BANDEAU = re.compile(r"PROM[O0]\D{0,20}?" + NOMBRE + r"\s*FCFA", re.IGNORECASE | re.DOTALL)
AFFICHE = re.compile(r"Prix\s*:\s*" + NOMBRE + r"\s*FCFA", re.IGNORECASE)


def en_entier(texte: str) -> int:
    """21.000 ou 21 000 ou 21000 donnent 21000."""
    return int(re.sub(r"\D", "", texte))


def lire_prix(texte: str) -> dict:
    """Renvoie le prix du bandeau (ou None), le prix affiche (ou None) et le prix lu retenu."""
    bandeau = BANDEAU.search(texte)
    affiche = AFFICHE.search(texte)
    prix_bandeau = en_entier(bandeau.group(1)) if bandeau else None
    prix_affiche = en_entier(affiche.group(1)) if affiche else None
    retenu = prix_bandeau if prix_bandeau is not None else prix_affiche
    return {"bandeau": prix_bandeau, "affiche": prix_affiche, "lu": retenu}
