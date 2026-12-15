"""Per-job external call reservations survive worker restarts."""

import json
from hashlib import sha256

from app import report


class BudgetExceeded(RuntimeError):
    pass


async def external(state, kind, payload, fn):
    path = report.ROOT / state["id"] / "calls"
    path.mkdir(parents=True, exist_ok=True)
    key = sha256(json.dumps([kind, payload], sort_keys=True).encode()).hexdigest()
    cache = path / key
    if cache.exists():
        return json.loads(cache.read_bytes())
    # The single API process reserves synchronously before any await. A crash
    # between dispatch and persistence consumes a slot, even for failed calls.
    n = len(list(path.glob("*.reserved")))
    if n >= state.get("max_calls", 8):
        raise BudgetExceeded("external call limit")
    (path / f"{n}.reserved").touch(exist_ok=False)
    value = await fn()
    tmp = cache.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False))
    tmp.replace(cache)
    return value
