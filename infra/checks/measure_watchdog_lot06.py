#!/usr/bin/env python3
"""Measure a Linux watchdog process for D-33 without changing its state."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time


def _process_sample(proc: Path, page_size: int) -> dict:
    stat = (proc / "stat").read_text().rpartition(") ")[2].split()
    if len(stat) < 22:
        raise ValueError("Format /proc/pid/stat incomplet")
    return {
        "start_ticks": int(stat[19]),
        "cpu_ticks": int(stat[11]) + int(stat[12]),
        "rss_bytes": int(stat[21]) * page_size,
    }


def _process_io(proc: Path) -> dict | None:
    try:
        fields = dict(line.split(":", 1) for line in (proc / "io").read_text().splitlines())
        return {key: int(fields[key]) for key in ("read_bytes", "write_bytes")}
    except (OSError, KeyError, ValueError):
        return None


def measure(proc: Path, duration: float, interval: float) -> dict:
    if not 0 < interval <= duration <= 86400:
        raise ValueError("Intervalle et durée invalides")
    page_size = os.sysconf("SC_PAGE_SIZE")
    clock_ticks = os.sysconf("SC_CLK_TCK")
    first = _process_sample(proc, page_size)
    first_io = _process_io(proc)
    started_at = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    stop = start + duration
    deadline = start
    rss_total = rss_peak = first["rss_bytes"]
    count = 1
    while deadline < stop:
        deadline = min(max(deadline + interval, time.monotonic()), stop)
        time.sleep(max(0, deadline - time.monotonic()))
        last = _process_sample(proc, page_size)
        if last["start_ticks"] != first["start_ticks"]:
            raise ValueError("Le PID a été réutilisé pendant la mesure")
        count += 1
        rss_total += last["rss_bytes"]
        rss_peak = max(rss_peak, last["rss_bytes"])
    elapsed = time.monotonic() - start
    last_io = _process_io(proc)
    if _process_sample(proc, page_size)["start_ticks"] != first["start_ticks"]:
        raise ValueError("Le PID a été réutilisé en fin de mesure")
    cpu_seconds = (last["cpu_ticks"] - first["cpu_ticks"]) / clock_ticks
    io_bytes = None
    if first_io is not None and last_io is not None:
        io_bytes = {key: last_io[key] - value for key, value in first_io.items()}
    return {
        "started_at": started_at, "finished_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": elapsed, "sample_count": count, "sample_interval_seconds": interval,
        "cpu_seconds": cpu_seconds, "cpu_percent_of_one_core": 100 * cpu_seconds / elapsed,
        "rss_sample_mean_bytes": rss_total / count, "rss_peak_sample_bytes": rss_peak,
        "io_bytes": io_bytes,
        "io_status": "unavailable" if io_bytes is None else "observed",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--level", choices=("N1", "N2"), required=True)
    parser.add_argument("--profile", choices=("minimal", "recommande"), required=True)
    parser.add_argument("--run-id", required=True, help="Reference shared by the host and guest captures")
    parser.add_argument("--duration", type=float, default=60)
    parser.add_argument("--interval", type=float, default=1)
    args = parser.parse_args()
    if args.pid <= 0 or not 0.1 <= args.interval <= args.duration <= 86400:
        parser.error("PID positif, intervalle >= 0,1 s et durée <= 24 h requis")
    try:
        result = measure(Path("/proc") / str(args.pid), args.duration, args.interval)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Mesure impossible ({type(error).__name__})\n")
    print(json.dumps({"schema_version": 1, "pid": args.pid, "run_id": args.run_id,
                      "watchdog_level": args.level, "vm_profile": args.profile, **result},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
