"""Petit serveur HTTP local pour tester la Vigie sans le site (réutilisable par tout le groupe).

Chaque route est une fonction (chemin, compteur) -> (statut, en-têtes, corps).
Toutes les requêtes reçues sont notées dans `serveur.recues` : (instant, méthode, chemin).
"""
from __future__ import annotations

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROBOTS = "User-agent: *\nDisallow: /interdit\nCrawl-delay: 0.2\n\nUser-agent: GPTBot\nDisallow: /\n"


class ServeurFactice:
    def __init__(self, routes: dict):
        self.routes = routes
        self.recues: list[tuple[float, str, str]] = []
        self.appels: dict[str, int] = {}
        self.entetes: dict[str, dict] = {}          # en-têtes de la dernière requête reçue, par chemin
        self.en_cours = 0
        self.max_simultanees = 0
        self._verrou = threading.Lock()
        serveur = self

        class Gestionnaire(BaseHTTPRequestHandler):
            def _repondre(self, methode):
                with serveur._verrou:
                    serveur.recues.append((time.monotonic(), methode, self.path))
                    n = serveur.appels.get(self.path, 0) + 1
                    serveur.appels[self.path] = n
                    serveur.entetes[self.path.split("?")[0]] = dict(self.headers)
                    serveur.en_cours += 1
                    serveur.max_simultanees = max(serveur.max_simultanees, serveur.en_cours)
                try:
                    route = serveur.routes.get(self.path.split("?")[0])
                    statut, entetes, corps = route(self.path, n) if route else (404, {}, b"absent")
                    self.send_response(statut)
                    for k, v in entetes.items():
                        self.send_header(k, v)
                    if "Content-Length" not in entetes:      # une route peut annoncer une fausse taille
                        self.send_header("Content-Length", str(len(corps)))
                    self.end_headers()
                    self.wfile.write(corps)
                finally:
                    with serveur._verrou:
                        serveur.en_cours -= 1

            def do_GET(self):
                self._repondre("GET")

            def do_POST(self):
                self._repondre("POST")

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def chemins(self) -> list[str]:
        return [c for _, _, c in self.recues]

    def instants(self, chemin: str) -> list[float]:
        return [t for t, _, c in self.recues if c == chemin]

    def arreter(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
