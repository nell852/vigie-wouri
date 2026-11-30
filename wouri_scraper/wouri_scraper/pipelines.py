# Pipelines de la mission 2 : validation Pydantic, puis écriture dans la base COMMUNE
# (vigie/base/schema.sql). Aucun schéma propre à ce projet.
import json
import logging

from pydantic import ValidationError
from scrapy import signals
from scrapy.exceptions import DropItem

from .entrepot import fermer_base, obtenir_base          # ajoute aussi la racine au sys.path
from .models import AnnonceModel
from vigie.base.db import aujourd_hui, maintenant        # noqa: E402

log = logging.getLogger(__name__)


class ValidationPipeline:
    """Valide chaque annonce ; les rejets vont dans la table `rejets`."""

    def __init__(self, base):
        self.base = base

    @classmethod
    def from_crawler(cls, crawler):
        return cls(obtenir_base(crawler.settings.get("DB_PATH")))

    def process_item(self, item, spider=None):
        if item.get("_type") != "annonce":
            return item
        try:
            m = AnnonceModel(**{k: v for k, v in item.items() if k != "_type"})
        except ValidationError as e:
            raison = "; ".join(
                f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors())
            self.base.enregistrer("rejets", {
                "source": "scrapy", "url": item.get("url") or "?", "raison": raison,
                "donnees": json.dumps(item, ensure_ascii=False, default=str),
                "jour": aujourd_hui(), "date": maintenant()})
            log.warning("REJET %s : %s", item.get("url"), raison)
            raise DropItem(f"annonce invalide : {item.get('url')}")
        return {"_type": "annonce", **m.model_dump()}


class SQLitePipeline:
    """Écrit annonces, photos, jetons et partenaires dans la base commune.
    `base.enregistrer` fait un upsert sur la clé d'unicité : pas de doublon à la 2e exécution."""

    def __init__(self, base, chemin=None):
        self.base = base
        self.chemin = chemin

    @classmethod
    def from_crawler(cls, crawler):
        chemin = crawler.settings.get("DB_PATH")
        p = cls(obtenir_base(chemin), chemin)
        crawler.signals.connect(p.fermer, signal=signals.spider_closed)
        return p

    def fermer(self, spider=None):
        fermer_base(self.chemin)

    def _photos(self, annonce, photos, source):
        for p in photos:
            self.base.enregistrer("photos", {
                "annonce": annonce, "url": p["url"], "largeur": p["largeur"],
                "source": source, "jour": aujourd_hui()})

    def process_item(self, item, spider=None):
        t = item.get("_type")
        jour, maint = aujourd_hui(), maintenant()
        if t == "annonce":
            self.base.enregistrer("annonces", {
                "id": item["id_annonce"], "titre": item["titre"], "isbn": item["isbn"],
                "partenaire": item["partenaire"], "prix": int(round(item["prix"])),
                "etat": item["etat"], "description": item["description"],
                "url": item["url"], "date_collecte": maint, "jour": jour})
            self._photos(item["id_annonce"], item["photos"], "scrapy")
        elif t == "photos":
            self._photos(item["id_annonce"], item["photos"], "api")
        elif t == "controle":
            self.base.enregistrer_jeton(item["chemin"], item["jeton"], item["source"], item["jour"])
        elif t == "partenaire":
            self.base.enregistrer("partenaires", {
                "id": item.get("id_partenaire") or item["url"], "nom": item["nom"],
                "ville": item.get("ville"), "url": item["url"],
                "description": item.get("description"),
                "date_collecte": maint, "jour": jour})
        else:
            log.warning("Type d'item non géré : %r", t)
        return item