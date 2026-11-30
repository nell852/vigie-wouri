"""Étape « rapport » (Nell) : rapport HTML de l'exécution, pour la modération et la DSI.

Contenu exigé par l'énoncé (mission 6) : nombre d'annonces, d'images et de captures traitées ; annonces
signalées avec leur capture ; photos contenant une position GPS ; images de Commons retenues avec leur
mention de crédit ; erreurs de l'exécution.

Sortie : donnees/rapports/rapport-AAAA-MM-JJ-execNNNN.html, une copie rapport-dernier.html, et les
miniatures dans donnees/rapports/miniatures/ (chemins relatifs : le dossier se livre tel quel).
Chaque section tolère une table vide (étape pas encore livrée ou en échec).
"""
from __future__ import annotations

import html
import json
import shutil
from datetime import datetime
from pathlib import Path

from vigie.rapport.miniatures import miniature


def e(valeur) -> str:
    """Échappement HTML : les titres et descriptions viennent du site, on ne leur fait pas confiance."""
    return html.escape("" if valeur is None else str(valeur))


def fcfa(n) -> str:
    return "—" if n is None else f"{int(n):,} FCFA".replace(",", " ")


def _lire(base, sql, params=()):
    return [dict(r) for r in base.lire(sql, params)]


def collecter(ctx) -> dict:
    b, jour, exe = ctx.base, ctx.jour, ctx.execution
    compte = lambda sql, p=(): b.lire(sql, p)[0][0]                       # noqa: E731
    chiffres = {
        "annonces": compte("SELECT COUNT(*) FROM annonces WHERE jour = ?", (jour,)),
        "partenaires": compte("SELECT COUNT(*) FROM partenaires WHERE jour = ?", (jour,)),
        "photos": compte("SELECT COUNT(*) FROM photos"),
        "images": compte("SELECT COUNT(*) FROM images WHERE jour = ? AND origine = 'wouri'", (jour,)),
        "images_304": compte("SELECT COUNT(*) FROM images WHERE jour = ? AND statut = 304 AND origine = 'wouri'", (jour,)),
        "captures": compte("SELECT COUNT(*) FROM captures WHERE jour = ?", (jour,)),
        "verifications": compte("SELECT COUNT(*) FROM verifications WHERE jour = ?", (jour,)),
        "commons": compte("SELECT COUNT(*) FROM commons WHERE retenue = 1"),
        "requetes": compte("SELECT COUNT(*) FROM requetes WHERE execution = ?", (exe,)),
        "jetons": compte("SELECT COUNT(*) FROM controles WHERE jour = ?", (jour,)),
    }
    signalees = _lire(b, """
        SELECT v.annonce, v.prix_saisi, v.prix_lu, v.ecart, v.statut, a.titre, a.partenaire, a.url, c.chemin capture
        FROM verifications v LEFT JOIN annonces a ON a.id = v.annonce
        LEFT JOIN captures c ON c.annonce = v.annonce AND c.jour = v.jour
        WHERE v.jour = ? AND v.statut = 'suspecte' ORDER BY ABS(COALESCE(v.ecart, 0)) DESC""", (jour,))
    doublons = _lire(b, """
        SELECT d.annonce_a, d.annonce_b, d.distance, ia.chemin chemin_a, ib.chemin chemin_b
        FROM doublons d LEFT JOIN images ia ON ia.url = d.url_a LEFT JOIN images ib ON ib.url = d.url_b
        ORDER BY d.distance, d.annonce_a""")
    gps = _lire(b, """
        SELECT i.annonce, a.partenaire, x.latitude, x.longitude, x.appareil, x.date_prise, i.chemin, i.url
        FROM exif x JOIN images i ON i.url = x.url LEFT JOIN annonces a ON a.id = i.annonce
        WHERE x.latitude IS NOT NULL AND i.origine = 'wouri' ORDER BY a.partenaire, i.annonce""")
    commons = _lire(b, """SELECT fichier, ville, page_url, licence, auteur, credit, chemin FROM commons
                          WHERE retenue = 1 ORDER BY ville, fichier""")
    etapes = _lire(b, "SELECT etape, statut, duree_s, erreur, resume FROM etapes WHERE execution = ? ORDER BY rowid",
                   (exe,))
    rejets = _lire(b, "SELECT source, url, raison FROM rejets WHERE jour = ? ORDER BY source, url", (jour,))
    reseau = _lire(b, """SELECT source, url, COALESCE(statut, 'erreur réseau') statut, erreur FROM requetes
                         WHERE execution = ? AND (statut IS NULL OR statut >= 400) ORDER BY id""", (exe,))
    exe_info = b.lire("SELECT debut, groupe FROM executions WHERE id = ?", (exe,))
    return {"chiffres": chiffres, "signalees": signalees, "doublons": doublons, "gps": gps, "commons": commons,
            "etapes": etapes, "rejets": rejets, "reseau": reseau,
            "debut": exe_info[0]["debut"] if exe_info else None, "groupe": ctx.config.groupe}


def _img(ctx, chemin_relatif, dossier_min: Path, alt: str) -> str:
    if not chemin_relatif:
        return '<span class="vide">pas d\'image</span>'
    source = Path(chemin_relatif)
    nom = miniature(source if source.is_absolute() else ctx.dossier / source, dossier_min)
    if not nom:
        return '<span class="vide">image absente</span>'
    return f'<img src="miniatures/{e(nom)}" alt="{e(alt)}" loading="lazy">'


def _vide(texte: str) -> str:
    return f'<p class="vide">{e(texte)}</p>'


def _motif(s: dict, en_double: set) -> str:
    """Pourquoi l'annonce est suspecte : écart de prix, photo réutilisée, ou les deux."""
    motifs = (["prix différent"] if s["ecart"] else []) + (["photo réutilisée"] if s["annonce"] in en_double else [])
    return e(" et ".join(motifs) or "voir la capture")


def generer(ctx, d: dict) -> str:
    dm = ctx.dossier / "rapports" / "miniatures"
    c = d["chiffres"]
    cartes = "".join(f'<div class="chiffre"><b>{e(v)}</b><span>{e(t)}</span></div>' for v, t in [
        (c["annonces"], "annonces collectées"), (c["images"], f"images ({c['images_304']} inchangées, 304)"),
        (c["captures"], "captures"), (len(d["signalees"]), "annonces suspectes"),
        (len(d["gps"]), "photos avec GPS"), (c["commons"], "images Commons retenues")])

    en_double = {x[k] for x in d["doublons"] for k in ("annonce_a", "annonce_b")}
    lignes_sig = "".join(f"""<tr><td>{_img(ctx, s['capture'], dm, 'capture ' + s['annonce'])}</td>
        <td><b>{e(s['annonce'])}</b><br>{e(s['titre'])}<br><span class="doux">{e(s['partenaire'])}</span></td>
        <td class="n">{fcfa(s['prix_saisi'])}</td><td class="n">{fcfa(s['prix_lu'])}</td>
        <td class="n alerte">{e(s['ecart'])}</td><td>{_motif(s, en_double)}</td></tr>""" for s in d["signalees"])
    sig = (f"""<table><thead><tr><th>Capture</th><th>Annonce</th><th>Prix saisi</th><th>Prix lu</th>
        <th>Écart</th><th>Motif</th></tr></thead><tbody>{lignes_sig}</tbody></table>""" if d["signalees"]
           else _vide("Aucune annonce signalée (ou lecture des captures pas encore faite)."))
    lignes_dbl = "".join(f"""<tr><td>{_img(ctx, x['chemin_a'], dm, x['annonce_a'])}</td>
        <td>{_img(ctx, x['chemin_b'], dm, x['annonce_b'])}</td><td>{e(x['annonce_a'])} / {e(x['annonce_b'])}</td>
        <td class="n">{e(x['distance'])}</td></tr>""" for x in d["doublons"])
    dbl = (f"""<table><thead><tr><th>Photo A</th><th>Photo B</th><th>Annonces</th><th>Distance pHash</th></tr>
        </thead><tbody>{lignes_dbl}</tbody></table>""" if d["doublons"] else _vide("Aucune photo en double détectée."))
    lignes_gps = "".join(f"""<tr><td>{_img(ctx, g['chemin'], dm, 'photo ' + str(g['annonce']))}</td>
        <td>{e(g['annonce'])}</td><td>{e(g['partenaire'])}</td>
        <td class="n">{g['latitude']:.5f}</td><td class="n">{g['longitude']:.5f}</td><td>{e(g['appareil'])}</td>
        <td><a href="https://www.openstreetmap.org/?mlat={g['latitude']}&amp;mlon={g['longitude']}#map=16/{g['latitude']}/{g['longitude']}"
        target="_blank" rel="noopener">carte</a></td></tr>""" for g in d["gps"])
    gps = (f"""<table><thead><tr><th>Photo</th><th>Annonce</th><th>Partenaire</th><th>Latitude</th><th>Longitude</th>
        <th>Appareil</th><th></th></tr></thead><tbody>{lignes_gps}</tbody></table>""" if d["gps"]
           else _vide("Aucune photo avec position GPS (ou téléchargement des images pas encore fait)."))
    lignes_com = "".join(f"""<figure>{_img(ctx, x['chemin'], dm, x['fichier'])}
        <figcaption><b>{e(x['ville'])}</b><br>{e(x['credit'] or (str(x['auteur']) + ', ' + str(x['licence'])))}
        <br><a href="{e(x['page_url'])}" target="_blank" rel="noopener">page de description</a></figcaption></figure>"""
                         for x in d["commons"])
    com = (f'<div class="galerie">{lignes_com}</div>' if d["commons"]
           else _vide("Aucune image Commons retenue (étape Commons pas encore faite)."))

    symboles = {"succes": ("ok", "réussie"), "echec": ("alerte", "ÉCHEC"), "absente": ("doux", "non livrée")}
    lignes_et = "".join(f"""<tr><td>{e(x['etape'])}</td><td class="{symboles.get(x['statut'], ('', ''))[0]}">
        {e(symboles.get(x['statut'], ('', x['statut']))[1])}</td><td class="n">{(x['duree_s'] or 0):.1f} s</td>
        <td>{e(x['erreur'] or '')}</td></tr>""" for x in d["etapes"])
    lignes_err = "".join(f"<tr><td>{e(r['source'])}</td><td>{e(r['url'])}</td><td>{e(r['raison'])}</td></tr>"
                         for r in d["rejets"])
    lignes_err += "".join(f"<tr><td>requête {e(r['source'])}</td><td>{e(r['url'])}</td>"
                          f"<td>HTTP {e(r['statut'])} {e(r['erreur'] or '')}</td></tr>" for r in d["reseau"])
    erreurs = (f"""<table><thead><tr><th>Origine</th><th>Adresse</th><th>Motif</th></tr></thead>
        <tbody>{lignes_err}</tbody></table>""" if lignes_err else _vide("Aucun rejet ni erreur de requête."))

    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rapport Vigie {e(d['groupe'])}, {e(ctx.jour)}</title>
<style>
:root {{ --fond:#f5f6f8; --carte:#fff; --texte:#1c2330; --doux:#5f6b7c; --trait:#e1e5ea; --accent:#2457c5;
        --ok:#1f8a4c; --alerte:#c0392b; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fond:#11151c; --carte:#1a2029; --texte:#e6e9ef; --doux:#9aa5b4;
        --trait:#2a323e; --accent:#6f9bff; --ok:#4cc283; --alerte:#ff6b5e; }} }}
body {{ margin:0; background:var(--fond); color:var(--texte); font:15px/1.5 system-ui,"Segoe UI",sans-serif; }}
main {{ max-width:1150px; margin:auto; padding:24px 16px 60px; }}
h1 {{ margin:0 0 4px; font-size:24px; }} h2 {{ margin:34px 0 10px; font-size:18px; }}
.doux, .vide {{ color:var(--doux); }} .ok {{ color:var(--ok); }} .alerte {{ color:var(--alerte); font-weight:600; }}
.chiffres {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-top:16px; }}
.chiffre {{ background:var(--carte); border:1px solid var(--trait); border-radius:10px; padding:12px; }}
.chiffre b {{ display:block; font-size:26px; }} .chiffre span {{ color:var(--doux); font-size:13px; }}
table {{ width:100%; border-collapse:collapse; background:var(--carte); border:1px solid var(--trait); font-size:14px; }}
th, td {{ padding:8px 10px; border-bottom:1px solid var(--trait); text-align:left; vertical-align:top; }}
th {{ color:var(--doux); font-size:13px; }} td.n {{ text-align:right; white-space:nowrap; }}
td img, figure img {{ width:160px; border-radius:6px; border:1px solid var(--trait); }}
.galerie {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(180px,1fr)); gap:12px; }}
figure {{ overflow-wrap:anywhere; margin:0; background:var(--carte); border:1px solid var(--trait); border-radius:8px; padding:8px; font-size:13px; }}
a {{ color:var(--accent); }} .defile {{ overflow-x:auto; }}
</style></head><body><main>
<h1>Rapport de la Vigie : groupe {e(d['groupe'])}</h1>
<p class="doux">Exécution n° {e(ctx.execution)}, démarrée le {e(d['debut'])} · généré le {datetime.now():%d/%m/%Y à %H:%M}
· {c['requetes']} requêtes HTTP · {c['jetons']} jetons de contrôle collectés</p>
<section class="chiffres">{cartes}</section>

<h2>Annonces suspectes : prix affiché différent du prix saisi, ou photo réutilisée</h2><div class="defile">{sig}</div>
<h2>Annonces signalées : photo presque identique à celle d'une autre annonce</h2><div class="defile">{dbl}</div>
<h2>Photos contenant une position GPS (à nettoyer avant republication)</h2><div class="defile">{gps}</div>
<h2>Images libres de Wikimedia Commons retenues, avec mention de crédit</h2>{com}
<h2>Étapes de l'exécution</h2><div class="defile"><table><thead><tr><th>Étape</th><th>Statut</th><th>Durée</th>
<th>Erreur</th></tr></thead><tbody>{lignes_et}</tbody></table></div>
<p class="doux">Les étapes de purge et de mesures s'exécutent après ce rapport.</p>
<h2>Erreurs et rejets de l'exécution</h2><div class="defile">{erreurs}</div>
</main></body></html>"""


def executer(ctx) -> dict:
    d = collecter(ctx)
    dossier = ctx.dossier / "rapports"
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"rapport-{ctx.jour}-exec{ctx.execution:04d}.html"
    chemin.write_text(generer(ctx, d), encoding="utf-8")
    shutil.copyfile(chemin, dossier / "rapport-dernier.html")
    (dossier / "rapport-dernier.json").write_text(json.dumps(
        {k: d[k] for k in ("chiffres", "groupe", "debut")} | {"signalees": len(d["signalees"]),
                                                                 "doublons": len(d["doublons"]), "gps": len(d["gps"])},
        ensure_ascii=False, indent=2), encoding="utf-8")
    return {"rapport": chemin.relative_to(ctx.dossier).as_posix(), "signalees": len(d["signalees"]),
            "doublons": len(d["doublons"]), "gps": len(d["gps"]), "commons": len(d["commons"])}
