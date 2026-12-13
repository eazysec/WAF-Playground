"""Middleware de limite de taille de corps — ASGI pur.

Comportement :
- Content-Length présent et > limite : rejet 413 immédiat.
- POST/PUT/PATCH sans Content-Length : lecture complète du stream, rejet 413
  si le total dépasse la limite, sinon rejeu du body vers l'app suivante.
  Les requêtes valides sans Content-Length (chunked transfer) sont préservées.
- Autres méthodes ou Content-Length dans la limite : passage sans modification.
"""

import os
from starlette.types import ASGIApp, Receive, Scope, Send
from fastapi.responses import JSONResponse

MAX_BODY_SIZE = int(os.getenv("WAF_MAX_BODY_BYTES", str(1 * 1024 * 1024)))

UPLOAD_METHODS = {"POST", "PUT", "PATCH"}


def _413_response(max_bytes: int) -> JSONResponse:
    return JSONResponse(
        status_code=413,
        content={
            "type": "https://waf-playground.local/errors/request-too-large",
            "title": "Request Entity Too Large",
            "status": 413,
            "detail": f"Body exceeds {max_bytes} bytes limit",
        },
    )


class ContentSizeLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int = MAX_BODY_SIZE):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Lire les headers ASGI (liste de tuples bytes/bytes)
        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        content_length_raw = headers.get(b"content-length")

        # Vérification via Content-Length
        if content_length_raw is not None:
            if int(content_length_raw) > self.max_bytes:
                await _413_response(self.max_bytes)(scope, receive, send)
                return

        method = scope.get("method", "")
        if content_length_raw is None and method in UPLOAD_METHODS:
            # Lecture complète du stream pour compter les octets
            body = b""
            while True:
                msg = await receive()
                if msg["type"] == "http.disconnect":
                    # Corps tronqué — laisser la suite gérer
                    break
                body += msg.get("body", b"")
                if len(body) > self.max_bytes:
                    await _413_response(self.max_bytes)(scope, receive, send)
                    return
                if not msg.get("more_body", False):
                    break

            # Rejouer le body vers l'app suivante
            async def replay() -> dict:
                return {"type": "http.request", "body": body, "more_body": False}

            await self.app(scope, replay, send)
            return

        await self.app(scope, receive, send)
