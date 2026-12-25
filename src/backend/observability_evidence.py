"""Check collected run evidence from a SQLite snapshot and a trusted collector log export."""

import argparse
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import sys

from backend.infrastructure.repositories.telemetry_correlations import normalized_waf_event_id


_MODE_RECEIPT = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2} \[collecteur\] INFO Observation WAF admise "
    r"waf_mode=(detection|prevention) event_id=([a-zA-Z0-9_-]{1,128}) "
    r"correlation_id=([a-zA-Z0-9_-]{1,128})"
)
_DIRECT_EVENTS = """
    SELECT event.id, event.adapter_id, execution.correlation_id
    FROM normalized_events AS event
    JOIN test_executions AS execution
        ON execution.id = event.test_execution_id AND execution.run_id = event.run_id
    JOIN scenario_results AS result
        ON result.id = execution.scenario_result_id AND result.run_id = event.run_id
    WHERE event.run_id = ? AND event.provenance = 'OBSERVED'
        AND event.correlation_quality = 'direct' AND event.masked_at IS NOT NULL
        AND event.impact_simulated = 0 AND event.adapter_id IS NOT NULL
"""
_TERMINAL = frozenset({"COMPLETED", "FAILED", "CANCELLED", "INTERRUPTED"})


def check_evidence(run_id: str, database: Path, collector_log: Path) -> dict:
    snapshot = f"{database.resolve(strict=True).as_uri()}?mode=ro&immutable=1"
    with closing(sqlite3.connect(snapshot, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        run = db.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()
        if run is None:
            raise ValueError("Run absent de la copie SQLite.")
        events = db.execute(_DIRECT_EVENTS, (run_id,)).fetchall()
        cursors = db.execute("""
            SELECT adapter_instance_id, source_name, finalized, source_done, dropped_count, drop_reason
            FROM collector_cursors WHERE run_id = ?
        """, (run_id,)).fetchall()

    sources_by_adapter = defaultdict(set)
    for cursor in cursors:
        sources_by_adapter[cursor["adapter_instance_id"]].add(cursor["source_name"])
    by_correlation = defaultdict(lambda: defaultdict(set))
    for event_id, adapter_id, correlation in events:
        by_correlation[correlation][adapter_id].add(event_id)

    modes = set()
    matched_events = set()
    with collector_log.open(encoding="utf-8") as log:
        for line in log:
            receipt = _MODE_RECEIPT.fullmatch(line.rstrip("\r\n"))
            if receipt is None:
                continue
            mode, producer_event_id, correlation = receipt.groups()
            for adapter_id, event_ids in by_correlation.get(correlation, {}).items():
                for source in sources_by_adapter[adapter_id]:
                    event_id = normalized_waf_event_id(run_id, adapter_id, source, producer_event_id)
                    if event_id in event_ids:
                        modes.add(mode)
                        matched_events.add(event_id)

    dedicated_cursors = [cursor for cursor in cursors if cursor["source_name"] == "audit"]
    source_done = (run["status"] in _TERMINAL and len(dedicated_cursors) == 1
                   and dedicated_cursors[0]["finalized"] == 1 and dedicated_cursors[0]["source_done"] == 1)
    waf_mode = next(iter(modes)) if len(modes) == 1 else ("conflicting" if modes else "unknown")
    return {
        "run_id": run_id,
        "status": "evidence_found" if source_done and len(modes) == 1 else "inconclusive",
        "direct_events": len(events),
        "events_with_mode_receipt": len(matched_events),
        "waf_mode": waf_mode,
        "source_done": source_done,
        "known_losses": any(cursor["dropped_count"] > 0 or cursor["drop_reason"] is not None for cursor in cursors),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--database", type=Path, required=True, help="Standalone SQLite backup from the backend")
    parser.add_argument("--collector-log", type=Path, required=True, help="Collector log from the same deployment")
    args = parser.parse_args(argv)
    try:
        result = check_evidence(args.run_id, args.database, args.collector_log)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error) as error:
        print(f"Vérification impossible ({type(error).__name__}).", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "evidence_found" else 2


if __name__ == "__main__":
    raise SystemExit(main())
