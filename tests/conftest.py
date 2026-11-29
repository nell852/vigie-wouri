"""Fixtures communes du groupe : configuration de test et base SQLite temporaire (jamais la vraie base)."""
import pytest

from vigie.base import Base, db
from vigie.config import Config


@pytest.fixture
def config_test(tmp_path):
    """Configuration factice : aucun .env lu, dossiers dans un répertoire temporaire."""
    def fabrique(base_url="http://127.0.0.1:9"):
        return Config(base_url=base_url, groupe="G99", mot_de_passe="vigie2026", courriel="test@example.org",
                      dossier_donnees=tmp_path / "donnees", dossier_journaux=tmp_path / "journaux")
    return fabrique


@pytest.fixture
def base_test(tmp_path):
    """Base SQLite vide, utilisée aussi comme base par défaut du module db pendant le test."""
    b = Base(tmp_path / "test.db")
    db.utiliser(b)
    yield b
    db.utiliser(None)
    b.fermer()
