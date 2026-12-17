from datetime import datetime, timedelta, timezone

import pytest

from core.services.retention import RetentionRecord, expired_records


def test_retention_preserves_protected_unknown_and_permanent_records():
    now = datetime(2026, 12, 17, tzinfo=timezone.utc)
    old = now - timedelta(days=40)
    records = [
        RetentionRecord("raw", "raw_waf_event", old, False),
        RetentionRecord("protected", "normalized_event", old, True),
        RetentionRecord("unclassified", "observation", old, None),
        RetentionRecord("naive", "observation", old.replace(tzinfo=None), False),
        RetentionRecord("metric", "metric_result", old, False),
    ]
    assert [row.id for row in expired_records(records, now=now, campaign_active=False)] == ["raw"]
    assert expired_records(records, now=now, campaign_active=True) == ()


def test_retention_rejects_naive_reference_time():
    with pytest.raises(ValueError, match="aware timestamp"):
        expired_records([], now=datetime(2026, 12, 17), campaign_active=False)
