"""Offline administrative entry point for opt-in observability retention."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from backend.infrastructure.db.session import SessionLocal, engine
from backend.infrastructure.repositories.observability_retention import (
    compact_observability, purge_observability,
)


def run_maintenance(dry_run: bool = True) -> dict:
    """Programmatic entry point for qualification checks.

    Runs SQLite VACUUM on the backend database.
    - dry_run=True  : vérifie seulement que le DB est accessible (pas de VACUUM).
    - dry_run=False : exécute le VACUUM (application doit être arrêtée).
    Retourne un dict avec les clés renvoyées par compact_observability.
    """
    if engine.url.get_backend_name() != "sqlite" or not engine.url.database:
        return {"skipped": True, "reason": "not a file-based sqlite database"}
    if dry_run:
        return {"dry_run": True, "db_path": engine.url.database}
    return compact_observability(Path(engine.url.database), operator="qualification-vm")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Run VACUUM with the application stopped, after reviewing disk usage.",
    )
    parser.add_argument("inventory", type=Path, nargs="?",
                        help="JSON array of run IDs explicitly cleared by the evidence owner")
    parser.add_argument("--operator", help="Operator identifier required with --apply or --vacuum")
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--apply", action="store_true", help="Apply the previewed retention policy")
    operation.add_argument("--vacuum", action="store_true", help="Compact the existing SQLite file offline")
    parser.add_argument("--raw-days", type=int, default=7)
    parser.add_argument("--normalized-days", type=int, default=30)
    args = parser.parse_args()
    if (args.apply or args.vacuum) and (not args.operator or not args.operator.strip()):
        parser.error("--apply and --vacuum require --operator")
    if args.vacuum:
        if args.inventory is not None:
            parser.error("--vacuum runs separately from inventory-based retention")
        if not engine.url.database or engine.url.get_backend_name() != "sqlite" or engine.url.query.get("uri"):
            parser.error("--vacuum requires a file-based SQLite database URL")
        print(json.dumps(compact_observability(Path(engine.url.database), operator=args.operator)))
        return
    if args.inventory is None:
        parser.error("the inventory is required for retention")
    run_ids = json.loads(args.inventory.read_text())
    if not isinstance(run_ids, list) or not all(isinstance(value, str) and value for value in run_ids):
        parser.error("inventory must be a JSON array of non-empty run IDs")
    result = purge_observability(SessionLocal, cleared_run_ids=set(run_ids),
                                 now=datetime.now(timezone.utc), apply=args.apply,
                                 raw_days=args.raw_days, normalized_days=args.normalized_days, operator=args.operator)
    print(json.dumps({"applied": args.apply, **result}))


if __name__ == "__main__":
    main()
