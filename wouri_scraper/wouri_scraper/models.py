import re
from typing import Optional

from pydantic import BaseModel, field_validator


class PhotoModel(BaseModel):
    url: str
    largeur: Optional[int] = None


class AnnonceModel(BaseModel):
    id_annonce: str
    titre: str
    isbn: str
    partenaire: str
    prix: float
    etat: str
    description: str = ""
    url: str
    photos: list[PhotoModel] = []

    @field_validator("titre", "partenaire")
    @classmethod
    def non_vide(cls, v):
        v = (v or "").strip()
        if not v:
            raise ValueError("champ vide")
        return v

    @field_validator("isbn")
    @classmethod
    def isbn_valide(cls, v):
        c = re.sub(r"[-\s]", "", v or "")
        if not re.fullmatch(r"\d{9}[\dXx]|\d{13}", c):
            raise ValueError(f"ISBN invalide : {v}")
        return c

    @field_validator("prix")
    @classmethod
    def prix_positif(cls, v):
        if v <= 0:
            raise ValueError("prix <= 0")
        return v

    @field_validator("etat")
    @classmethod
    def etat_valide(cls, v):
        v = (v or "").strip().lower()
        if v not in {"neuf", "bon état", "usé"}:   # à ajuster selon ce qu'affiche le site
            raise ValueError(f"état inconnu : {v}")
        return v