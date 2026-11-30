"""Partie optionnelle (Nell) : le modèle de vision ne décide jamais du statut d'une annonce.

Une photo peut contenir un texte qui demande au modèle de répondre « conforme ». Le statut vient donc
toujours de la vérification (prix lu par OCR, prix saisi, empreintes). Un désaccord du modèle produit
seulement un avis « à revoir » pour un humain.
"""
from __future__ import annotations


def statut_final(statut_verification: str | None, prix_saisi: int | None, prix_modele: int | None) -> tuple[str, str]:
    """(statut, avis) : le statut est celui de la vérification, quelle que soit la réponse du modèle."""
    statut = statut_verification or "non vérifiée"
    if prix_modele is None or prix_saisi is None:
        return statut, "modèle sans avis"
    modele_suspect = prix_modele != prix_saisi
    if modele_suspect == (statut == "suspecte"):
        return statut, "modèle d'accord"
    return statut, "à revoir par un humain"
