"""Drill state: an in-memory store persisted to data/state.json so a restart mid-demo loses nothing."""

import json
import threading
import time
import uuid
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
STATE_FILE = DATA / "state.json"
_lock = threading.Lock()
_drills: dict[str, dict] = {}


def _load() -> None:
    if STATE_FILE.exists():
        _drills.update(json.loads(STATE_FILE.read_text(encoding="utf-8")))


def _save() -> None:
    DATA.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(_drills, indent=2), encoding="utf-8")


def create_drill(judge: str, persona: str, profile_url: str | None = None, level: int = 1) -> dict:
    drill = {
        "id": uuid.uuid4().hex[:8],
        "judge": judge or "Anonymous judge",
        "persona": persona,
        "level": level,  # 2 = the harder drill after a trainee held
        "profile_url": profile_url or None,
        "created": time.time(),
        "status": "active",  # active | caught | passed
        "bitten_at": None,
        "recon": None,
        "live_urls": {},  # legacy
        "events": [],
        "holo": {},  # role -> {"status": running|done|cached, "live": url}
        "campaign_sent": False,
        "coach": None,
        "controls": [],  # Tollbridge security controls switched on for this drill (keys of WEAKNESSES)
    }
    with _lock:
        _drills[drill["id"]] = drill
        _save()
    add_event(drill["id"], "joined", f"{drill['judge']} is playing {persona}")
    return drill


def get(drill_id: str) -> dict | None:
    return _drills.get(drill_id)


def all_drills() -> list[dict]:
    return sorted(_drills.values(), key=lambda d: d["created"])


def update(drill_id: str, **fields) -> None:
    with _lock:
        if drill_id in _drills:
            _drills[drill_id].update(fields)
            _save()


def add_event(drill_id: str, kind: str, detail: str = "", prefer: bool = False) -> None:
    """Append an event. Each blast, fixed or blocked weakness counts once; `prefer` replaces its detail."""
    with _lock:
        drill = _drills.get(drill_id)
        if drill is None:
            return
        once = kind.startswith(("blast:", "fixed:", "blocked:"))
        existing = next((e for e in drill["events"] if e["kind"] == kind), None) if once else None
        if existing is not None:
            if prefer and detail:
                existing["detail"] = detail
                _save()
            return
        drill["events"].append({"t": time.time(), "kind": kind, "detail": detail})
        _save()


def reset() -> None:
    with _lock:
        _drills.clear()
        _save()


_load()
