"""Tableau de bord de participation du groupe : python -m outils.suivi

Petit serveur local (127.0.0.1 uniquement) qui lit l'API GitHub avec le jeton `gh` de Nell et sert une
page qui se rafraîchit toutes les 60 s. Le jeton reste côté serveur : il n'est jamais envoyé à la page.

    python -m outils.suivi               # ouvre http://127.0.0.1:8765 dans le navigateur
    python -m outils.suivi --port 9000 --sans-navigateur
"""
from __future__ import annotations

import argparse
import json
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from outils.suivi.donnees import GitHub, agreger, collecter, jeton_github

PAGE = Path(__file__).with_name("page.html")
CACHE_S = 55


class Etat:
    def __init__(self, gh: GitHub):
        self.gh = gh
        self.verrou = threading.Lock()
        self.donnees, self.instant, self.erreur = None, 0.0, None

    def obtenir(self) -> dict:
        with self.verrou:
            if self.donnees is None or time.time() - self.instant > CACHE_S:
                try:
                    self.donnees, self.erreur = agreger(collecter(self.gh)), None
                except Exception as e:            # noqa: BLE001 : on garde les dernières données affichées
                    self.erreur = f"{type(e).__name__}: {e}"
                self.instant = time.time()
            return {**(self.donnees or {}), "erreur": self.erreur}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m outils.suivi")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--sans-navigateur", action="store_true")
    args = p.parse_args(argv)
    etat = Etat(GitHub(jeton_github()))

    class Gestionnaire(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/api/suivi"):
                corps, type_ = json.dumps(etat.obtenir(), ensure_ascii=False).encode("utf-8"), "application/json"
            elif self.path in ("/", "/index.html"):
                corps, type_ = PAGE.read_bytes(), "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", type_)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def log_message(self, *a):
            pass

    serveur = ThreadingHTTPServer(("127.0.0.1", args.port), Gestionnaire)
    url = f"http://127.0.0.1:{args.port}"
    print(f"Tableau de bord de participation : {url}   (Ctrl+C pour arrêter)")
    if not args.sans_navigateur:
        threading.Timer(1.0, webbrowser.open, (url,)).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
