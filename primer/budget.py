"""Persistent estimated-spend guard. Provider billing remains authoritative."""
import json
import os
import uuid
from pathlib import Path

from .store import now


class Budget:
    def __init__(self, root):
        self.root = Path(root)
        self.journal = self.root / "budget-reservations.jsonl"

    def summary(self):
        traces = self.root / "api-events.jsonl"
        events = [json.loads(line) for line in traces.read_text().splitlines() if line] if traces.exists() else []
        reservations = [json.loads(line) for line in self.journal.read_text().splitlines() if line] if self.journal.exists() else []
        completed = {e.get("reservation_id") for e in events if e.get("estimated_usd") is not None}
        unresolved = [r for r in reservations if r["id"] not in completed]
        # A resumed request can create several log events for the same billable response.
        settled = {}
        legacy = []
        for event in events:
            identity = event.get('reservation_id')
            if identity and event.get('estimated_usd') is not None:
                settled[identity] = event['estimated_usd']
            elif not identity:
                legacy.append(event.get('estimated_usd') or 0)
        estimated = sum(settled.values()) + sum(legacy)
        reserved = sum(r["usd"] for r in unresolved)
        return {"estimated_usd": round(estimated, 6), "unresolved_reserved_usd": round(reserved, 6),
                "accounted_usd": round(estimated + reserved, 6), "api_attempts": len(events),
                "note": "Estimates and conservative reservations; not provider billing. Single-writer data directory required."}

    def reserve(self):
        limit = float(os.environ.get("PROJECT_BUDGET_USD", "100"))
        buffer = float(os.environ.get("BUDGET_RESERVE_USD", "20"))
        request = float(os.environ.get("REQUEST_RESERVE_USD", "5"))
        if min(limit, request) <= 0 or buffer < 0 or buffer >= limit:
            raise ValueError("Invalid project budget settings")
        summary = self.summary()
        if summary["accounted_usd"] + request > limit - buffer:
            raise RuntimeError("Project spend guard reached; preserve the configured demonstration reserve")
        record = {"id": uuid.uuid4().hex, "at": now(), "usd": request}
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        with self.journal.open("a") as stream:
            stream.write(json.dumps(record) + "\n")
        return record["id"]


def estimated_cost(usage, searches):
    names = ("INPUT_USD_PER_MILLION", "OUTPUT_USD_PER_MILLION", "SEARCH_USD_PER_CALL")
    if not all(os.environ.get(name) for name in names):
        return None
    input_rate, output_rate, search_rate = (float(os.environ[name]) for name in names)
    details = usage.get("input_tokens_details", {})
    cached = details.get("cached_tokens", 0)
    writes = details.get("cache_write_tokens", 0)
    ordinary = max(0, usage.get("input_tokens", 0) - cached - writes)
    cached_rate = float(os.environ.get("CACHED_INPUT_USD_PER_MILLION") or input_rate)
    write_rate = float(os.environ.get("CACHE_WRITE_USD_PER_MILLION") or input_rate * 2.5)
    return round((ordinary * input_rate + cached * cached_rate + writes * write_rate +
                  usage.get("output_tokens", 0) * output_rate) / 1e6 + searches * search_rate, 6)