"""Incident.io and memory hooks. Each one no-ops cleanly when its keys are missing."""

import json
import logging
import os
from pathlib import Path

import httpx

log = logging.getLogger("pretext.integrations")
MEMORY_FILE = Path(__file__).resolve().parent.parent / "data" / "memory.json"


def _alert(title: str, description: str, dedup_key: str, metadata: dict) -> None:
    url, token = os.environ.get("INCIDENT_IO_ALERT_URL"), os.environ.get("INCIDENT_IO_TOKEN")
    if not url or not token:
        log.info("incident.io not configured; skipped alert %r", title)
        return
    try:
        httpx.post(
            url,
            headers={"Authorization": f"Bearer {token}"},
            json={
                "title": title,
                "description": description,
                "deduplication_key": dedup_key,
                "status": "firing",
                "metadata": metadata,
            },
            timeout=10,
        ).raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("incident.io alert failed: %s", exc)


def fire_breach_incident(drill: dict) -> None:
    _alert(
        title=f"[Drill] {drill['persona']} ran the take-home test: simulated breach",
        description=f"Pretext drill {drill['id']}: {drill['judge']} took the bait. Holo is exploring the blast radius.",
        dedup_key=f"pretext-breach-{drill['id']}",
        metadata={"drill": drill["id"], "persona": drill["persona"], "kind": "breach"},
    )


def raise_training_ticket(drill: dict, focus: list[str]) -> None:
    _alert(
        title=f"[Training] Focus areas for {drill['persona']}",
        description="Train on: " + "; ".join(focus),
        dedup_key=f"pretext-training-{drill['id']}",
        metadata={"drill": drill["id"], "persona": drill["persona"], "kind": "training", "focus": focus},
    )


# Memory of which attacks worked on whom. Local JSON for now; Kar swaps in Cognee behind these two calls.
def remember(drill: dict) -> None:
    memory = json.loads(MEMORY_FILE.read_text(encoding="utf-8")) if MEMORY_FILE.exists() else []
    memory.append(
        {
            "persona": drill["persona"],
            "outcome": drill["status"],
            "hook": (drill.get("recon") or {}).get("hook"),
            "bait": "take-home test",
            "weaknesses": [e["kind"][6:] for e in drill["events"] if e["kind"].startswith("blast:")],
        }
    )
    MEMORY_FILE.parent.mkdir(exist_ok=True)
    MEMORY_FILE.write_text(json.dumps(memory, indent=2), encoding="utf-8")


def recall(persona: str) -> list[dict]:
    """Attacks that already worked, best first, to mutate for the next drill."""
    if not MEMORY_FILE.exists():
        return []
    memory = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    return [m for m in memory if m["outcome"] == "caught" and m["persona"] != persona]
