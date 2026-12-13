"""11 stubs prêts à l'extension — retournent 501 avec capacités déclarées."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["stubs"])

_STUBS: list[tuple[str, str, list[str]]] = [
    ("/lab/uploads",    "uploads",     ["multipart-upload", "file-type-bypass", "size-limit-bypass"]),
    ("/lab/json",       "json",        ["json-injection", "nested-payload", "type-confusion"]),
    ("/lab/xml",        "xml",         ["xxe", "xpath-injection", "dtd-attack"]),
    ("/lab/graphql",    "graphql",     ["introspection", "batching-attack", "field-suggestion"]),
    ("/lab/auth",       "auth",        ["brute-force", "token-replay", "jwt-tamper"]),
    ("/lab/session",    "session",     ["session-fixation", "cookie-theft", "csrf"]),
    ("/lab/protocol",   "protocol",    ["http-smuggling", "http2-downgrade", "trailer-injection"]),
    ("/lab/business",   "business",    ["price-manipulation", "race-condition", "idor"]),
    ("/lab/response",   "response",    ["content-type-sniff", "cache-poisoning", "range-attack"]),
    ("/lab/benign",     "benign",      ["baseline-request", "normal-traffic-simulation"]),
    ("/lab/performance","performance", ["slowloris", "large-payload", "concurrent-flood"]),
]


def _make_handler(endpoint_name: str, capabilities: list[str]):
    async def handler():
        return JSONResponse(
            status_code=501,
            content={
                "status": "not_implemented",
                "endpoint": endpoint_name,
                "capabilities": capabilities,
            },
        )
    handler.__name__ = f"stub_{endpoint_name}"
    return handler


for _path, _name, _caps in _STUBS:
    _h = _make_handler(_name, _caps)
    router.get(_path + "/")(_h)
    router.post(_path + "/")(_h)
