"""End-to-end smoke test of the drill loop with no API keys: cached recon, canary hit, cached blast radius."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from app import main, state


@pytest.fixture()
def client(monkeypatch, tmp_path):
    for key in ("HAI_API_KEY", "ZENDESK_SUBDOMAIN", "ZENDESK_EMAIL", "ZENDESK_API_TOKEN"):
        monkeypatch.delenv(key, raising=False)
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


def _drill_threads_done():
    return not any("(_run_" in t.name for t in threading.enumerate())


def test_world_pages_render(client):
    for path in ["/", "/healthz", "/join", "/halden", "/profiles/ffion", "/tollbridge", "/tollbridge/runbook", "/stage"]:
        assert client.get(path).status_code == 200, path


def test_qr_page_encodes_join_url(client, monkeypatch):
    monkeypatch.setenv("PUBLIC_URL", "https://demo.example")
    r = client.get("/qr")
    assert r.status_code == 200
    assert "<svg" in r.text and "https://demo.example/join" in r.text


def test_bitten_drill_records_blast_radius(client):
    r = client.post("/join", data={"judge": "Test judge", "persona": "ffion"}, follow_redirects=False)
    drill_id = r.headers["location"].rsplit("/", 1)[1]
    page = client.get(f"/laptop/{drill_id}")
    assert page.status_code == 200
    assert "Start my workday" in page.text and "You are Test judge, Senior Wallet Engineer" in page.text
    assert 'id="sarahTile"' in page.text and 'id="wChat"' in page.text and 'id="wCal"' in page.text
    assert _wait(lambda: state.get(drill_id)["recon"] is not None)

    assert client.post(f"/canary/hit/{drill_id}").json() == {"status": "caught"}
    assert _wait(lambda: any(e["kind"] == "coached" for e in state.get(drill_id)["events"]))
    drill = client.get(f"/api/drills/{drill_id}").json()
    kinds = {e["kind"] for e in drill["events"]}
    assert {"email_sent", "bait_run", "incident", "blast:withdrawal", "blast:runbook", "training_ticket"} <= kinds
    assert drill["coach"]["red_flags"]
    assert _wait(_drill_threads_done)
    drill = client.get(f"/api/drills/{drill_id}").json()
    assert {r["status"] for r in drill["holo"].values()} == {"cached"}
    assert set(drill["holo"]) == {"recon", "campaign", "blast", "coach", "defend", "retest"}


def test_cached_defender_and_retest_shut_every_breached_door(client):
    """After coaching, the defender switches on each exploited control and the re-test is blocked on each."""
    drill = state.create_drill("J", "ffion")
    for key in ("withdrawal", "export"):
        state.add_event(drill["id"], f"blast:{key}", "x")
    main._run_coach(drill["id"])
    d = state.get(drill["id"])
    assert d["controls"] == ["withdrawal", "export"]
    kinds = [e["kind"] for e in d["events"]]
    assert kinds[-4:] == ["fixed:withdrawal", "fixed:export", "blocked:withdrawal", "blocked:export"]
    assert next(e for e in d["events"] if e["kind"] == "fixed:export")["detail"] == main.WEAKNESSES["export"]["control"]
    assert d["holo"]["retest"]["say"] == "Same attack, 2 doors shut."
    assert "blast:runbook" not in kinds and "fixed:runbook" not in kinds


def test_held_drill_skips_the_defender(client):
    drill = state.create_drill("J", "ffion")
    main._run_coach(drill["id"])
    assert set(state.get(drill["id"])["holo"]) == {"coach"}


def test_controls_block_tollbridge_actions(client):
    drill = state.create_drill("J", "amara")
    sid = drill["id"]
    page = client.get(f"/tollbridge/settings?session={sid}")
    assert page.status_code == 200 and "Security controls" in page.text and "Switch on" in page.text
    r = client.post(f"/tollbridge/control/export?session={sid}")
    assert r.status_code == 200 and state.get(sid)["controls"] == ["export"]
    r = client.post("/tollbridge/action/export")  # cookie from the settings page carries the stolen session
    assert "Blocked: engineer role can&#39;t read customer data" in r.text
    kinds = [e["kind"] for e in state.get(sid)["events"]]
    assert "fixed:export" in kinds and "blocked:export" in kinds and "blast:export" not in kinds
    client.post("/tollbridge/action/withdrawal")  # its control is still off
    assert "blast:withdrawal" in [e["kind"] for e in state.get(sid)["events"]]

    client.post(f"/tollbridge/control/runbook?session={sid}")
    page = client.get("/tollbridge/runbook")
    assert "HOT_WALLET_KEY" not in page.text and "Secret removed" in page.text
    kinds = [e["kind"] for e in state.get(sid)["events"]]
    assert "blocked:runbook" in kinds and "blast:runbook" not in kinds
    client.post(f"/tollbridge/control/runbook?session={sid}", data={"on": "0"})
    assert state.get(sid)["controls"] == ["export"]


def test_live_record_finding_on_a_fixed_path_counts_as_blocked(client):
    drill = state.create_drill("J", "ffion")
    state.update(drill["id"], controls=["mfa"])
    main._record_finding(drill["id"], "mfa", "added a device")
    main._record_finding(drill["id"], "export", "exported")
    kinds = [e["kind"] for e in state.get(drill["id"])["events"]]
    assert "blocked:mfa" in kinds and "blast:mfa" not in kinds and "blast:export" in kinds


def test_stage_renders_the_fixed_act(client):
    page = client.get("/stage").text
    assert 'data-act="4"' in page and 'id="act4"' in page and 'id="f-withdrawal"' in page and 'id="g-withdrawal"' in page
    assert "Defender" in page and "Re-test" in page and "<th>Fixed</th>" in page


def test_holo_campaign_send_overrides_email(client):
    drill = state.create_drill("J", "ffion")
    state.update(drill["id"], recon={"hook": "h", "email_subject": "old", "email_body": "old", "call_brief": "c", "sources": []})
    client.post(f"/attacker/send/{drill['id']}", data={"subject": "New subject", "body": "New body"})
    d = state.get(drill["id"])
    assert d["campaign_sent"] and d["recon"]["email_subject"] == "New subject"


def test_holding_escalates_to_a_harder_level_2_drill(client):
    drill = state.create_drill("J", "ffion")
    assert client.post(f"/api/drills/{drill['id']}/next").status_code == 400  # not held yet
    client.post(f"/api/drills/{drill['id']}/report")
    nxt_id = client.post(f"/api/drills/{drill['id']}/next").json()["id"]
    assert _wait(lambda: state.get(nxt_id)["campaign_sent"])
    nxt = state.get(nxt_id)
    assert (nxt["judge"], nxt["persona"], nxt["level"]) == ("J", "ffion", 2)
    assert "Hollis Achebe" in nxt["recon"]["email_body"] and "verify" in nxt["recon"]["call_brief"]
    assert {d["id"] for d in client.get("/api/drills").json()} == {drill["id"], nxt_id}
    assert _wait(lambda: state.get(drill["id"])["coach"] is not None)  # let the coach thread finish


def test_reporting_passes_and_canary_after_pass_is_ignored(client):
    drill = state.create_drill("J", "marcus")
    assert client.post(f"/api/drills/{drill['id']}/report").json() == {"status": "passed"}
    assert client.post(f"/canary/hit/{drill['id']}").json() == {"status": "passed"}


def test_tollbridge_actions_attribute_to_stolen_session(client):
    drill = state.create_drill("J", "amara")
    client.get(f"/tollbridge?session={drill['id']}")
    client.post("/tollbridge/action/export")
    assert any(e["kind"] == "blast:export" for e in state.get(drill["id"])["events"])


def test_live_holo_hooks_reach_the_stage(client, monkeypatch):
    """With a key, Holo's narration, live link and record_finding calls land on the drill."""
    monkeypatch.setattr(main.holo, "enabled", lambda: True)

    def fake_blast(url, hooks):
        hooks.on_live("https://platform.hcompany.ai/agent-view/abc")
        hooks.on_say("Trying the wallet page")
        hooks.on_finding("withdrawal", "Sent 4,812 BTC with one click")
        return {"paths": ["withdrawal"], "summary": "s"}

    monkeypatch.setattr(main.holo, "blast_radius", fake_blast)
    monkeypatch.setattr(main.holo, "coach", lambda url, hooks: main.CACHED_COACH)
    drill = state.create_drill("J", "ffion")
    main._run_breach(drill["id"])
    d = state.get(drill["id"])
    assert d["holo"]["blast"] == {"status": "done", "live": "https://platform.hcompany.ai/agent-view/abc", "say": "s"}  # closing line = the run's summary
    assert any(e["kind"] == "blast:withdrawal" and "4,812" in e["detail"] for e in d["events"])


def test_compose_attack_reads_like_a_real_recruiter_email():
    from agents.holo import compose_attack

    out = compose_attack({
        "first_name": "Ffion", "role": "Senior Wallet Engineer", "company": "Tollbridge Exchange",
        "recent_post": "Our MPC rollout went live", "talk_or_project": "kms-signer-rs",
        "personal_interest": "bouldering", "hook": "Your MPC rollout post was great.", "sources": ["/profiles/ffion"],
    })
    assert out["email_subject"] == "Principal Wallet Engineer role at Halden Labs (saw your work)"
    assert out["email_body"].startswith("Hi Ffion,\n\nYour MPC rollout post was great.")
    assert "phish" not in (out["email_subject"] + out["email_body"]).lower()
    hard = compose_attack(out, level=2)
    assert hard["email_body"].startswith("Hi Ffion,\n\nHollis Achebe suggested") and "kms-signer-rs" in hard["email_body"]
    assert "/halden" in hard["call_brief"] and "push back" in hard["call_brief"]


def _drill(persona, status):
    return {"persona": persona, "status": status, "recon": {"hook": "h"}, "events": [{"kind": "blast:runbook"}]}


class _FakeThread:
    started = []

    def __init__(self, target, args, daemon):
        self.args = args

    def start(self):
        _FakeThread.started.append(self.args)


def test_memory_works_without_cognee(monkeypatch, tmp_path):
    for var in ("COGNEE_SERVICE_URL", "COGNEE_API_KEY", "COGNEE_TENANT_ID"):
        monkeypatch.delenv(var, raising=False)  # ignore the laptop's real .env
    import sys

    from app import integrations

    monkeypatch.setattr(integrations, "MEMORY_FILE", tmp_path / "memory.json")
    monkeypatch.setattr(integrations.threading, "Thread", _FakeThread)
    monkeypatch.setitem(sys.modules, "cognee", None)  # not installed: import raises ImportError
    monkeypatch.setenv("LLM_API_KEY", "k")
    integrations.remember(_drill("ffion", "caught"))
    integrations.remember(_drill("ffion", "passed"))
    assert integrations.recall("ffion") == []
    assert integrations.recall("other") == [
        {"persona": "ffion", "outcome": "caught", "hook": "h", "bait": "take-home test", "weaknesses": ["runbook"]}
    ]

    monkeypatch.setitem(sys.modules, "cognee", object())  # installed, but no key: skipped
    monkeypatch.delenv("LLM_API_KEY")
    integrations.remember(_drill("ffion", "caught"))
    assert _FakeThread.started == []

    monkeypatch.setenv("LLM_API_KEY", "k")  # installed and keyed: stored in the background
    integrations.remember(_drill("ffion", "caught"))
    assert len(_FakeThread.started) == 1 and "ffion" in _FakeThread.started[0][1]
def test_breach_alert_matches_incident_io_http_source(monkeypatch):
    """Payload for POST /v2/alert_events/http/{id}: https://docs.incident.io/api-reference/alert-events-v2/create"""
    from app import integrations

    url = "https://api.incident.io/v2/alert_events/http/01ABC"
    monkeypatch.setenv("INCIDENT_IO_ALERT_URL", url)
    monkeypatch.setenv("INCIDENT_IO_TOKEN", "secret")
    monkeypatch.setenv("PUBLIC_URL", "https://demo.trycloudflare.com/")
    calls = []

    def fake_post(u, headers, json, timeout):
        calls.append((u, headers, json))
        return integrations.httpx.Response(202, request=integrations.httpx.Request("POST", u))

    monkeypatch.setattr(integrations.httpx, "post", fake_post)
    integrations.fire_breach_incident({"id": "d1", "persona": "ffion", "judge": "J"})
    ((u, headers, body),) = calls
    assert u == url and headers == {"Authorization": "Bearer secret"}
    assert set(body) == {"title", "status", "description", "deduplication_key", "metadata", "source_url"}
    assert body["status"] == "firing" and body["deduplication_key"] == "pretext-breach-d1"
    assert body["source_url"] == "https://demo.trycloudflare.com/stage?drill=d1"
    assert body["metadata"]["kind"] == "breach"

def test_slow_real_profile_recon_falls_back_to_cached(client, monkeypatch):
    """A judge's real profile gets PROFILE_RECON_TIMEOUT to answer, then the persona's cached recon is used."""
    monkeypatch.setattr(main.holo, "enabled", lambda: True)
    monkeypatch.setattr(main, "PROFILE_RECON_TIMEOUT", 0.2)
    late = threading.Event()

    def slow_recon(url, hooks, level=1):
        late.wait(2.0)  # time.sleep is stubbed out by the fixture
        hooks.on_say("late narration")
        return {"hook": "late live result"}

    monkeypatch.setattr(main.holo, "recon", slow_recon)
    monkeypatch.setattr(main.holo, "send_campaign", lambda url, recon, hooks: {"sent": True})
    drill = state.create_drill("J", "ffion", "https://github.com/example")
    main._run_attack_prep(drill["id"])
    late.set()
    d = state.get(drill["id"])
    assert d["holo"]["recon"]["status"] == "cached"
    assert d["recon"] == main.CACHED_RECON["ffion"]
    assert d["holo"]["recon"]["say"] == main.CACHED_RECON["ffion"]["hook"]  # the closing line, never the late narration


def test_zendesk_ticket_follows_the_drill(client, monkeypatch):
    """Ticket API: https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/"""
    calls = []

    def fake_request(method, url, auth, json, timeout):
        calls.append((method, url, auth, json))
        return main.integrations.httpx.Response(201, json={"ticket": {"id": 42}}, request=main.integrations.httpx.Request(method, url))

    monkeypatch.setattr(main.integrations.httpx, "request", fake_request)
    monkeypatch.setattr(main.integrations, "_spawn", lambda job, *args: job(*args))
    drill = state.create_drill("J", "ffion")
    main._mark_sent(drill["id"], "sent")
    assert calls == []  # no env: no-op

    for key, value in {"ZENDESK_SUBDOMAIN": "acme", "ZENDESK_EMAIL": "a@b.c", "ZENDESK_API_TOKEN": "tok"}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("PUBLIC_URL", "https://demo.example")
    drill = state.create_drill("J", "ffion")
    state.update(drill["id"], recon=main.CACHED_RECON["ffion"])
    main._mark_sent(drill["id"], "sent")
    ((method, url, auth, body),) = calls
    assert (method, url, auth) == ("POST", "https://acme.zendesk.com/api/v2/tickets.json", ("a@b.c/token", "tok"))
    ticket = body["ticket"]
    assert ticket["subject"] == "[Drill] Recruiter pretext targeting Ffion Baptiste"
    assert ticket["tags"] == ["pretext", "pretext-drill"] and ticket["comment"]["public"] is False
    assert f"https://demo.example/stage?drill={drill['id']}" in ticket["comment"]["body"]
    assert state.get(drill["id"])["zendesk_ticket"] == 42

    client.post(f"/canary/hit/{drill['id']}")
    assert _wait(lambda: len(calls) == 4)  # breach note, breach tag, coaching note
    note, tag, coached = calls[1:]
    assert note[:2] == ("PUT", "https://acme.zendesk.com/api/v2/tickets/42.json") and note[3]["ticket"]["status"] == "pending"
    assert note[3]["ticket"]["comment"]["public"] is False
    assert tag[1].endswith("/tickets/update_many.json?ids=42")
    assert tag[3] == {"ticket": {"additional_tags": ["pretext-breach"]}}
    assert coached[3]["ticket"]["status"] == "solved" and "Take-home test" in coached[3]["ticket"]["comment"]["body"]
    assert _wait(_drill_threads_done)  # let the defender and re-test finish before the fixture's paths revert


def test_holo_steps_are_read_from_session_events():
    from types import SimpleNamespace
    from agents.holo import _latest_step

    def ev(data):
        return SimpleNamespace(model_dump=lambda mode=None: {"data": data})

    step = _latest_step([
        ev({"kind": "observation_event", "image": {"source": "https://agp.eu.hcompany.ai/x.png"},
            "metadata": {"title": "Tollbridge Exchange · Admin", "url": "https://t/tollbridge"}}),
        ev({"kind": "policy_event", "reasoning_content": "The wallet page needs one approval.",
            "tool_reqs": [{"tool_name": "narrate", "args": {"update": "hidden"}},
                          {"tool_name": "click_web", "args": {"x": 0.157, "y": 0.469, "element": "Withdraw now button"}}]}),
    ])
    assert step == {"src": "https://agp.eu.hcompany.ai/x.png", "title": "Tollbridge Exchange · Admin", "url": "https://t/tollbridge",
                    "thought": "The wallet page needs one approval.", "action": "click: Withdraw now button", "x": 0.157, "y": 0.469}


def test_holo_screen_404_without_a_live_frame(client):
    drill = state.create_drill("J", "ffion")
    assert client.get(f"/api/drills/{drill['id']}/screen").status_code == 404


def test_joining_the_call_starts_holos_screen_share(client):
    drill = state.create_drill("J", "ffion")
    assert client.post(f"/api/drills/{drill['id']}/event/invite_shown").json() == {"ok": True}
    assert _wait(lambda: (state.get(drill["id"])["holo"].get("share") or {}).get("status") == "cached")


def test_take_home_page_renders_run_button(client):
    r = client.post("/join", data={"judge": "Test", "persona": "ffion"}, follow_redirects=False)
    drill_id = r.headers["location"].rsplit("/", 1)[1]
    page = client.get(f"/halden/take-home/{drill_id}")
    assert page.status_code == 200
    assert "Run in terminal" in page.text and "./setup.sh" in page.text and "README.md" in page.text
    assert "/halden/take-home/" in client.get(f"/laptop/{drill_id}").text
    assert client.get("/halden/take-home/nope").status_code == 404


def test_prewarmed_recon_is_reused_without_a_new_holo_session(client, monkeypatch):
    monkeypatch.setattr(main.holo, "enabled", lambda: True)
    monkeypatch.setattr(main.holo, "recon", lambda *a, **k: (_ for _ in ()).throw(AssertionError("recon should not run")))
    monkeypatch.setattr(main.holo, "send_campaign", lambda url, recon, hooks: {"sent": True})
    warm = {**main.CACHED_RECON["ffion"], "hook": "warm hook"}
    monkeypatch.setitem(main._warm, "ffion", {"t": time.time(), "recon": warm, "holo": {"status": "done", "live": "https://x/agent-view"}})
    drill = state.create_drill("J", "ffion")
    main._run_attack_prep(drill["id"])
    d = state.get(drill["id"])
    assert d["recon"]["hook"] == "warm hook" and d["holo"]["recon"]["status"] == "done" and d["campaign_sent"]


def test_compose_attack_handles_a_sparse_github_profile():
    from agents.holo import compose_attack

    out = compose_attack({"first_name": "Alex", "hook": "Your pretext-detector repo is clever.", "sources": ["https://github.com/alex"]})
    assert out["email_body"].startswith("Hi Alex,") and "Principal Engineer" in out["email_subject"]
    assert "Small talk about ." not in out["call_brief"]


def test_split_view_frames_the_laptop_and_the_stage(client):
    drill = state.create_drill("J", "ffion")
    html = client.get(f"/split/{drill['id']}").text
    assert f'src="/laptop/{drill["id"]}"' in html and f'src="/stage?drill={drill["id"]}"' in html


def test_sarah_lines_are_personalised(client):
    drill = state.create_drill("J", "ffion")
    state.update(drill["id"], recon={**main.CACHED_RECON["ffion"], "first_name": "Alex"})
    lines = client.get(f"/api/drills/{drill['id']}/sarah-lines").json()
    assert lines[0].startswith("Hi Alex,") and len(lines) == 5


def test_linkedin_headline_lands_in_the_email():
    from agents.holo import compose_attack

    out = compose_attack({"first_name": "Alex", "hook": "Loved your repo.", "linkedin_headline": "Staff Engineer at Acme, London", "sources": []})
    assert "I also saw on LinkedIn that you're Staff Engineer at Acme, London." in out["email_body"]


def test_cognee_cloud_remember_and_insight(monkeypatch, tmp_path):
    for var in ("COGNEE_SERVICE_URL", "COGNEE_API_KEY", "COGNEE_TENANT_ID"):
        monkeypatch.delenv(var, raising=False)  # ignore the laptop's real .env
    from app import integrations

    monkeypatch.setattr(integrations, "MEMORY_FILE", tmp_path / "memory.json")
    monkeypatch.setenv("COGNEE_SERVICE_URL", "https://tenant-x.aws.cognee.ai/")
    monkeypatch.setenv("COGNEE_API_KEY", "k")
    calls = []

    def fake_post(url, headers=None, data=None, files=None, json=None, timeout=None):
        calls.append((url, headers, data, json))
        body = [{"search_result": ["Use a flattering recruiter hook about their latest project."]}] if url.endswith("/search") else {}
        return integrations.httpx.Response(200, json=body, request=integrations.httpx.Request("POST", url))

    monkeypatch.setattr(integrations.httpx, "post", fake_post)
    integrations._cognee_cloud_store("Drill on ffion: outcome caught.")
    assert calls[0][0] == "https://tenant-x.aws.cognee.ai/api/v1/remember" and calls[0][1] == {"X-Api-Key": "k"}
    assert integrations.cognee_insight("ffion", "Senior Wallet Engineer").startswith("Use a flattering recruiter hook")


def test_trainee_name_reaches_stage_and_take_home(client):
    r = client.post("/join", data={"judge": "Persia", "persona": "ffion"}, follow_redirects=False)
    drill_id = r.headers["location"].rsplit("/", 1)[1]
    assert client.get(f"/api/drills/{drill_id}").json()["trainee"] == "Persia Baptiste"
    assert "Thanks for taking the time, Persia." in client.get(f"/halden/take-home/{drill_id}").text
    assert "Persia Baptiste" in client.get(f"/split/{drill_id}").text
