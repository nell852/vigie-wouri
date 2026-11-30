"""Volet cyber : identification du robot du 14 novembre à partir du journal d'accès.

    python -m vigie.securite.robot donnees/securite/acces-2026-11-14.log

Règle : une adresse IP est signalée si son débit atteint SEUIL_DEBIT requêtes en 60 s ET si
elle aspire surtout des images, OU demande des adresses interdites par le robots.txt.
Le débit seul ne suffit pas : un visiteur rapide charge page, CSS, JavaScript et image à chaque clic.
Le User-Agent n'est pas utilisé : le robot imite celui d'un navigateur ordinaire.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.robotparser import RobotFileParser

# --- réglages de la règle -------------------------------------------------------------
SEUIL_DEBIT = 60          # requêtes sur 60 secondes glissantes
SEUIL_IMAGES = 0.5        # part des requêtes portant sur des images
EXTENSIONS_IMAGES = (".jpg", ".jpeg", ".png", ".webp", ".gif")

LIGNE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) (\S+)[^"]*" (\d{3}) (\S+) "([^"]*)" "([^"]*)"')


@dataclass
class Profil:
    ip: str
    user_agents: Counter = field(default_factory=Counter)
    instants: list = field(default_factory=list)
    statuts: Counter = field(default_factory=Counter)
    images: int = 0
    statiques: int = 0
    avec_referent: int = 0
    octets: int = 0
    lit_robots: bool = False
    interdites: list = field(default_factory=list)      # chemins interdits demandés

    @property
    def requetes(self) -> int:
        return len(self.instants)

    @property
    def part_images(self) -> float:
        return self.images / self.requetes if self.requetes else 0.0

    @property
    def debit_max(self) -> int:
        """Plus grand nombre de requêtes sur 60 secondes glissantes."""
        t, debut, maximum = sorted(x.timestamp() for x in self.instants), 0, 0
        for fin in range(len(t)):
            while t[fin] - t[debut] >= 60:
                debut += 1
            maximum = max(maximum, fin - debut + 1)
        return maximum

    @property
    def debit_max_minute(self) -> int:
        """Plus grand nombre de requêtes dans une même minute d'horloge."""
        return max(Counter(x.strftime("%Y%m%d%H%M") for x in self.instants).values(), default=0)

    def resume(self) -> dict:
        return {"ip": self.ip, "user_agent": self.user_agents.most_common(1)[0][0], "requetes": self.requetes,
                "debut": min(self.instants).isoformat(), "fin": max(self.instants).isoformat(),
                "debit_max_60s": self.debit_max, "debit_max_minute": self.debit_max_minute,
                "images": self.images, "part_images": round(self.part_images, 4),
                "requetes_interdites": len(self.interdites), "adresses_interdites": len(set(self.interdites)),
                "reponses_429": self.statuts[429], "octets": self.octets, "lit_robots": self.lit_robots,
                "statiques": self.statiques, "avec_referent": self.avec_referent}


def est_image(chemin: str) -> bool:
    return chemin.split("?")[0].lower().endswith(EXTENSIONS_IMAGES)


def profiler(lignes, robots_txt: str) -> tuple[dict[str, Profil], int]:
    """Un profil par adresse IP ; renvoie aussi le nombre de lignes illisibles."""
    robots = RobotFileParser()
    robots.parse(robots_txt.splitlines())
    profils: dict[str, Profil] = {}
    illisibles = 0
    for ligne in lignes:
        m = LIGNE.match(ligne)
        if not m:
            illisibles += bool(ligne.strip())
            continue
        ip, date, _, chemin, statut, octets, referent, ua = m.groups()
        p = profils.setdefault(ip, Profil(ip))
        p.user_agents[ua] += 1
        p.instants.append(datetime.strptime(date, "%d/%b/%Y:%H:%M:%S %z"))
        p.statuts[int(statut)] += 1
        p.octets += int(octets) if octets.isdigit() else 0
        p.images += est_image(chemin)
        p.statiques += chemin.startswith("/static/")
        p.avec_referent += referent not in ("", "-")
        p.lit_robots |= chemin.split("?")[0] == "/robots.txt"
        if not robots.can_fetch(ua, chemin):
            p.interdites.append(chemin)
    return profils, illisibles


def regle(p: Profil) -> bool:
    return p.debit_max >= SEUIL_DEBIT and (p.part_images >= SEUIL_IMAGES or bool(p.interdites))


def detecter(profils: dict[str, Profil]) -> list[Profil]:
    return sorted((p for p in profils.values() if regle(p)), key=lambda p: -p.requetes)


def debit_seul(profils: dict[str, Profil]) -> list[Profil]:
    """Règle naïve, pour comparaison : le débit sans autre critère."""
    return [p for p in profils.values() if p.debit_max >= SEUIL_DEBIT]


def analyser(chemin: Path, robots_txt: str) -> dict:
    with open(chemin, encoding="utf-8", errors="replace") as f:
        profils, illisibles = profiler(f, robots_txt)
    return {"journal": Path(chemin).name, "lignes": sum(p.requetes for p in profils.values()),
            "illisibles": illisibles, "adresses_ip": len(profils),
            "seuils": {"debit_60s": SEUIL_DEBIT, "part_images": SEUIL_IMAGES},
            "robots": [p.resume() for p in detecter(profils)],
            "debit_seul": [p.resume() for p in debit_seul(profils)]}


def en_markdown(r: dict) -> str:
    lignes = [f"Journal `{r['journal']}` : {r['lignes']} requêtes, {r['adresses_ip']} adresses IP, "
              f"{len(r['robots'])} robot(s) signalé(s).", ""]
    for x in r["robots"]:
        lignes += ["| Mesure | Valeur |", "|---|---|", f"| Adresse IP | {x['ip']} |",
                   f"| User-Agent | `{x['user_agent']}` |", f"| Période | {x['debut']} → {x['fin']} |",
                   f"| Requêtes | {x['requetes']} |",
                   f"| Débit maximal | {x['debit_max_minute']} par minute d'horloge, {x['debit_max_60s']} sur 60 s glissantes |",
                   f"| Part des images | {100 * x['part_images']:.1f} % ({x['images']}) |",
                   f"| Adresses interdites par le robots.txt | {x['adresses_interdites']} distinctes, "
                   f"{x['requetes_interdites']} requêtes |",
                   f"| Réponses 429 | {x['reponses_429']} |", f"| Volume | {x['octets'] / 1024 ** 2:.1f} Mo |", ""]
    en_trop = [x for x in r["debit_seul"] if x["ip"] not in {y["ip"] for y in r["robots"]}]
    for x in en_trop:
        lignes.append(f"Le débit seul aurait aussi accusé {x['ip']} ({x['debit_max_60s']} requêtes en 60 s), qui charge "
                      f"{x['statiques']} fichiers CSS/JS, {x['avec_referent']}/{x['requetes']} requêtes avec référent, "
                      f"aucune adresse interdite : un visiteur humain.")
    return "\n".join(lignes)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m vigie.securite.robot", description="Détection du robot dans un journal")
    p.add_argument("journal", type=Path)
    p.add_argument("--robots", type=Path, help="fichier robots.txt (défaut : lu sur le site, une requête)")
    args = p.parse_args(argv)
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    if args.robots:
        texte = args.robots.read_text(encoding="utf-8")
    else:
        from vigie.collecte import Client
        with Client() as c:
            texte = c.get("/robots.txt").text
    print(en_markdown(analyser(args.journal, texte)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
