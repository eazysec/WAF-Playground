"""Middleware ASGI d'instrumentation bornée.

Capture jusqu'à MAX_CAPTURE_BYTES du corps de chaque requête, génère les
identifiants correlationId / observationId, puis persiste l'observation en
SQLite avant de tenter la transmission au backend.
"""
import uuid
from datetime import datetime, timezone
from typing import Callable

from starlette.types import ASGIApp, Receive, Scope, Send

from target.config import MAX_CAPTURE_BYTES, MAX_READ_BYTES


class InstrumentationMiddleware:
    """Middleware ASGI : corrélation + capture bornée + persistance locale."""

    def __init__(self, app: ASGIApp, store, transmitter=None) -> None:
        self.app = app
        self.store = store
        self.transmitter = transmitter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # --- Extraction correlationId ---
        raw_headers: list[tuple[bytes, bytes]] = scope.get("headers", [])
        correlation_id = ""
        for k, v in raw_headers:
            if k.lower() == b"x-correlation-id":
                correlation_id = v.decode("utf-8", errors="replace").strip()
                break
        if not correlation_id:
            correlation_id = str(uuid.uuid4())

        observation_id = str(uuid.uuid4())

        # --- Lecture du corps bornée (replay + capture) ---
        # On accumule jusqu'à MAX_READ_BYTES ; au-delà on draine sans stocker.
        # Le replay envoie ce qui a été lu (éventuellement tronqué) avec more_body=False.
        full_body_chunks: list[bytes] = []
        read_bytes = 0
        more_body = True
        while more_body:
            message = await receive()
            chunk = message.get("body", b"")
            more_body = message.get("more_body", False)
            if read_bytes < MAX_READ_BYTES:
                # Tronquer le chunk à l'espace restant pour respecter la borne.
                remaining = MAX_READ_BYTES - read_bytes
                full_body_chunks.append(chunk[:remaining])
            read_bytes += len(chunk)

        full_body = b"".join(full_body_chunks)
        captured_body = full_body[:MAX_CAPTURE_BYTES]

        # --- Rejet si corps trop volumineux (body déjà drainé) ---
        if read_bytes > MAX_READ_BYTES:
            _body_413 = b'{"type":"about:blank","title":"Request Entity Too Large","status":413}'
            await send({
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/problem+json"),
                    (b"content-length", str(len(_body_413)).encode()),
                ],
            })
            await send({"type": "http.response.body", "body": _body_413, "more_body": False})
            return

        # --- Replay receive pour l'application ---
        consumed = False

        async def replay_receive() -> dict:
            nonlocal consumed
            if not consumed:
                consumed = True
                return {"type": "http.request", "body": full_body, "more_body": False}
            # Bloque si l'app demande un second message (ne devrait pas arriver)
            return {"type": "http.disconnect"}

        # --- Suivi du code de réponse ---
        status_code: int | None = None

        async def send_wrapper(message: dict) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message.get("status")
            await send(message)

        # Content-Type depuis les headers
        content_type = ""
        for k, v in raw_headers:
            if k.lower() == b"content-type":
                content_type = v.decode("utf-8", errors="replace")
                break

        await self.app(scope, replay_receive, send_wrapper)

        # --- Persistance locale (SQLite, synchrone) ---
        obs = {
            "observation_id": observation_id,
            "correlation_id": correlation_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "method": scope.get("method", ""),
            "path": scope.get("path", ""),
            "captured_bytes": len(captured_body),
            "content_type": content_type or None,
            "content_observed": (
                captured_body.decode("utf-8", errors="replace") if captured_body else None
            ),
            "content_simulated": None,
            "content_inferred": None,
            "status": status_code,
        }
        try:
            self.store.save_observation(obs)
        except Exception:
            pass  # Non bloquant : ne pas casser la réponse cliente

        # --- Transmission asynchrone (best-effort) ---
        if self.transmitter is not None:
            import asyncio
            asyncio.create_task(self.transmitter.send_async(obs))
