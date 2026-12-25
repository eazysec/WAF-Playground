from datetime import datetime

import pytest

from waf_sdk.adapters.coraza import CorazaAdapter
from waf_sdk.adapters.modsecurity import ModSecurityAdapter


@pytest.fixture(params=[ModSecurityAdapter, CorazaAdapter], ids=["modsecurity", "coraza"])
def adapter(request):
    return request.param("", "")


@pytest.mark.parametrize(("kind", "native_fields", "expected"), [
    ("rule_match", {"rule": 123}, 123),
    ("rule_match", {}, "absent"),
    ("request", {}, "not_applicable"),
    ("response", {}, "not_applicable"),
    ("rule_match", {"rule": None}, "invalid"),
    ("rule_match", {"rule": True}, "invalid"),
    ("rule_match", {"rule": "private fixture"}, "invalid"),
    ("rule_match", {"rule": -1}, "invalid"),
    ("rule_match", {"rule": 1_000_000_000}, "invalid"),
])
def test_normalized_rule_distinguishes_absence_and_invalid_data(adapter, kind, native_fields, expected):
    event = adapter.normalize({
        "source": "waf", "event_type": kind, "event_id": "fixture", "native_data": {
            **native_fields, "cookie": "private fixture",
        },
    })
    assert event.normalized["rule"] == expected
    assert datetime.fromisoformat(event.normalized["masked_at"]).utcoffset() is not None
    assert event.native_data["omitted"] == "[REDACTED]"
    assert "private fixture" not in repr(event.native_data)
    if expected == "invalid":
        assert event.native_data.get("rule") == (None if native_fields["rule"] is None else "[REDACTED]")


@pytest.mark.parametrize(("field", "expected"), [
    ({}, "absent"),
    ({"timestamp": None}, "invalid"),
    ({"timestamp": "2026-12-18T01:00:00"}, "invalid"),
    ({"timestamp": "2026-12-18T01:00:00+01:00"}, "2026-12-18T00:00:00+00:00"),
])
def test_normalized_timestamp_distinguishes_absence_invalid_and_utc(adapter, field, expected):
    event = adapter.normalize({
        "source": "waf", "event_type": "observed", "event_id": "fixture", "native_data": {}, **field,
    })
    assert event.timestamp == expected


@pytest.mark.parametrize(("field", "expected"), [
    ({}, "unknown"),
    ({"waf_mode": "detection"}, "detection"),
    ({"waf_mode": "prevention"}, "prevention"),
    ({"waf_mode": "invalid"}, "unknown"),
    ({"waf_mode": "detection", "correlation_id": "with spaces"}, "unknown"),
])
def test_normalized_mode_requires_valid_explicit_declaration(adapter, field, expected):
    event = adapter.normalize({
        "source": "waf", "event_type": "observed", "event_id": "fixture",
        "correlation_id": "fixture-correlation", "native_data": {"waf_mode": "prevention"}, **field,
    })
    assert event.normalized["waf_mode"] == expected
    assert "waf_mode" not in event.native_data
