"""
collecteur_skeleton.py — Squelette collecteur LOT-04 (T-04-A).

Rôle : écouter sur le port 8003, accepter les connexions TCP (sans mTLS),
répondre HTTP 200 pour signaler la présence. Healthcheck actif.

L'implémentation réelle (mTLS, validation schéma JSON, écritures atomiques,
quotas, rotation, gestion doublons) est en T-04-F.

IMPORTANT : ce squelette n'authentifie PAS les producteurs.
Le test RED correspondant est dans tests/lot04/test_collecteur.py.
L'ajout de mTLS en T-04-F fera passer ces tests au GREEN.
"""
import http.server
import os
import pathlib

PORT = int(os.environ.get("WAF_COLLECTOR_PORT", "8003"))
DATA_DIR = pathlib.Path(os.environ.get("WAF_COLLECTOR_DATA_DIR", "/data/observations"))

DATA_DIR.mkdir(parents=True, exist_ok=True)


class CollecteurHandler(http.server.BaseHTTPRequestHandler):
    """Handler HTTP minimal — pas de mTLS, pas de validation schéma (squelette T-04-A)."""

    def log_message(self, fmt, *args):  # noqa: D102
        pass  # Silence les logs d'accès du squelette

    def do_GET(self):  # noqa: N802
        """Healthcheck endpoint."""
        if self.path == "/health":
            body = b'{"status":"healthy","adapter":"skeleton","mtls":false}\n'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):  # noqa: N802
        """Accepte les observations sans validation (squelette)."""
        content_length = int(self.headers.get("Content-Length", 0))
        # Lit sans traitement
        _ = self.rfile.read(content_length)
        body = b'{"status":"accepted","note":"skeleton-no-validation"}\n'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"Collecteur squelette démarré sur :{PORT} (T-04-A, mTLS en T-04-F).", flush=True)
    with http.server.HTTPServer(("0.0.0.0", PORT), CollecteurHandler) as srv:
        srv.serve_forever()
