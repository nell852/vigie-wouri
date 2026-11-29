"""Configuration de la Vigie, lue dans le fichier .env (jamais versionné).

Ordre de priorité : variable d'environnement > fichier .env > valeur par défaut.
Rien n'est écrit en dur : en soutenance, changer WOURI_GROUPE et relancer suffit.
"""
from __future__ import annotations

import os
import platform
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent


class ConfigIncomplete(RuntimeError):
    """Une variable obligatoire manque dans le .env."""


@dataclass(frozen=True)
class Config:
    base_url: str
    groupe: str
    mot_de_passe: str
    courriel: str
    commons_api_url: str = "https://commons.wikimedia.org/w/api.php"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_modele: str = "qwen3-vl:2b"
    tesseract_cmd: str = ""
    dossier_donnees: Path = RACINE / "donnees"
    dossier_journaux: Path = RACINE / "journaux"

    @property
    def chemin_base(self) -> Path:
        return self.dossier_donnees / "vigie.db"

    @property
    def user_agent_wouri(self) -> str:
        # Format imposé par l'énoncé : VigieWouri/1.0 (+CODE_GROUPE; courriel)
        return f"VigieWouri/1.0 (+{self.groupe}; {self.courriel})"

    @property
    def user_agent_commons(self) -> str:
        # Politique Wikimedia : <outil>/<version> (<contact>) <bibliothèque>/<version>
        return (f"VigieWouri/1.0 (contact: {self.courriel}; student project KEYCE {self.groupe}) "
                f"Python/{platform.python_version()}")


def charger_config(fichier_env: str | Path | None = None) -> Config:
    """Lit le .env (à la racine du dépôt par défaut) et renvoie la configuration."""
    load_dotenv(fichier_env or RACINE / ".env", override=False)

    def lire(nom: str, defaut: str = "") -> str:
        return os.environ.get(nom, defaut).strip()

    manquantes = [n for n in ("WOURI_BASE_URL", "WOURI_GROUPE", "VIGIE_COURRIEL") if not lire(n)]
    if manquantes:
        raise ConfigIncomplete(f"Variables manquantes dans .env : {', '.join(manquantes)} (voir .env.example)")

    return Config(
        base_url=lire("WOURI_BASE_URL").rstrip("/"),
        groupe=lire("WOURI_GROUPE").upper(),
        mot_de_passe=lire("WOURI_MOT_DE_PASSE"),
        courriel=lire("VIGIE_COURRIEL"),
        commons_api_url=lire("COMMONS_API_URL", Config.commons_api_url),
        ollama_url=lire("OLLAMA_URL", Config.ollama_url).rstrip("/"),
        ollama_modele=lire("OLLAMA_MODELE", Config.ollama_modele),
        tesseract_cmd=lire("TESSERACT_CMD"),
        dossier_donnees=Path(lire("VIGIE_DOSSIER_DONNEES") or RACINE / "donnees"),
        dossier_journaux=Path(lire("VIGIE_DOSSIER_JOURNAUX") or RACINE / "journaux"),
    )
