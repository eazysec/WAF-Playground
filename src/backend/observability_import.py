"""Import passive telemetry bindings for an existing run, without executing requests."""

import argparse
import json
from pathlib import Path

from pydantic import TypeAdapter

from backend.infrastructure.db.models import Run
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.repositories.collector_poll import AUDIT_ADAPTERS, poll_collector
from backend.infrastructure.repositories.telemetry_correlations import (
    RecordedExecution, register_recorded_executions,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("inventory", type=Path, help="Trusted JSON inventory of recorded executions")
    parser.add_argument("--volume", type=Path, help="Read one bounded batch from the shared collector volume")
    args = parser.parse_args()
    if args.volume is not None:
        with SessionLocal() as db:
            run = db.get(Run, args.run_id)
            adapter_type = run.adapter_type if run else None
        if (not args.volume.is_dir() or adapter_type not in AUDIT_ADAPTERS
                or run.status not in {"COMPLETED", "FAILED", "CANCELLED", "INTERRUPTED"}):
            parser.error("Shared volume import requires a terminal ModSecurity or Coraza run and a directory")

    records = TypeAdapter(list[RecordedExecution]).validate_json(args.inventory.read_bytes())
    registered = register_recorded_executions(SessionLocal, run_id=args.run_id, executions=records)
    imported = None
    if args.volume is not None:
        adapter = AUDIT_ADAPTERS[adapter_type]("", "", collector_directory=args.volume)
        imported = poll_collector(SessionLocal, run_id=args.run_id, adapter=adapter,
                                  source_name="shared-audit", shared_source=True)
    print(json.dumps({"registered": registered, "imported": imported}))


if __name__ == "__main__":
    main()
