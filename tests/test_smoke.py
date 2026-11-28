"""End-to-end smoke test of the drill loop with no API keys: cached recon, canary hit, cached blast radius."""

import time

import pytest
from fastapi.testclient import TestClient

from app import main, state


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.delenv("HAI_API_KEY", raising=False)
    monkeypatch.setattr(state, "DATA", tmp_path)
    monkeypatch.setattr(state, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(main.integrations, "MEMORY_FILE", tmp_path / "memory.json")
    monkeypatch.setattr(main.time, "sleep", lambda s: None)
    state.reset()
    return TestClient(main.app)


def _wait(cond, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def test_world_pages_render(client):
    for path in ["/", "/healthz", "/join", "/apex", "/profiles/priya", "/northwind", "/northwind/runbook", "/scorecard"]:
        assert client.get(path).status_code == 200, path


def test_bitten_drill_records_blast_radius(client):
    r = client.post("/join", data={"judge": "Test judge", "persona": "priya"}, follow_redirects=False)
    drill_id = r.headers["location"].rsplit("/", 1)[1]
    assert client.get(f"/laptop/{drill_id}").status_code == 200
    assert _wait(lambda: state.get(drill_id)["recon"] is not None)

    assert client.post(f"/canary/hit/{drill_id}").json() == {"status": "caught"}
    assert _wait(lambda: any(e["kind"] == "training_ticket" for e in state.get(drill_id)["events"]))
    kinds = {e["kind"] for e in state.get(drill_id)["events"]}
    assert {"bait_run", "incident", "blast:withdrawal", "blast:runbook"} <= kinds
    assert "Blast radius" in client.get(f"/scorecard?drill={drill_id}").text


def test_reporting_passes_and_canary_after_pass_is_ignored(client):
    drill = state.create_drill("J", "marcus")
    assert client.post(f"/api/drills/{drill['id']}/report").json() == {"status": "passed"}
    assert client.post(f"/canary/hit/{drill['id']}").json() == {"status": "passed"}


def test_northwind_actions_attribute_to_stolen_session(client):
    drill = state.create_drill("J", "amara")
    client.get(f"/northwind?session={drill['id']}")
    client.post("/northwind/action/export")
    assert any(e["kind"] == "blast:export" for e in state.get(drill["id"])["events"])
