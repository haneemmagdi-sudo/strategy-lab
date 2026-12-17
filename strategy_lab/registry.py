"""Append-only research log. Every lock, dev run and holdout run is recorded, so selection bias is visible."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional


def _path(root: str) -> str:
    d = os.path.join(root, "registry")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "registry.jsonl")


def append(root: str, event: Dict[str, object]) -> None:
    event = {"ts_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), **event}
    with open(_path(root), "a", encoding="utf-8") as f:
        f.write(json.dumps(event, sort_keys=True, ensure_ascii=False) + "\n")


def load(root: str) -> List[Dict[str, object]]:
    p = _path(root)
    if not os.path.exists(p):
        return []
    with open(p, "r", encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def family_size(root: str, family: str) -> int:
    return len({e["hypothesis_id"] for e in load(root) if e.get("event") == "lock" and e.get("family") == family})


def find(root: str, event: str, hypothesis_id: str, hash_: str) -> List[Dict[str, object]]:
    return [e for e in load(root) if e.get("event") == event and e.get("hypothesis_id") == hypothesis_id and e.get("hash") == hash_]
