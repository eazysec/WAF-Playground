"""Passive collection scoped to per-run telemetry directories."""

import asyncio
from datetime import datetime, timedelta, timezone
import json
import logging
import os
from stat import S_ISREG
from pathlib import Path

from sqlalchemy import select, update

from backend.infrastructure.db.models import CollectorCursor, Run
from backend.infrastructure.repositories.collector_poll import AUDIT_ADAPTERS, poll_collector
from backend.infrastructure.repositories.collector_repository import save_batch

_log = logging.getLogger(__name__)
_TERMINAL = ("COMPLETED", "FAILED", "CANCELLED", "INTERRUPTED")
_AUDIT_CURSOR = select(CollectorCursor.id).where(
    CollectorCursor.run_id == Run.id, CollectorCursor.source_name == "audit",
)


def collector_tick(session_factory, root: Path, *, reconcile_seconds: int = 60,
                   now: datetime | None = None):
    """Poll available runs. A producer-owned seal confirms final source coverage."""
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(seconds=reconcile_seconds)
    sources = {entry.name: entry for entry in root.iterdir()
               if not entry.is_symlink() and entry.is_dir()}
    with session_factory() as session:
        runs = session.execute(select(Run.id, Run.adapter_type, Run.status, Run.completed_at).where(
            Run.id.in_(sources) | _AUDIT_CURSOR.exists(), Run.adapter_type.in_(AUDIT_ADAPTERS),
            Run.status.in_(("RUNNING", *_TERMINAL)), Run.collector_frozen.is_(False),
            ~_AUDIT_CURSOR.where(CollectorCursor.finalized.is_(True)).exists(),
        )).all()
    for run_id, adapter_type, status, completed_at in runs:
        directory = sources.get(run_id)
        try:
            if directory is not None:
                sealed_cursor, source_done = None, False
                if status in _TERMINAL:
                    sealed_cursor, source_done = _read_seal(directory, run_id)
                adapter = AUDIT_ADAPTERS[adapter_type]("", "", collector_directory=directory)
                poll_collector(session_factory, run_id=run_id, adapter=adapter,
                               source_name="audit", sealed_cursor=sealed_cursor, source_done=source_done)
        except Exception as error:
            _log.warning("Collector batch deferred for run %s (%s)", run_id, type(error).__name__)
        if status in _TERMINAL and _expired(completed_at, cutoff):
            try:
                with session_factory() as session, session.begin():
                    frozen = session.execute(update(Run).where(
                        Run.id == run_id, Run.status == status, Run.completed_at == completed_at,
                        Run.collector_frozen.is_(False),
                        ~_AUDIT_CURSOR.where(CollectorCursor.finalized.is_(True)).exists(),
                    ).values(collector_frozen=True)).rowcount
                    if frozen:
                        cursors = session.scalars(select(CollectorCursor).where(
                            CollectorCursor.run_id == run_id, CollectorCursor.source_name == "audit",
                        )).all()
                        if not cursors:
                            adapter_id = AUDIT_ADAPTERS[adapter_type]("", "").metadata().adapter_id
                            cursors = [save_batch(session, run_id=run_id, adapter_instance_id=adapter_id,
                                                  source_name="audit", cursor_value="", events=[])]
                        for cursor in cursors:
                            cursor.finalized = True
                if frozen:
                    _log.warning("Collector reconciliation timed out for run %s", run_id)
            except Exception as error:
                _log.warning("Collector reconciliation deferred for run %s (%s)", run_id, type(error).__name__)


def _expired(completed_at: str | None, cutoff: datetime) -> bool:
    try:
        completed = datetime.fromisoformat(completed_at)
    except (TypeError, ValueError):
        return False
    return completed.utcoffset() is not None and completed <= cutoff


def _unique_seal_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Clé dupliquée dans le sceau de collecte")
    return fields


def _read_seal(directory: Path, run_id: str) -> tuple[str | None, bool]:
    try:
        # Open the file once so validation and reading refer to the same descriptor.
        descriptor = os.open(directory / ".sealed-cursor", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, encoding="utf-8") as stream:
            if not S_ISREG(os.fstat(stream.fileno()).st_mode):
                return None, False
            seal = stream.read(2049)
    except (OSError, UnicodeError):
        return None, False
    if len(seal) > 2048:
        return None, False
    seal = seal.strip()
    if not seal.startswith("{"):
        if len(seal) > 1024:
            return None, False
        return ("" if seal == "[]" else seal or None), False
    try:
        confirmation = json.loads(seal, object_pairs_hook=_unique_seal_fields)
    except (ValueError, RecursionError):
        return None, False
    cursor = confirmation.get("cursor")
    if confirmation.get("run_id") != run_id or not isinstance(cursor, str) or len(cursor) > 1024:
        return None, False
    producers = confirmation.get("producers")
    if not isinstance(producers, dict) or set(producers) != {"waf", "target"}:
        return None, False
    if any(not isinstance(proof, dict) or proof.get("source_done") is not True
           for proof in producers.values()):
        return None, False
    return cursor, True


async def collect_periodically(session_factory, root: Path, interval: float, stop: asyncio.Event, *,
                               reconcile_seconds: int):
    while not stop.is_set():
        try:
            await asyncio.to_thread(collector_tick, session_factory, root,
                                    reconcile_seconds=reconcile_seconds)
        except Exception as error:
            _log.warning("Collector iteration deferred (%s)", type(error).__name__)
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except asyncio.TimeoutError:
            continue
