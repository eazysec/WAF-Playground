import os
from pathlib import Path

import pytest

from infra.checks import measure_watchdog_lot06 as profiler


def test_local_watchdog_sampler_uses_expected_units():
    result = profiler.measure(Path("/proc") / str(os.getpid()), 0.02, 0.02)
    assert result["sample_count"] == 2
    assert result["rss_peak_sample_bytes"] >= result["rss_sample_mean_bytes"] > 0
    assert result["elapsed_seconds"] >= 0.02
    assert result["cpu_seconds"] >= 0


def test_sampler_rejects_reused_pid_and_marks_unavailable_io(tmp_path, monkeypatch):
    assert profiler._process_io(tmp_path) is None
    samples = iter([
        {"start_ticks": 1, "cpu_ticks": 1, "rss_bytes": 4096},
        {"start_ticks": 2, "cpu_ticks": 1, "rss_bytes": 4096},
    ])
    monkeypatch.setattr(profiler, "_process_sample", lambda *_args: next(samples))
    with pytest.raises(ValueError, match="PID a été réutilisé"):
        profiler.measure(tmp_path, 0.01, 0.01)
