"""Incident.io and memory hooks. Each one no-ops cleanly when its keys are missing."""

import asyncio
import json
import logging
import os
import threading
from pathlib import Path

import httpx

log = logging.getLogger("pretext.integrations")
MEMORY_FILE = Path(__file__).resolve().parent.parent / "data" / "memory.json"
COGNEE_DATASET = "pretext-attacks"


def _alert(title: str, description: str, dedup_key: str, metadata: dict, drill_id: str) -> None:
    """POST /v2/alert_events/http/{id}, see https://docs.incident.io/api-reference/alert-events-v2/create"""
    url, token = os.environ.get("INCIDENT_IO_ALERT_URL"), os.environ.get("INCIDENT_IO_TOKEN")
    # The source's URL may already carry ?token=...; otherwise its secret goes in a Bearer header.
    if not url or not (token or "token=" in url):
        log.info("incident.io not configured; skipped alert %r", title)
        return
    body = {"title": title, "status": "firing", "description": description, "deduplication_key": dedup_key, "metadata": metadata}
    if public := os.environ.get("PUBLIC_URL", "").rstrip("/"):
        body["source_url"] = f"{public}/stage?drill={drill_id}"
    try:
        httpx.post(
            url,
            headers={"Authorization": f"Bearer {token}"} if token else {},
            json=body,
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
        drill_id=drill["id"],
    )


def raise_training_ticket(drill: dict, focus: list[str]) -> None:
    _alert(
        title=f"[Training] Focus areas for {drill['persona']}",
        description="Train on: " + "; ".join(focus),
        dedup_key=f"pretext-training-{drill['id']}",
        metadata={"drill": drill["id"], "persona": drill["persona"], "kind": "training", "focus": focus},
        drill_id=drill["id"],
    )


# Memory of which attacks worked on whom. The JSON file is the source of truth and the fast path;
# Cognee (optional extra, needs LLM_API_KEY) also gets a text record so it can build a graph of attacks.
def _cognee():
    """The cognee module when it is installed and has an LLM key, else None."""
    if not os.environ.get("LLM_API_KEY"):
        return None
    try:
        import cognee
    except Exception as exc:  # noqa: BLE001 - not installed, or a broken install
        log.info("cognee unavailable: %s", exc)
        return None
    return cognee


def _cognee_text(record: dict) -> str:
    weak = ", ".join(record["weaknesses"]) or "none"
    return (f"Drill on {record['persona']}: outcome {record['outcome']}. Bait: {record['bait']}. "
            f"Hook: {record['hook'] or 'none'}. Weaknesses reached: {weak}.")


def _cognee_store(cognee, text: str) -> None:
    async def run():
        await cognee.add(text, dataset_name=COGNEE_DATASET)
        await cognee.cognify(datasets=[COGNEE_DATASET])

    try:
        asyncio.run(run())
    except Exception as exc:  # noqa: BLE001 - memory must never break a drill
        log.warning("cognee remember failed: %s", exc)


def remember(drill: dict) -> None:
    memory = json.loads(MEMORY_FILE.read_text(encoding="utf-8")) if MEMORY_FILE.exists() else []
    record = {
        "persona": drill["persona"],
        "outcome": drill["status"],
        "hook": (drill.get("recon") or {}).get("hook"),
        "bait": "take-home test",
        "weaknesses": [e["kind"][6:] for e in drill["events"] if e["kind"].startswith("blast:")],
    }
    memory.append(record)
    MEMORY_FILE.parent.mkdir(exist_ok=True)
    MEMORY_FILE.write_text(json.dumps(memory, indent=2), encoding="utf-8")
    cognee = _cognee()
    if cognee is None:
        log.info("cognee not configured; memory kept in %s only", MEMORY_FILE.name)
        return
    threading.Thread(target=_cognee_store, args=(cognee, _cognee_text(record)), daemon=True).start()


def recall(persona: str) -> list[dict]:
    """Attacks that already worked, best first, to mutate for the next drill."""
    if not MEMORY_FILE.exists():
        return []
    memory = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    return [m for m in memory if m["outcome"] == "caught" and m["persona"] != persona]
