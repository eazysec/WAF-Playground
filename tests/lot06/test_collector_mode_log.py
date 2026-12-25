"""The collector logs mode evidence only from admitted WAF observations."""

import importlib.util
from io import BytesIO
import json
import logging
from pathlib import Path

import pytest


@pytest.mark.parametrize(("certificate", "mode", "admission", "status", "logged"), [
    ("waf-client", "detection", 201, 201, True),
    ("waf-client", "prevention", 201, 201, True),
    ("waf-client", "detection", 200, 200, False),
    ("waf-client", "invalid-mode", 201, 422, False),
    ("target-client", "detection", 201, 403, False),
    ("waf-client", None, 201, 201, False),
])
def test_waf_mode_log_requires_an_admitted_waf_envelope(
        monkeypatch, caplog, tmp_path, certificate, mode, admission, status, logged):
    source = Path(__file__).resolve().parents[2] / "collecteur" / "collecteur.py"
    monkeypatch.setenv("WAF_COLLECTOR_DATA_DIR", str(tmp_path))
    spec = importlib.util.spec_from_file_location("lot06_collector_mode", source)
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    monkeypatch.setattr(collector, "_receive_observation", lambda payload: (admission, {}))
    envelope = {
        "source": "waf", "event_type": "observed", "event_id": "waf-fixture",
        "observation_id": "fixture", "correlation_id": "fixture-execution",
        "timestamp": "2026-12-17T00:00:00Z",
        "native_data": {"private": "unrelated fixture content"},
    }
    if mode is not None:
        envelope["waf_mode"] = mode
    body = json.dumps(envelope).encode()
    handler = object.__new__(collector.CollecteurHandler)
    handler.path = "/observations"
    handler.headers = {"Content-Length": str(len(body))}
    handler.rfile = BytesIO(body)
    handler._client_cn = lambda: certificate
    responses = []
    handler._send_json = lambda code, response: responses.append(code)
    with caplog.at_level(logging.INFO, logger="collecteur"):
        handler.do_POST()
    assert responses == [status]
    assert (f"waf_mode={mode} event_id=waf-fixture correlation_id=fixture-execution"
            in caplog.text) == logged
    assert "unrelated fixture content" not in caplog.text
