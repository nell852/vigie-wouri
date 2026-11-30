import json
import re
from datetime import date
from urllib.parse import urljoin, urlparse

import scrapy


# ---------- fonctions pures (testables hors ligne) ----------

def parse_srcset(srcset: str):
    """'a.jpg 400w, b.jpg 800w' -> [('a.jpg', 400), ('b.jpg', 800)]"""
    return [(u, int(w)) for u, w in re.findall(r"(\S+)\s+(\d+)w", srcset or "")]


def largeur_depuis_url(url: str):
    """'/images/a/p123-400.jpg' -> 400 (None si absent)"""
    m = re.search(r"-(\d{2,4})\.\w+$", url)
    return int(m.group(1)) if m else None


def chemin_complet(url: str) -> str:
    """'http://h/annonces/?page=2' -> '/annonces/?page=2' (la requête fait partie du chemin)."""
    u = urlparse(url)
    return u.path + (f"?{u.query}" if u.query else "")


def extraire_jsonld(response) -> dict:
    """Retourne le bloc JSON-LD le plus utile, même dans une liste ou un @graph."""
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
    if "usé" in v or "used" in v:
        return "usé"
    return v


def extraire_jeton(response):
    return response.css('meta[name="wouri-controle"]::attr(content)').get()


def extraire_photos(response, selecteur="main img, main source"):
    photos, vues = [], set()

    def ajouter(url, largeur):
        url = response.urljoin(url)
        if url not in vues:
            vues.add(url)
            photos.append({"url": url, "largeur": largeur})

    for el in response.css(selecteur):
        srcset = el.attrib.get("srcset") or el.attrib.get("data-srcset")
        if srcset:
            for u, w in parse_srcset(srcset):
                ajouter(u, w)
        src = el.attrib.get("src") or el.attrib.get("data-src")
        if src and not src.startswith("data:"):
            ajouter(src, largeur_depuis_url(src))
    return photos


def photos_depuis_api(data, base_url: str):
    """Réponse JSON de /api/annonces/<id>/photos -> liste {url, largeur}.
    Forme : {"photos": [{"src":..., "srcset":..., "rang":...}], "controle": "..."}"""
    photos, vues = [], set()

    def ajouter(url, largeur):
        url = urljoin(base_url, url)
        if url not in vues:
            vues.add(url)
            photos.append({"url": url, "largeur": largeur})

    liste = data.get("photos", []) if isinstance(data, dict) else []
    for p in liste:
        if not isinstance(p, dict):
            continue
        for u, w in parse_srcset(p.get("srcset") or ""):
            ajouter(u, w)
        src = p.get("src")
        if src:
            ajouter(src, largeur_depuis_url(src))
    return photos


def controle_depuis_api(data, url: str):
    """Jeton présent dans la réponse JSON de l'API des photos (champ 'controle')."""
    jeton = data.get("controle") if isinstance(data, dict) else None
    if not jeton:
        return None
    return {"_type": "controle", "chemin": chemin_complet(url), "jeton": str(jeton),
            "jour": date.today().isoformat(), "source": "api"}


def construire_annonce(response) -> dict:
    ld = extraire_jsonld(response)
    offres = ld.get("offers")
    offre = offres[0] if isinstance(offres, list) and offres else (offres or {})
    if not isinstance(offre, dict):
        offre = {}
    vendeur = offre.get("seller") or ld.get("brand") or {}
    nom_vendeur = vendeur.get("name") if isinstance(vendeur, dict) else vendeur

    slug = urlparse(response.url).path.rstrip("/").split("/")[-1]
    id_annonce = slug.rsplit("-", 1)[-1].lower()          # 'a0001' : minuscules, convention du groupe

    texte_prix = (response.css(".prix::text").get() or "").strip()
    texte_etat = (response.css(".etat::text, [data-etat]::attr(data-etat)").get() or "")

    return {
        "_type": "annonce",
        "id_annonce": id_annonce,
        "titre": (ld.get("name") or response.css("h1::text").get("")).strip(),
        "isbn": str(ld.get("isbn") or response.css("table.details td::text").get("")),
        "partenaire": (nom_vendeur or response.css(".vendeur a::text").get("")).strip(),
        "prix": nettoyer_prix(offre.get("price")) or nettoyer_prix(texte_prix),
        "etat": normaliser_etat(str(offre.get("itemCondition") or ld.get("itemCondition") or texte_etat)),
        "description": ld.get("description") or response.css(".description::text").get("").strip(),
        "url": response.url,
        "photos": extraire_photos(response),
    }


def construire_partenaire(response) -> dict:
    sel = "section.partenaire"
    adresse = (response.css(f"{sel} .adresse::text").get() or "").strip()
    m_date = re.search(r"\d{4}-\d{2}-\d{2}", response.css(f"{sel} .depuis::text").get() or "")
    m_nb = re.search(r"\d+", response.css(f"{sel} .nb-annonces::text").get() or "")
    return {
        "_type": "partenaire",
        "url": response.url,
        "id_partenaire": response.css(f"{sel}::attr(data-id)").get() or "",
        "nom": (response.css("h1::text").get() or "").strip(),
        "adresse": adresse,
        "ville": adresse.split(",")[-1].strip() if adresse else "",
        "depuis": m_date.group(0) if m_date else None,
        "nb_annonces": int(m_nb.group(0)) if m_nb else None,
        "description": (response.css(f"{sel} > p:not([class])::text").get() or "").strip(),
        "photos": extraire_photos(response, ".photos-ville img"),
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
            yield {"_type": "controle", "chemin": chemin_complet(response.url),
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
        annonce = construire_annonce(response)
        yield annonce

        # Suite de la galerie : l'API que annonce.js appelle au défilement
        id_api = response.css("div.galerie-suite::attr(data-annonce)").get()
        if id_api:
            yield response.follow(
                f"/api/annonces/{id_api}/photos",
                callback=self.parse_photos_suite,
                cb_kwargs={"id_annonce": annonce["id_annonce"]},
                headers={"Accept": "application/json"},
            )

        lien = response.css("p.vendeur a::attr(href)").get()
        if lien:                                   # le filtre de doublons évite les revisites
            yield response.follow(lien, callback=self.parse_partenaire)

    def parse_photos_suite(self, response, id_annonce):
        try:
            data = response.json()
        except ValueError:
            self.logger.warning("Réponse non JSON pour %s", response.url)
            return
        controle = controle_depuis_api(data, response.url)
        if controle:
            yield controle
        photos = photos_depuis_api(data, response.url)
        if photos:
            yield {"_type": "photos", "id_annonce": id_annonce, "photos": photos}

    def parse_partenaires(self, response):
        yield from self._controle(response)
        for href in response.css("ul.partenaires li a::attr(href)").getall():
            yield response.follow(href, callback=self.parse_partenaire)

    def parse_partenaire(self, response):
        yield from self._controle(response)
        yield construire_partenaire(response)