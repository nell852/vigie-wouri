"""Test minimal : le paquet vigie s'importe (garde la CI verte tant que les modules arrivent)."""
import importlib

import pytest


@pytest.mark.parametrize("module", ["vigie", "vigie.collecte", "vigie.base", "vigie.scrapy_wouri", "vigie.rendu",
                                    "vigie.lecture", "vigie.rapport", "vigie.images", "vigie.commons",
                                    "vigie.securite", "vigie.exploitation", "vigie.vision"])
def test_import(module):
    importlib.import_module(module)
