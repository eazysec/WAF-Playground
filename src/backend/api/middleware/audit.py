"""Middleware d'audit — ASGI pur.

Comportement pour les mutations (POST/PUT/PATCH/DELETE) :
1. Trace "attempted" commitée dans une session séparée avant le traitement.
2. La mutation et l'entrée "outcome" (success/rejected/error) sont commitées
   dans la même session via _audit_session (ContextVar), garantissant l'atomicité.
3. La réponse est collectée en mémoire, commitée, puis seulement envoyée au client.
   Si le commit échoue, la mutation est rollbackée et le client reçoit une 500.

Comportement si la base d'audit est indisponible :
- Écriture "attempted" : avertissement loggé, mutation continue.
- Commit de l'outcome : erreur loggée, mutation rollbackée, client reçoit 500.
"""

import logging
import uuid
import re
from datetime import datetime, timezone
from sqlalchemy.exc import DBAPIError
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)

MUTATION_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_ENTITY_RE = re.compile(r"^/api/([^/]+)/([^/]+)")


def _extract_entity(route: str) -> tuple:
    m = _ENTITY_RE.match(route)
    if not m:
        return None, None
    entity_type = m.group(1)
    potential_id = m.group(2)
    return entity_type, (potential_id if len(potential_id) > 3 else None)


def _make_log(**kwargs):
    from backend.infrastructure.db.models import AuditLog
    return AuditLog(
        event_id=kwargs["event_id"],
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        correlation_id=kwargs.get("correlation_id"),
        action=kwargs["action"],
        http_method=kwargs.get("http_method"),
        route=kwargs.get("route"),
        entity_type=kwargs.get("entity_type"),
        entity_id=kwargs.get("entity_id"),
        outcome=kwargs["outcome"],
        http_status=kwargs.get("http_status"),
        actor=None,
    )


class AuditMiddleware:
    def __init__(self, app: ASGIApp, session_factory):
        self.app = app
        self.session_factory = session_factory

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        if method not in MUTATION_METHODS:
            await self.app(scope, receive, send)
            return

        # Extraire les métadonnées de corrélation depuis les headers ASGI
        headers = dict(scope.get("headers", []))
        correlation_id = (
            headers.get(b"x-correlation-id", b"").decode() or str(uuid.uuid4())
        )
        attempted_event_id = str(uuid.uuid4())

        path = scope.get("path", "")
        entity_type, entity_id = _extract_entity(path)

        # 1. Trace "attempted" dans une session séparée, commitée immédiatement.
        #    Si cette écriture échoue, on continue : la mutation n'est pas bloquée.
        attempted_session = self.session_factory()
        try:
            attempted_session.add(_make_log(
                event_id=attempted_event_id,
                correlation_id=correlation_id,
                action=f"{method} {path}",
                http_method=method,
                route=path,
                entity_type=entity_type,
                entity_id=entity_id,
                outcome="attempted",
                http_status=None,
            ))
            attempted_session.commit()
        except Exception:
            logger.warning(
                "audit attempted write failed — mutation will proceed",
                exc_info=True,
            )
        finally:
            attempted_session.close()

        # 2. Session partagée pour mutation + outcome via ContextVar.
        #    get_db() retourne cette session au lieu d'en créer une nouvelle.
        from backend.infrastructure.db.session import _audit_session
        session = self.session_factory()
        token = _audit_session.set(session)

        # Collecte la réponse complète avant de commiter
        response_messages: list = []

        async def collect_send(message):
            response_messages.append(message)

        try:
            await self.app(scope, receive, collect_send)

            http_status = next(
                (m.get("status", 200) for m in response_messages
                 if m["type"] == "http.response.start"),
                200,
            )
            outcome = (
                "success" if http_status < 400
                else ("rejected" if http_status < 500 else "error")
            )

            # 3. Écrire l'outcome dans la même session que la mutation → commit atomique.
            session.add(_make_log(
                event_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                action=f"{method} {path} → {http_status}",
                http_method=method,
                route=path,
                entity_type=entity_type,
                entity_id=entity_id,
                outcome=outcome,
                http_status=http_status,
            ))
            session.commit()

        except Exception as error:
            from backend.api.storage_guard import record_storage_failure

            storage_failed = record_storage_failure(scope, error)
            try:
                session.rollback()
            except DBAPIError:
                if not storage_failed:
                    raise
                logger.warning("Rollback unavailable after a critical storage failure")
            if storage_failed:
                response_body = b'{"detail":"Persistance des runs indisponible"}'
                await send({
                    "type": "http.response.start", "status": 503,
                    "headers": [(b"content-type", b"application/json")],
                })
                await send({"type": "http.response.body", "body": response_body})
                return
            logger.error(
                "mutation + audit outcome rollback — sending 500",
                exc_info=True,
            )

            # Tenter d'écrire une trace "error" dans une session séparée.
            # Si le journal est indisponible, l'avertissement est loggué et la 500
            # est quand même envoyée au client (le journal ne bloque pas la réponse).
            error_session = None
            try:
                error_session = self.session_factory()
                error_session.add(_make_log(
                    event_id=str(uuid.uuid4()),
                    correlation_id=correlation_id,
                    action=f"{method} {path} → 500",
                    http_method=method,
                    route=path,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    outcome="error",
                    http_status=500,
                ))
                error_session.commit()
            except Exception:
                logger.warning(
                    "audit error trace write failed — journal unavailable",
                    exc_info=True,
                )
            finally:
                if error_session is not None:
                    error_session.close()

            error_body = (
                b'{"type":"https://waf-playground.local/errors/internal",'
                b'"title":"Internal Server Error","status":500,'
                b'"detail":"An internal error occurred. The operation was rolled back."}'
            )
            await send({
                "type": "http.response.start",
                "status": 500,
                "headers": [
                    (b"content-type", b"application/problem+json"),
                    (b"content-length", str(len(error_body)).encode()),
                ],
            })
            await send({"type": "http.response.body", "body": error_body, "more_body": False})
            return

        finally:
            _audit_session.reset(token)
            session.close()

        # 4. Envoyer la réponse collectée (uniquement après commit réussi).
        for message in response_messages:
            await send(message)
