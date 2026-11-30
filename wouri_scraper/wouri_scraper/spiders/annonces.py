import json
import re
from datetime import date
from urllib.parse import urlparse

import scrapy


# ---------- fonctions pures (testables hors ligne) ----------

def parse_srcset(srcset: str):
    """'a.jpg 400w, b.jpg 800w' -> [('a.jpg', 400), ('b.jpg', 800)]"""
    return [(u, int(w)) for u, w in re.findall(r"(\S+)\s+(\d+)w", srcset or "")]


def largeur_depuis_url(url: str):
    """'/images/a/p123-400.jpg' -> 400 (None si absent)"""
    m = re.search(r"-(\d{2,4})\.\w+$", url)
    return int(m.group(1)) if m else None


def extraire_jsonld(response) -> dict:
    """Retourne le bloc JSON-LD le plus utile (Product/Book), même dans une liste ou un @graph."""
    for bloc in response.css('script[type="application/ld+json"]::text').getall():
        try:
            data = json.loads(bloc)
        except json.JSONDecodeError:
            continue
        candidats = data if isinstance(data, list) else data.get("@graph", [data])
        for c in candidats:
            if isinstance(c, dict) and (c.get("offers") or c.get("name")):
                return c
    return {}


def nettoyer_prix(valeur):
    """'15 500 FCFA' -> 15500.0 ; 15500 -> 15500.0 ; None -> None"""
    if valeur is None:
        return None
    if isinstance(valeur, (int, float)):
        return float(valeur)
    chiffres = re.sub(r"[^\d,.]", "", str(valeur).replace("\u202f", "").replace("\xa0", ""))
    chiffres = chiffres.replace(",", ".")
    try:
        return float(chiffres)
    except ValueError:
        return None


def normaliser_etat(valeur: str) -> str:
    v = (valeur or "").strip().lower()
    if "neuf" in v or "new" in v:
        return "neuf"
    if "bon" in v or "good" in v:
        return "bon état"
    if "usé" in v or "use" in v or "used" in v:
        return "usé"
    return v


def extraire_jeton(response):
    return response.css('meta[name="wouri-controle"]::attr(content)').get()


def extraire_photos(response):
    photos, vues = [], set()

    def ajouter(url, largeur):
        url = response.urljoin(url)
        if url not in vues:
            vues.add(url)
            photos.append({"url": url, "largeur": largeur})

    for el in response.css("main img, main source"):
        srcset = el.attrib.get("srcset") or el.attrib.get("data-srcset")
        if srcset:
            for u, w in parse_srcset(srcset):
                ajouter(u, w)
        src = el.attrib.get("src") or el.attrib.get("data-src")
        if src and not src.startswith("data:"):
            ajouter(src, largeur_depuis_url(src))
    return photos


def construire_annonce(response) -> dict:
    ld = extraire_jsonld(response)
    offres = ld.get("offers")
    offre = offres[0] if isinstance(offres, list) and offres else (offres or {})
    if not isinstance(offre, dict):
        offre = {}
    vendeur = offre.get("seller") or ld.get("brand") or {}
    nom_vendeur = vendeur.get("name") if isinstance(vendeur, dict) else vendeur

    slug = urlparse(response.url).path.rstrip("/").split("/")[-1]
    id_annonce = slug.rsplit("-", 1)[-1].upper()          # 'a0001' -> 'A0001'

    texte_prix = (response.css(".prix::text").get() or "").strip()
    texte_etat = (response.css(".etat::text, [data-etat]::attr(data-etat)").get() or "")

    return {
        "_type": "annonce",
        "id_annonce": id_annonce,
        "titre": (ld.get("name") or response.css("h1::text").get("")).strip(),
        "isbn": str(ld.get("isbn") or response.css(".isbn::text").get("")),
        "partenaire": (nom_vendeur or response.css(".vendeur::text").get("")).strip(),
        "prix": nettoyer_prix(offre.get("price")) or nettoyer_prix(texte_prix),
        "etat": normaliser_etat(str(offre.get("itemCondition") or ld.get("itemCondition") or texte_etat)),
        "description": ld.get("description") or response.css(".description::text").get("").strip(),
        "url": response.url,
        "photos": extraire_photos(response),
    }


# ---------- spider ----------

class AnnoncesSpider(scrapy.Spider):
    name = "annonces"

    async def start(self):
        base = self.settings.get("BASE_URL")
        yield scrapy.Request(f"{base}/annonces/", callback=self.parse_liste)
        yield scrapy.Request(f"{base}/partenaires/", callback=self.parse_partenaires)

    def _controle(self, response):
        jeton = extraire_jeton(response)
        if jeton:
            yield {"_type": "controle", "chemin": urlparse(response.url).path,
                   "jeton": jeton, "jour": date.today().isoformat(), "source": "html"}

    def parse_liste(self, response):
        yield from self._controle(response)
        for href in response.css("li.carte h2 a::attr(href)").getall():
            yield response.follow(href, callback=self.parse_annonce)
        suivant = response.css("nav.pagination a[rel=next]::attr(href)").get()
        if suivant:
            yield response.follow(suivant, callback=self.parse_liste)

    def parse_annonce(self, response):
        yield from self._controle(response)
        yield construire_annonce(response)

    def parse_partenaires(self, response):
        yield from self._controle(response)
        for href in response.css("main a::attr(href)").getall():
            if "/partenaire" in href and href.rstrip("/") != "/partenaires":   # À CONFIRMER
                yield response.follow(href, callback=self.parse_partenaire)

    def parse_partenaire(self, response):
        yield from self._controle(response)
        yield {"_type": "partenaire", "url": response.url,
               "nom": response.css("h1::text").get("").strip()}