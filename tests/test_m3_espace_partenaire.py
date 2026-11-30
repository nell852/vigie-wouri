import pytest
from vigie.rendu.espace_partenaire import lire_jeton_connexion, ErreurConnexion

def test_lire_jeton_connexion():
    html = '<form><input type="hidden" name="csrf" value="abc123"><input name="identifiant"></form>'
    assert lire_jeton_connexion(html) == "abc123"

def test_jeton_absent():
    with pytest.raises(ErreurConnexion):
        lire_jeton_connexion("<form></form>")