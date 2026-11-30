"""M3 (espace partenaire) : connexion, rejeu de l'API du tableau de bord, stockage."""
import json
import re

from vigie.base import db
from vigie.collecte import Client

PAGE_CONNEXION = "/espace/connexion"
API_STATISTIQUES = "/espace/api/statistiques"


class ErreurConnexion(Exception):
    """La connexion à l'espace partenaire a échoué."""


def lire_jeton_connexion(html: str) -> str:
    """Extrait la valeur du champ caché « csrf » du formulaire de connexion."""
    for balise in re.findall(r"<input[^>]*>", html):
        if re.search(r'name="csrf"', balise):
            valeur = re.search(r'value="([^"]*)"', balise)
            if valeur:
                return valeur.group(1)
    raise ErreurConnexion("jeton csrf introuvable dans le formulaire")


def se_connecter(client: Client, groupe: str, mot_de_passe: str) -> None:
    """Charge le formulaire, lit le jeton, puis envoie la connexion avec le même client."""
    page = client.get(PAGE_CONNEXION)
    jeton = lire_jeton_connexion(page.text)

    reponse = client.post(
        PAGE_CONNEXION,
        data={"csrf": jeton, "identifiant": groupe, "mot_de_passe": mot_de_passe},
    )
    if reponse.status_code >= 400 or "erreur=1" in str(reponse.url):
        raise ErreurConnexion(f"connexion refusée (statut {reponse.status_code})")


EN_TETES_API = {"X-Requested-With": "fetch"}


def recuperer_statistiques(client: Client) -> dict:
    """Rejoue la requête fetch du tableau de bord et renvoie le JSON."""
    reponse = client.get(API_STATISTIQUES, headers=EN_TETES_API)
    if reponse.status_code != 200:
        raise ErreurConnexion(
            f"API refusée (statut {reponse.status_code}) : {reponse.text[:200]}"
        )
    donnees = reponse.json()
    if not isinstance(donnees.get("annonces"), list):
        raise ErreurConnexion("réponse inattendue : clé « annonces » absente")
    return donnees


def enregistrer_statistiques(donnees: dict) -> int:
    """Enregistre les statistiques des annonces dans la base locale."""
    annonces = donnees.get("annonces")

    if not isinstance(annonces, list):
        raise ValueError("La liste des annonces est invalide")

    jour = db.aujourd_hui()
    date_enregistrement = db.maintenant()
    lignes = []

    for stat in annonces:
        if not isinstance(stat, dict) or not stat.get("annonce"):
            continue

        annonce = str(stat["annonce"]).strip().lower()
        lignes.append({
            "annonce": annonce,
            "donnees": json.dumps(stat, ensure_ascii=False),
            "jour": jour,
            "date": date_enregistrement,
        })

    return db.enregistrer_plusieurs("stats_partenaire", lignes)
def executer(ctx):
    client = ctx.client()
    se_connecter(client, ctx.config.groupe, ctx.config.mot_de_passe)
    n = enregistrer_statistiques(recuperer_statistiques(client))
    return {"statistiques": n}