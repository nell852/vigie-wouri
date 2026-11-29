"""Règles de collecte responsable : fonctions pures, sans réseau (faciles à tester et à modifier).

Les constantes ci-dessous sont les réglages de politesse de la Vigie : c'est ici qu'on les change.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

# Requêtes simultanées au plus, par source (l'énoncé impose au plus 3 pour Commons).
LIMITES_SIMULTANEES = {"wouri": 4, "commons": 3, "autre": 2}
# Délai minimal entre deux requêtes d'une même source, en secondes.
# Pour Wouri, le Crawl-delay du robots.txt le remplace (DELAI_WOURI_PAR_DEFAUT s'il n'y en a pas).
DELAI_WOURI_PAR_DEFAUT = 1.0
DELAIS_MIN = {"commons": 0.1, "autre": 0.5}
# Statuts qui méritent un nouvel essai, et nombre d'essais au total.
STATUTS_A_REESSAYER = {429, 500, 502, 503, 504}
ESSAIS_MAX = 4
# Sans Retry-After après 429/503 : au moins 5 s (énoncé), puis on double à chaque essai.
ATTENTE_MIN_SANS_RETRY_AFTER = 5.0
# Au-delà, on abandonne plutôt que de bloquer la Vigie pendant des heures.
ATTENTE_MAX = 300.0
# Domaines rattachés à Wikimedia Commons (l'API et les miniatures sur upload.wikimedia.org).
DOMAINES_COMMONS = ("wikimedia.org", "wikipedia.org")


def source_de(url: str, base_url_wouri: str) -> str:
    """Rattache une adresse à une source : wouri, commons ou autre."""
    hote = (urlsplit(url).hostname or "").lower()
    if hote and hote == (urlsplit(base_url_wouri).hostname or "").lower() \
            and urlsplit(url).port == urlsplit(base_url_wouri).port:
        return "wouri"
    if any(hote == d or hote.endswith("." + d) for d in DOMAINES_COMMONS):
        return "commons"
    return "autre"


def chemin_et_requete(url: str) -> str:
    """/annonces/?page=2 : la clé utilisée par le site pour calculer ses jetons de contrôle."""
    parties = urlsplit(url)
    return (parties.path or "/") + (f"?{parties.query}" if parties.query else "")


def duree_retry_after(valeur: str | None, maintenant: datetime | None = None) -> float | None:
    """Durée en secondes indiquée par Retry-After (nombre de secondes ou date HTTP), None si absente."""
    if not valeur:
        return None
    valeur = valeur.strip()
    try:
        return max(0.0, float(valeur))
    except ValueError:
        pass
    try:
        quand = parsedate_to_datetime(valeur)
    except (TypeError, ValueError):
        return None
    if quand.tzinfo is None:
        quand = quand.replace(tzinfo=timezone.utc)
    return max(0.0, (quand - (maintenant or datetime.now(timezone.utc))).total_seconds())


def attente_apres_refus(statut: int | None, retry_after: str | None, essai: int) -> float:
    """Attente avant de réessayer après un statut refusé (ou une erreur réseau, statut None).

    - Retry-After présent : on attend exactement la durée indiquée ;
    - sinon : au moins 5 s, doublées à chaque essai (5, 10, 20...).
    """
    indique = duree_retry_after(retry_after)
    if indique is not None and statut in (429, 503):
        return indique
    return ATTENTE_MIN_SANS_RETRY_AFTER * (2 ** max(0, essai - 1))


def crawl_delay(texte_robots: str, user_agent: str) -> float | None:
    """Crawl-delay (ou Request-rate) applicable à notre User-Agent, décimales acceptées.

    urllib.robotparser ignore les valeurs décimales (« Crawl-delay: 0.5 ») : on lit donc le fichier
    nous-mêmes. Le groupe qui cite notre nom (« vigiewouri ») l'emporte sur le groupe « * ».
    """
    nom = user_agent.split("/")[0].strip().lower()
    groupes: list[tuple[list[str], dict[str, str]]] = []
    agents: list[str] = []
    regles: dict[str, str] = {}
    en_regles = False
    for ligne in texte_robots.splitlines():
        ligne = ligne.split("#", 1)[0].strip()
        if ":" not in ligne:
            continue
        cle, valeur = (p.strip() for p in ligne.split(":", 1))
        cle = cle.lower()
        if cle == "user-agent":
            if en_regles:
                groupes.append((agents, regles))
                agents, regles, en_regles = [], {}, False
            agents.append(valeur.lower())
        else:
            en_regles = True
            regles.setdefault(cle, valeur)
    if agents:
        groupes.append((agents, regles))

    choisi = next((r for a, r in groupes if any(x != "*" and x in nom for x in a)), None)
    if choisi is None:
        choisi = next((r for a, r in groupes if "*" in a), {})
    if "crawl-delay" in choisi:
        try:
            return max(0.0, float(choisi["crawl-delay"].replace(",", ".")))
        except ValueError:
            pass
    if "request-rate" in choisi:                      # ex. « 1/5s » = 1 requête toutes les 5 s
        m = re.match(r"\s*(\d+)\s*/\s*(\d+)\s*([smh]?)", choisi["request-rate"])
        if m and int(m.group(1)) > 0:
            secondes = int(m.group(2)) * {"": 1, "s": 1, "m": 60, "h": 3600}[m.group(3)]
            return secondes / int(m.group(1))
    return None
