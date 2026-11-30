# Pipelines de la collecte Scrapy (M2, Evra).
# Tout est enregistré dans la base COMMUNE de la Vigie (vigie/base/schema.sql) avec db.enregistrer,
# qui évite les doublons (2e exécution le même jour = mise à jour, pas de nouvelle ligne).

import logging
import sys
from pathlib import Path

from pydantic import ValidationError
from scrapy.exceptions import DropItem

from .models import AnnonceModel

# racine du dépôt : pipelines.py est dans vigie-wouri/wouri_scraper/wouri_scraper/
RACINE = Path(__file__).resolve().parents[2]
if str(RACINE) not in sys.path:            # Scrapy tourne depuis wouri_scraper/ : rendre « vigie » importable
    sys.path.insert(0, str(RACINE))

from vigie.base import db                               # noqa: E402
from vigie.base.db import aujourd_hui, maintenant       # noqa: E402

rejets = logging.getLogger("rejets")


class ValidationPipeline:
    """Valide chaque annonce avec Pydantic ; les rejets vont dans donnees/rejets.log et la table rejets."""

    def __init__(self):
        dossier = RACINE / "donnees"
        dossier.mkdir(exist_ok=True)
        if not rejets.handlers:
            rejets.addHandler(
                logging.FileHandler(dossier / "rejets.log", encoding="utf-8"))
        rejets.setLevel(logging.INFO)
        rejets.propagate = True

    def process_item(self, item, spider=None):
        if item.get("_type") != "annonce":
            return item
        try:
            m = AnnonceModel(**{k: v for k, v in item.items() if k != "_type"})
        except ValidationError as e:
            rejets.warning("REJET %s : %s", item.get("url"), e.errors())
            db.enregistrer("rejets", {"source": "scrapy", "url": item.get("url") or "?",
                                      "raison": str(e.errors())[:500], "jour": aujourd_hui(), "date": maintenant()})
            raise DropItem(f"annonce invalide : {item.get('url')}")
        return {"_type": "annonce", **m.model_dump()}


class SQLitePipeline:
    """Enregistre annonces, photos, jetons de contrôle et partenaires dans la base commune."""

    TYPES_CONNUS = {"annonce", "photos", "controle", "partenaire"}

    def _photos(self, annonce, photos, source):
        for p in photos:
            db.enregistrer("photos", {"annonce": annonce, "url": p["url"], "largeur": p["largeur"],
                                      "source": source, "jour": aujourd_hui()})

    def process_item(self, item, spider=None):
        t = item.get("_type")
        if t not in self.TYPES_CONNUS:
            # un type inconnu ne doit plus passer en silence
            logging.getLogger(__name__).warning("Type d'item non géré : %r", t)
            return item

        if t == "annonce":
            db.enregistrer("annonces", {
                "id": item["id_annonce"], "titre": item["titre"], "isbn": item["isbn"],
                "partenaire": item["partenaire"], "prix": int(item["prix"]), "etat": item["etat"],
                "description": item["description"], "url": item["url"],
                "date_collecte": maintenant(), "jour": aujourd_hui()})
            self._photos(item["id_annonce"], item["photos"], "scrapy")
        elif t == "photos":
            self._photos(item["id_annonce"], item["photos"], "api")
        elif t == "controle":
            db.enregistrer_jeton(item["chemin"], item["jeton"], item["source"], item["jour"])
        elif t == "partenaire":
            ident = item.get("id_partenaire") or item["url"].rstrip("/").rsplit("/", 1)[-1]
            db.enregistrer("partenaires", {
                "id": ident, "nom": item["nom"], "url": item["url"], "ville": item.get("ville"),
                "adresse": item.get("adresse"), "depuis": item.get("depuis"),
                "nb_annonces": item.get("nb_annonces"), "description": item.get("description"),
                "date_collecte": maintenant(), "jour": aujourd_hui()})
            for p in item.get("photos", []):
                db.enregistrer("photos_partenaires", {"partenaire": ident, "url": p["url"],
                                                      "largeur": p["largeur"], "jour": aujourd_hui()})
        return item
