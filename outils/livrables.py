"""Assemble les livrables (énoncé, partie 7) dans livrables/, puis en fait une archive zip.

    python outils/livrables.py              # vérifie, puis assemble
    python outils/livrables.py --verifier   # vérifie seulement
    python outils/livrables.py --partiel    # assemble même s'il manque quelque chose

Contenu : base SQLite (copie cohérente, un seul fichier), rapport HTML et ses miniatures, resultats.md,
reference.csv, JOURNAL_DE_BORD.md, archive du code (commit courant), et les versions PDF.
Le dossier n'est pas versionné : l'énoncé demande de ne versionner ni les images ni les captures.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))
SORTIE = RACINE / "livrables"

CSS = """
@page { size: A4; margin: 22mm 18mm 20mm; background: #F7F9FC; }
* { box-sizing: border-box; }
html { background: #F7F9FC; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; color: #24324A; font: 9.5pt/1.45 Inter, 'Segoe UI', Arial, sans-serif; }
h1, h2, h3 { font-family: 'Playfair Display', Georgia, serif; color: #0B1F3A; font-weight: 600; line-height: 1.2; break-after: avoid; }
h1 { font-size: 24pt; } h3 { font-size: 11.5pt; margin: 14pt 0 4pt; }
h2 { font-size: 17pt; margin: 22pt 0 8pt; padding-top: 12pt; }
h2::before { content: ''; display: block; width: 10mm; border-top: 1.5pt solid #1D5FB8; margin-bottom: 7pt; }
table { width: 100%; border-collapse: collapse; margin: 8pt 0 10pt; font-size: 8.6pt; background: #fff; }
tr { break-inside: avoid; } thead { display: table-header-group; }
th { text-align: left; color: #17417F; font-size: 6.8pt; letter-spacing: .9pt; text-transform: uppercase; border-bottom: .8pt solid #CCD6E3; padding: 5pt 6pt; }
td { border-bottom: .5pt solid #DCE3EC; padding: 4.5pt 6pt; vertical-align: top; overflow-wrap: anywhere; }
tbody tr:nth-child(even) td { background: #F2F6FB; } td:first-child { font-weight: 600; } td:first-child, td:last-child { overflow-wrap: normal; }
code { font: 8pt 'JetBrains Mono', Consolas, monospace; background: #EAF0F8; border-radius: 2pt; padding: .5pt 2.5pt; overflow-wrap: anywhere; }
pre { background: #0B1F3A; color: #EAF0F8; border-radius: 4pt; padding: 8pt 10pt; white-space: pre-wrap; } pre code { background: none; color: inherit; }
a { color: #1D5FB8; } strong { color: #0B1F3A; } li::marker { color: #1D5FB8; } hr { border: 0; border-top: .5pt solid #CCD6E3; }
"""
GARDE_CSS = """
@page { size: A4; margin: 0; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; width: 210mm; height: 297mm; background: linear-gradient(to top right, #EAF0F8 55%, #D5E3F5); position: relative; color: #24324A; font: 10.5pt/1.5 Inter, 'Segoe UI', Arial, sans-serif; }
.cadre { position: absolute; inset: 8mm; border: 2.5pt double #1D5FB8; }
.mono { position: absolute; top: 24mm; left: 24mm; width: 18mm; height: 18mm; border: 1pt solid #1D5FB8; border-radius: 50%; display: flex; align-items: center; justify-content: center; font: italic 14pt 'Playfair Display', Georgia, serif; color: #17417F; }
.titre { position: absolute; top: 92mm; left: 24mm; right: 24mm; }
.sur { font-size: 7.5pt; letter-spacing: 3pt; text-transform: uppercase; color: #1D5FB8; } .sur::before { content: ''; display: inline-block; width: 10mm; border-top: 1pt solid #1D5FB8; margin-right: 4mm; vertical-align: middle; }
h1 { font: 600 34pt/1.15 'Playfair Display', Georgia, serif; color: #0B1F3A; margin: 6mm 0; } h1 i { color: #1D5FB8; font-weight: 500; display: block; }
.grille { position: absolute; bottom: 30mm; left: 24mm; right: 24mm; border-top: 1pt solid #1D5FB8; padding-top: 6mm; display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; }
.grille b { display: block; font-size: 7pt; letter-spacing: 2pt; text-transform: uppercase; color: #1D5FB8; font-weight: 500; } .grille span { color: #0B1F3A; }
"""


# ---------------------------------------------------------------- vérifications
def manques(cx: sqlite3.Connection, resultats: str, rapport: Path) -> list[str]:
    """Ce qui empêche de rendre le TP ; liste vide si tout est prêt."""
    from vigie.orchestrateur import NOMS
    probleme = []
    faites = {r[0] for r in cx.execute("SELECT DISTINCT etape FROM etapes WHERE statut = 'succes'")}
    probleme += [f"étape jamais réussie dans cette base : {n}" for n in NOMS if n not in faites]
    complete = cx.execute("SELECT MAX(n) FROM (SELECT COUNT(*) n FROM etapes WHERE statut = 'succes' GROUP BY execution)").fetchone()[0] or 0
    if complete < len(NOMS):
        probleme.append(f"aucune exécution complète : au mieux {complete} étapes sur {len(NOMS)} dans une même exécution")
    for table in ("annonces", "photos", "images", "captures", "verifications", "doublons", "commons", "stats_partenaire"):
        if not cx.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]:
            probleme.append(f"table vide : {table}")
    sources = {r[0] for r in cx.execute("SELECT DISTINCT source FROM controles")}
    probleme += [f"aucun jeton de source « {s} »" for s in ("html", "json", "exif", "visuel") if s not in sources]
    probleme += [f"resultats.md incomplet : {ligne.strip()[:70]}" for ligne in resultats.splitlines() if "à compléter" in ligne]
    if not rapport.exists():
        probleme.append("rapport-dernier.html absent")
    return probleme


def donnees_privees(config, fichiers: list[Path]) -> list[str]:
    """Valeurs du .env qui n'ont rien à faire dans un livrable (courriel, adresse d'alerte)."""
    import os
    valeurs = [v.encode() for v in (config.courriel, os.environ.get("VIGIE_ALERTE_URL", "").strip()) if v]
    return [f"{f.relative_to(SORTIE).as_posix()} contient une valeur privée du .env"
            for f in fichiers if any(v in f.read_bytes() for v in valeurs)]


# ---------------------------------------------------------------- PDF
def _gabarits(titre: str) -> tuple[str, str]:
    base = "font-family:'Segoe UI',Arial;font-size:7pt;color:#66748A;width:100%;padding:0 18mm;display:flex;justify-content:space-between;"
    return (f'<div style="{base}"><span>{html.escape(titre)}</span></div>',
            f'<div style="{base}"><span>Groupe G09 · KEYCE Academy M1</span><span style="color:#17417F;font-weight:700">'
            '<span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')


def _garde(sur: str, titre: str, suite: str, chapeau: str) -> str:
    return f"""<!doctype html><meta charset="utf-8"><style>{GARDE_CSS}</style><div class="cadre"></div><div class="mono">G09</div>
<div class="titre"><div class="sur">{sur}</div><h1>{titre}<i>{suite}</i></h1><p>{chapeau}</p></div>
<div class="grille"><div><b>À l'attention de</b><span>M. Evaris Fomekong</span></div><div><b>Établi par</b><span>Groupe G09</span></div>
<div><b>Date</b><span>{date.today():%d/%m/%Y}</span></div><div><b>Module</b><span>Scraping de données · M1 · 2026-2027</span></div></div>"""


def markdown_en_html(texte: str) -> str:
    from markdown_it import MarkdownIt
    corps = MarkdownIt("commonmark").enable("table").render(re.sub(r"\A# .*\n", "", texte))
    return f'<!doctype html><html lang="fr"><meta charset="utf-8"><style>{CSS}</style><body>{corps}</body></html>'


def faire_pdfs() -> None:
    """resultats.pdf, journal_de_bord.pdf et rapport/rapport.pdf, avec le Chromium de Playwright (aucun réseau)."""
    import pypdfium2
    from playwright.sync_api import sync_playwright
    documents = [("resultats", "Vigie Wouri · Résultats", "Résultats", "Vigie Wouri", "mesures et tableaux du groupe",
                  "Les mesures demandées dans les six missions, les trois volets et la partie optionnelle."),
                 ("journal_de_bord", "Vigie Wouri · Journal de bord", "Journal de bord", "Vigie Wouri", "qui a fait quoi, et quand",
                  "Journal daté du groupe, assemblé à partir du journal de chaque membre.")]
    sources = {"resultats": "resultats.md", "journal_de_bord": "JOURNAL_DE_BORD.md"}
    with sync_playwright() as p:
        navigateur = p.chromium.launch()
        page = navigateur.new_page()
        for nom, entete, sur, titre, suite, chapeau in documents:
            haut, bas = _gabarits(entete)
            page.set_content(_garde(sur, titre, suite, chapeau))
            garde = page.pdf(prefer_css_page_size=True, print_background=True)
            page.set_content(markdown_en_html((SORTIE / sources[nom]).read_text(encoding="utf-8")))
            corps = page.pdf(prefer_css_page_size=True, print_background=True, display_header_footer=True,
                             header_template=haut, footer_template=bas)
            final = pypdfium2.PdfDocument.new()
            for morceau in (garde, corps):
                final.import_pages(pypdfium2.PdfDocument(morceau))
            final.save(str(SORTIE / f"{nom}.pdf"))
        haut, bas = _gabarits("Vigie Wouri · Rapport d'exécution")
        page.goto((SORTIE / "rapport" / "rapport.html").as_uri())
        page.add_style_tag(content="@page { background: #F7F9FC } html, body { background: #F7F9FC !important }"
                                   "tr, figure { break-inside: avoid } h2 { break-after: avoid }")
        page.evaluate("document.querySelectorAll('img').forEach(i => i.loading = 'eager')")
        page.wait_for_function("[...document.images].every(i => i.complete)")
        page.pdf(path=str(SORTIE / "rapport" / "rapport.pdf"), format="A4", print_background=True, display_header_footer=True,
                 header_template=haut, footer_template=bas, margin={"top": "16mm", "bottom": "16mm", "left": "10mm", "right": "10mm"})
        navigateur.close()


# ---------------------------------------------------------------- assemblage
def copier_base(source: Path, cible: Path) -> None:
    """Copie cohérente (API de sauvegarde SQLite), en un seul fichier, même si la Vigie écrit au même moment."""
    with sqlite3.connect(source) as a, sqlite3.connect(cible) as b:
        a.backup(b)
    b = sqlite3.connect(cible)
    b.execute("PRAGMA journal_mode = DELETE")
    assert b.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "base copiée abîmée"
    b.close()
    a.close()


def assembler(donnees: Path) -> None:
    if SORTIE.exists():
        shutil.rmtree(SORTIE)                       # dossier entièrement produit par ce script
    (SORTIE / "rapport" / "miniatures").mkdir(parents=True)
    copier_base(donnees / "vigie.db", SORTIE / "vigie.db")
    rapport = (donnees / "rapports" / "rapport-dernier.html").read_text(encoding="utf-8")
    (SORTIE / "rapport" / "rapport.html").write_text(rapport, encoding="utf-8", newline="\n")
    for nom in set(re.findall(r'src="miniatures/([^"/\\]+)"', rapport)):
        shutil.copy2(donnees / "rapports" / "miniatures" / nom, SORTIE / "rapport" / "miniatures" / nom)
    for fichier in ("resultats.md", "JOURNAL_DE_BORD.md", "donnees/reference.csv"):
        shutil.copy2(RACINE / fichier, SORTIE / Path(fichier).name)
    subprocess.run(["git", "archive", "--format=zip", "--prefix=vigie-wouri/", "-o", str(SORTIE / "code.zip"), "HEAD"],
                   cwd=RACINE, check=True)


def sommaire(reste: list[str]) -> None:
    cx = sqlite3.connect(SORTIE / "vigie.db")
    tables = [r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY 1")]
    lignes = ["# Livrables du groupe G09 · Vigie Wouri", "", f"Assemblés le {date.today():%d/%m/%Y} (`python outils/livrables.py`).", "",
              "| Fichier | Contenu |", "|---|---|", "| `vigie.db` | Base SQLite |",
              "| `rapport/rapport.html`, `rapport/miniatures/`, `rapport/rapport.pdf` | Rapport de la dernière exécution |",
              "| `resultats.md`, `resultats.pdf` | Mesures et tableaux |", "| `reference.csv` | Relevé manuel |",
              "| `JOURNAL_DE_BORD.md`, `journal_de_bord.pdf` | Qui a fait quoi |", "| `code.zip` | Code du dépôt au commit livré |", "",
              "## Contenu de la base", "", "| Table | Lignes |", "|---|---:|"]
    lignes += [f"| {t} | {cx.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]} |" for t in tables]
    cx.close()
    if reste:
        lignes += ["", "## Version incomplète", ""] + [f"- {x}" for x in reste]
    lignes += ["", "## Empreintes SHA-256", "", "| Fichier | SHA-256 |", "|---|---|"]
    for f in sorted(x for x in SORTIE.rglob("*") if x.is_file() and x.parent.name != "miniatures"):
        lignes.append(f"| {f.relative_to(SORTIE).as_posix()} | `{hashlib.sha256(f.read_bytes()).hexdigest()}` |")
    (SORTIE / "LISEZMOI.md").write_text("\n".join(lignes) + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python outils/livrables.py", description=__doc__.split("\n")[0])
    p.add_argument("--verifier", action="store_true", help="vérifier sans rien écrire")
    p.add_argument("--partiel", action="store_true", help="assembler même s'il manque quelque chose")
    args = p.parse_args(argv)
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    from vigie.config import charger_config
    config = charger_config()
    cx = sqlite3.connect(f"file:{config.chemin_base.as_posix()}?mode=ro", uri=True)
    reste = manques(cx, (RACINE / "resultats.md").read_text(encoding="utf-8"),
                    config.dossier_donnees / "rapports" / "rapport-dernier.html")
    cx.close()
    for x in reste:
        print(f"MANQUE  {x}")
    if not reste:
        print("Tout est prêt.")
    if args.verifier or (reste and not args.partiel):
        return 1 if reste else 0

    assembler(config.dossier_donnees)
    fuites = donnees_privees(config, [f for f in SORTIE.rglob("*") if f.suffix in (".db", ".html", ".md", ".csv")])
    if fuites:
        print("ARRÊT   " + "\n        ".join(fuites))
        return 1
    faire_pdfs()
    sommaire(reste)
    archive = shutil.make_archive(str(RACINE.parent / "Livrables_Vigie_G09"), "zip", SORTIE)
    print(f"Dossier : {SORTIE}\nArchive : {archive} ({Path(archive).stat().st_size / 1e6:.1f} Mo)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
