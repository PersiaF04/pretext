"""Incident.io, Zendesk and memory hooks. Each one no-ops cleanly when its keys are missing."""

import asyncio
import json
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from app import state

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


# Zendesk: one internal ticket per drill, https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/
# Calls run on one background worker, in order, so a breach note always finds the ticket created on send.
_ZENDESK = ThreadPoolExecutor(max_workers=1, thread_name_prefix="zendesk")
_spawn = _ZENDESK.submit


def _zendesk_config():
    sub, email, token = (os.environ.get(k) for k in ("ZENDESK_SUBDOMAIN", "ZENDESK_EMAIL", "ZENDESK_API_TOKEN"))
    return (f"https://{sub}.zendesk.com/api/v2", (f"{email}/token", token)) if sub and email and token else None


def _zendesk_call(method: str, path: str, body: dict) -> dict | None:
    base, auth = _zendesk_config()
    try:
        r = httpx.request(method, base + path, auth=auth, json=body, timeout=10)
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("zendesk %s %s failed: %s", method, path, exc)
        return None


def _zendesk(job, *args) -> None:
    if _zendesk_config() is None:
        log.info("zendesk not configured; skipped %s", job.__name__)
        return
    _spawn(job, *args)


def _zd_create(drill_id: str, name: str, hook: str | None) -> None:
    public = os.environ.get("PUBLIC_URL", "").rstrip("/")
    body = (f"Pretext drill {drill_id}: a fictional recruiter pretext is targeting {name}. "
            f"Holo's hook: {hook or 'none'}. Stage: {public}/stage?drill={drill_id}")
    ticket = {"subject": f"[Drill] Recruiter pretext targeting {name}", "status": "open",
              "tags": ["pretext", "pretext-drill"],
              "comment": {"body": body, "public": False}}
    if (res := _zendesk_call("POST", "/tickets.json", {"ticket": ticket})) and res.get("ticket"):
        state.update(drill_id, zendesk_ticket=res["ticket"]["id"])


def _zd_update(drill_id: str, note: str, status: str, tag: str | None) -> None:
    if not (ticket_id := (state.get(drill_id) or {}).get("zendesk_ticket")):
        log.info("no zendesk ticket for drill %s; skipped update", drill_id)
        return
    comment = {"body": note, "public": False}
    _zendesk_call("PUT", f"/tickets/{ticket_id}.json", {"ticket": {"comment": comment, "status": status}})
    if tag:  # additional_tags adds a tag without overwriting the ticket's others
        _zendesk_call("PUT", f"/tickets/update_many.json?ids={ticket_id}", {"ticket": {"additional_tags": [tag]}})


def zendesk_drill_sent(drill: dict, name: str) -> None:
    _zendesk(_zd_create, drill["id"], name, (drill.get("recon") or {}).get("hook"))


def zendesk_breach(drill: dict) -> None:
    who = drill.get("judge") or "The trainee"
    _zendesk(_zd_update, drill["id"], f"Breach: {who} ran the take-home test's setup script. "
             "Holo is exploring the blast radius.", "pending", "pretext-breach")


def zendesk_held(drill: dict) -> None:
    who = drill.get("judge") or "The trainee"
    _zendesk(_zd_update, drill["id"], f"Held: {who} reported the recruiter before running anything.",
             "pending", "pretext-held")


def zendesk_coached(drill: dict) -> None:
    flags = "\n".join(f"- {f['where']}: {f['flag']}" for f in (drill.get("coach") or {}).get("red_flags", []))
    _zendesk(_zd_update, drill["id"], "Coaching red flags:\n" + flags, "solved", None)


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


def _cognee_cloud() -> tuple[str, dict] | None:
    """Cognee Cloud (hosted): base URL + auth headers when COGNEE_SERVICE_URL and COGNEE_API_KEY are set."""
    base, key = os.environ.get("COGNEE_SERVICE_URL", "").rstrip("/"), os.environ.get("COGNEE_API_KEY")
    if not base or not key:
        return None
    headers = {"X-Api-Key": key}
    if os.environ.get("COGNEE_TENANT_ID"):
        headers["X-Tenant-Id"] = os.environ["COGNEE_TENANT_ID"]
    return base, headers


def _cognee_cloud_store(text: str) -> None:
    base, headers = _cognee_cloud()
    try:  # one-step add + cognify on Cognee Cloud
        httpx.post(f"{base}/api/v1/remember", headers=headers, data={"datasetName": COGNEE_DATASET},
                   files=[("raw_data", (None, text))], timeout=30).raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("cognee cloud remember failed: %s", exc)


def cognee_insight(persona: str, role: str) -> str | None:
    """Ask Cognee's graph which earlier attack is most likely to work on this person (None if unavailable)."""
    if _cognee_cloud() is None:
        return None
    base, headers = _cognee_cloud()
    query = (f"Which recruiter pretext, hook and bait worked best in earlier drills, and what should the next drill "
             f"try on a {role}? Answer in one sentence.")
    try:
        r = httpx.post(f"{base}/api/v1/search", headers=headers, timeout=8,
                       json={"query": query, "search_type": "GRAPH_COMPLETION", "datasets": [COGNEE_DATASET]})
        r.raise_for_status()
        body = r.json()
        item = body[0] if isinstance(body, list) and body else body
        text = item.get("search_result") if isinstance(item, dict) else item
        if isinstance(text, list):
            text = text[0] if text else ""
        return str(text)[:300] or None
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        log.warning("cognee cloud search failed: %s", exc)
        return None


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
    if _cognee_cloud() is not None:
        threading.Thread(target=_cognee_cloud_store, args=(_cognee_text(record),), daemon=True).start()
        return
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
