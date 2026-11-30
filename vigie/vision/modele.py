"""Partie optionnelle : réponse attendue du modèle de vision, imposée par schéma et validée par Pydantic."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ReponseVision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titre_lu: str = Field(min_length=1, max_length=200)
    prix_affiche: int | None = Field(ge=100, le=1_000_000)       # FCFA ; None si aucun prix lisible
    bandeau_promo: bool
    personne: bool
