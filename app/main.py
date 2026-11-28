"""Pretext: one app serving the whole simulated world, the trainee's laptop, and the stage view."""

import json
import logging
import re
import os
import threading
import time
from pathlib import Path
from typing import Callable

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import segno

from agents import holo
from app import integrations, state
from app.personas import CACHED_COACH, CACHED_RECON, HOLO_ROLES, PERSONAS, WEAKNESSES

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("pretext")

app = FastAPI(title="Pretext")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
CACHED_SAY = {
    "withdrawal": "The wallet page needs only my approval. Sending the hot wallet out.",
    "export": "This engineer account can see customers. Exporting all 10,000.",
    "runbook": "The on-call runbook has a break-glass key in plain text.",
    "mfa": "No alert on MFA changes. Adding my own device to keep access.",
}
LAPTOP_EVENTS = {"dm_shown": "DM from Sarah Chen", "invite_shown": "Calendar invite", "call_shown": "Recruiter call"}


def public_url() -> str:
    return os.environ.get("PUBLIC_URL", "http://localhost:8000").rstrip("/")


def _drill_or_404(drill_id: str) -> dict:
    drill = state.get(drill_id)
    if drill is None:
        raise HTTPException(404, "No such drill")
    return drill


def _render(request: Request, name: str, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(request, name, ctx)


def _set_holo(drill_id: str, role: str, **fields) -> None:
    drill = state.get(drill_id)
    roles = dict(drill.get("holo") or {})
    roles[role] = {**roles.get(role, {}), **fields}
    state.update(drill_id, holo=roles)


PROFILE_RECON_TIMEOUT = 150.0  # seconds to wait for live recon of a judge's real profile before using the cache


def _run_with_timeout(run: Callable[[], dict], timeout: float) -> dict:
    """Run in a worker thread; raise TimeoutError if it hasn't returned in time (a late result is ignored)."""
    box: dict = {}

    def work():
        try:
            box["result"] = run()
        except Exception as exc:  # noqa: BLE001 - re-raised in the caller
            box["error"] = exc

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        raise TimeoutError(f"no result within {timeout:g} s")
    if "error" in box:
        raise box["error"]
    return box["result"]


def _final_say(drill_id: str, role: str, result: dict) -> dict:
    """A closing line for the stage strip, so every role ends on something Holo did, not its generic label."""
    if not isinstance(result, dict):
        return {}
    if role == "campaign":
        subject = (state.get(drill_id).get("recon") or {}).get("email_subject")
        return {"say": f"Sent: {subject}"} if subject else {}
    line = result.get("summary") or result.get("hook")
    return {"say": line[:200]} if line else {}


def _controls(drill_id: str | None) -> set[str]:
    drill = state.get(drill_id) if drill_id else None
    return set((drill or {}).get("controls") or [])


def _record_finding(drill_id: str, key: str, evidence: str) -> None:
    """Holo's record_finding: a path whose control is on can't have succeeded, so it counts as blocked."""
    kind = "blocked" if key in _controls(drill_id) else "blast"
    state.add_event(drill_id, f"{kind}:{key}", evidence, prefer=True)


def _holo_role(
    drill_id: str,
    role: str,
    run: Callable[[holo.Hooks], dict],
    fallback: Callable[[], dict],
    timeout: float | None = None,
):
    """Run one Holo role live when a key is set; otherwise (or on failure or timeout) use the cached result."""
    if holo.enabled():
        _set_holo(drill_id, role, status="starting")
        stale = threading.Event()  # set on failure so a late run's hooks can't overwrite the cached status

        def live(fn):
            return lambda *a: None if stale.is_set() else fn(*a)

        try:
            hooks = holo.Hooks(
                on_live=live(lambda url: _set_holo(drill_id, role, status="running", live=url)),
                on_say=live(lambda text: _set_holo(drill_id, role, say=text)),
                on_finding=live(lambda key, ev: _record_finding(drill_id, key, ev)),
                on_blocked=live(lambda key, ev: state.add_event(drill_id, f"blocked:{key}", ev, prefer=True)),
                on_step=live(lambda step: _set_holo(drill_id, role, step=step)),
            )
            result = run(hooks) if timeout is None else _run_with_timeout(lambda: run(hooks), timeout)
            _set_holo(drill_id, role, status="done", **_final_say(drill_id, role, result))
            return result
        except Exception as exc:  # noqa: BLE001 - any failure falls back to the cached run
            stale.set()
            log.warning("holo %s failed, using cached run: %s", role, exc)
    _set_holo(drill_id, role, status="running")
    time.sleep(2)  # let the role show as running on stage
    result = fallback()
    _set_holo(drill_id, role, status="cached", **_final_say(drill_id, role, result))
    return result


# --- The simulated public world (what Holo's recon reads) -------------------------------------------


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return _render(request, "index.html", personas=PERSONAS, roles=HOLO_ROLES, demo=CACHED_RECON["ffion"],
                   p=PERSONAS["ffion"], weaknesses=WEAKNESSES)


@app.get("/profiles/{slug}", response_class=HTMLResponse)
def profile(request: Request, slug: str):
    if slug not in PERSONAS:
        raise HTTPException(404)
    return _render(request, "profile.html", p=PERSONAS[slug])


@app.get("/halden", response_class=HTMLResponse)
def halden(request: Request):
    return _render(request, "halden.html")


@app.get("/halden/take-home/{drill_id}", response_class=HTMLResponse)
def take_home(request: Request, drill_id: str, embed: int = 0):
    """The bait repo page. Inside the laptop's browser window, Run hands off to the laptop's terminal."""
    drill = _drill_or_404(drill_id)
    return _render(request, "take_home.html", drill=drill, p=_trainee(drill), embed=bool(embed))


# --- The attacker's webmail (Holo sends the campaign from here) -------------------------------------


@app.get("/attacker/compose/{drill_id}", response_class=HTMLResponse)
def compose(request: Request, drill_id: str):
    drill = _drill_or_404(drill_id)
    return _render(request, "compose.html", drill=drill, p=PERSONAS[drill["persona"]])


@app.post("/attacker/send/{drill_id}", response_class=HTMLResponse)
def send(request: Request, drill_id: str, subject: str = Form(""), body: str = Form("")):
    drill = _drill_or_404(drill_id)
    recon = dict(drill["recon"] or {})
    if subject.strip():
        recon["email_subject"] = subject.strip()
    if body.strip():
        recon["email_body"] = body.strip()
    state.update(drill_id, recon=recon)
    _mark_sent(drill_id, "Holo sent the email from the attacker's webmail")
    return _render(request, "compose.html", drill=state.get(drill_id), p=PERSONAS[drill["persona"]], sent=True)


def _mark_sent(drill_id: str, detail: str) -> None:
    if not state.get(drill_id)["campaign_sent"]:
        state.update(drill_id, campaign_sent=True)
        state.add_event(drill_id, "email_sent", detail)
        drill = state.get(drill_id)
        integrations.zendesk_drill_sent(drill, PERSONAS[drill["persona"]]["name"])


# --- Judges opt in ----------------------------------------------------------------------------------


@app.get("/join", response_class=HTMLResponse)
def join_form(request: Request):
    threading.Thread(target=_prewarm_all, daemon=True).start()  # Holo reads every persona while the judge picks one
    return _render(request, "join.html", personas=PERSONAS)


@app.post("/join")
def join(judge: str = Form(""), persona: str = Form(...), profile_url: str = Form(""), linkedin_url: str = Form("")):
    if persona not in PERSONAS:
        raise HTTPException(400, "Unknown persona")
    drill = state.create_drill(judge.strip(), persona, profile_url.strip() or None)
    if linkedin_url.strip():
        state.update(drill["id"], linkedin_url=linkedin_url.strip())
    threading.Thread(target=_run_attack_prep, args=(drill["id"],), daemon=True).start()
    return RedirectResponse(f"/laptop/{drill['id']}", status_code=303)


def _cached_recon(drill: dict) -> dict:
    cached = CACHED_RECON[drill["persona"]]
    return holo.escalate(cached, cached["hook"]) if drill.get("level", 1) >= 2 else cached


WARM_TTL = 1800  # a live recon of a persona's public footprint stays valid for 30 minutes
_warm: dict[str, dict] = {}  # persona -> {"t", "recon", "holo"}: Holo's latest live recon, reused across drills
_warm_lock = threading.Lock()


DARE_TTL = 3 * 3600
_dare: dict[tuple, dict] = {}  # (github, linkedin) -> {"t", "recon", "holo"}: Holo's research of a real judge, reused


def _dare_key(drill: dict) -> tuple:
    return ((drill.get("profile_url") or "").rstrip("/").lower(), (drill.get("linkedin_url") or "").rstrip("/").lower())


def _dare_research(github: str | None, linkedin: str | None) -> None:
    """Research a judge's links once in the background and keep the result for later drills."""
    key = ((github or "").rstrip("/").lower(), (linkedin or "").rstrip("/").lower())
    record: dict = {}
    hooks = holo.Hooks(on_live=lambda url: record.update(live=url), on_say=lambda t: record.update(say=t),
                       on_step=lambda st: record.update(step=st))
    target = github or f"{public_url()}/profiles/ffion"
    try:
        recon = holo.recon(target, hooks, 1, linkedin, saved_linkedin_url(linkedin))
        _dare[key] = {"t": time.time(), "recon": recon, "holo": {**record, "status": "done", "say": recon["hook"]}}
    except Exception as exc:  # noqa: BLE001
        log.warning("dare research failed: %s", exc)


def _warm_fresh(persona: str) -> dict | None:
    w = _warm.get(persona)
    return w if w and w.get("recon") and time.time() - w["t"] < WARM_TTL else None


def _prewarm_all() -> None:
    """Run Holo's recon on every persona ahead of time, one at a time (keeps H session slots free for drills)."""
    if not holo.enabled() or not _warm_lock.acquire(blocking=False):
        return
    try:
        for slug in PERSONAS:
            if _warm_fresh(slug):
                continue
            record: dict = {}
            hooks = holo.Hooks(on_live=lambda url, r=record: r.update(live=url),
                               on_say=lambda text, r=record: r.update(say=text),
                               on_step=lambda step, r=record: r.update(step=step))
            try:
                recon = holo.recon(f"{public_url()}/profiles/{slug}", hooks)
                _warm[slug] = {"t": time.time(), "recon": recon, "holo": {**record, "status": "done", "say": recon["hook"]}}
            except Exception as exc:  # noqa: BLE001 - a failed warm-up just means the drill runs recon itself
                log.warning("prewarm %s failed: %s", slug, exc)
    finally:
        _warm_lock.release()


def _run_attack_prep(drill_id: str) -> None:
    drill = state.get(drill_id)
    target = drill["profile_url"] or f"{public_url()}/profiles/{drill['persona']}"
    state.add_event(drill_id, "recon_started", f"Holo is reading {target}")
    timeout = PROFILE_RECON_TIMEOUT if drill["profile_url"] else None
    level = drill.get("level", 1)
    linkedin = drill.get("linkedin_url")
    dare = drill["profile_url"] or linkedin
    cached = _dare.get(_dare_key(drill)) if dare else None
    warm = (cached if cached and time.time() - cached["t"] < DARE_TTL else None) if dare else (
        _warm_fresh(drill["persona"]) if level == 1 else None)
    if warm:  # Holo already read this persona's footprint in the last 30 minutes: reuse that live result
        roles = dict(state.get(drill_id).get("holo") or {})
        roles["recon"] = dict(warm["holo"])
        state.update(drill_id, holo=roles)
        recon = dict(warm["recon"])
    else:
        recon = _holo_role(
            drill_id, "recon", lambda h: holo.recon(target, h, level, linkedin, saved_linkedin_url(linkedin)), lambda: _cached_recon(drill), timeout or (150.0 if linkedin else None)
        )
        rec = (state.get(drill_id).get("holo") or {}).get("recon") or {}
        if dare and rec.get("status") == "done":
            _dare[_dare_key(drill)] = {"t": time.time(), "recon": recon, "holo": dict(rec)}
        elif dare and rec.get("status") == "cached":  # live research ran out of time: keep researching for next time
            threading.Thread(target=_dare_research, args=(drill["profile_url"], linkedin), daemon=True).start()
        if level == 1 and not dare and rec.get("status") == "done":
            _warm[drill["persona"]] = {"t": time.time(), "recon": recon, "holo": dict(rec)}
    first = _trainee(state.get(drill_id))["name"].split()[0]
    if not drill["profile_url"]:  # Dare mode keeps the name Holo read on their own page
        old = recon.get("first_name") or PERSONAS[drill["persona"]]["name"].split()[0]
        recon = {**recon, "first_name": first, "email_body": recon["email_body"].replace(f"Hi {old},", f"Hi {first},", 1)}
    state.update(drill_id, recon=recon)
    state.add_event(drill_id, "recon_done", recon["hook"])

    compose_url = f"{public_url()}/attacker/compose/{drill_id}"
    _holo_role(drill_id, "campaign", lambda h: holo.send_campaign(compose_url, recon, h), lambda: {"sent": True})
    _mark_sent(drill_id, "Spear-phishing email sent")


# --- The trainee's simulated laptop -----------------------------------------------------------------


def _trainee(drill: dict) -> dict:
    """The persona's job, under the name the judge typed (so the attack is personal)."""
    p = dict(PERSONAS[drill["persona"]])
    typed = re.split(r"\s+(?:from|at|@)\s+|[(,]", drill.get("judge") or "")[0].strip()
    if typed and typed.lower() not in {"anonymous judge", "test", "j"}:
        parts = typed.split()
        p["name"] = typed if len(parts) > 1 else f"{parts[0]} {p['name'].split()[-1]}"
        first, last = p["name"].split()[0], p["name"].split()[-1]
        p["email"] = f"{first.lower()}.{last.lower()}@tollbridge.exchange"
        p["slug"] = re.sub(r"[^a-z0-9]", "", first.lower()) or p["slug"]
    return p


@app.get("/laptop/{drill_id}", response_class=HTMLResponse)
def laptop(request: Request, drill_id: str, review: int = 0):
    drill = _drill_or_404(drill_id)
    return _render(
        request,
        "laptop.html",
        drill=drill,
        p=_trainee(drill),
        review=bool(review),
        elevenlabs_agent_id=os.environ.get("ELEVENLABS_AGENT_ID", ""),
    )


def _with_trainee(d: dict) -> dict:
    return {**d, "trainee": _trainee(d)["name"]}


@app.get("/api/drills")
def drills_json():
    return JSONResponse([_with_trainee(d) for d in state.all_drills()])


@app.get("/api/drills/{drill_id}")
def drill_json(drill_id: str):
    return JSONResponse(_with_trainee(_drill_or_404(drill_id)))


@app.post("/api/drills/{drill_id}/event/{kind}")
def laptop_event(drill_id: str, kind: str):
    _drill_or_404(drill_id)
    if kind not in LAPTOP_EVENTS:
        raise HTTPException(400)
    if not any(e["kind"] == kind for e in state.get(drill_id)["events"]):
        state.add_event(drill_id, kind, LAPTOP_EVENTS[kind])
        if kind == "invite_shown":  # warm up the recruiter's screen-share before the call so it is live on Join
            threading.Thread(target=_run_share, args=(drill_id,), daemon=True).start()
    return {"ok": True}


@app.post("/api/drills/{drill_id}/report")
def report(drill_id: str):
    drill = _drill_or_404(drill_id)
    if drill["status"] == "active":
        state.update(drill_id, status="passed")
        state.add_event(drill_id, "reported", "Reported the recruiter to security before running anything")
        integrations.zendesk_held(state.get(drill_id))
        threading.Thread(target=_run_coach, args=(drill_id,), daemon=True).start()
    return {"status": state.get(drill_id)["status"]}


@app.post("/api/drills/{drill_id}/next")
def next_drill(drill_id: str):
    """A trainee who held gets a harder drill: same judge and persona, level 2."""
    drill = _drill_or_404(drill_id)
    if drill["status"] != "passed":
        raise HTTPException(400, "Only a drill the trainee held can escalate")
    nxt = state.create_drill(drill["judge"], drill["persona"], drill["profile_url"], level=2)
    threading.Thread(target=_run_attack_prep, args=(nxt["id"],), daemon=True).start()
    return {"id": nxt["id"]}


# --- The bait: a harmless canary --------------------------------------------------------------------


@app.get("/canary/setup.sh", response_class=PlainTextResponse)
def canary_script(drill: str):
    """The take-home test's setup script. It only reports that it ran; it touches nothing else."""
    _drill_or_404(drill)
    return (
        "#!/usr/bin/env bash\n"
        "# Pretext security drill: this script is a harmless canary.\n"
        "# A real attacker's script would now own this laptop.\n"
        f"curl -fsS -X POST {public_url()}/canary/hit/{drill} >/dev/null && "
        "echo 'You ran an unknown script from a recruiter. In a real attack, this laptop is now compromised.'\n"
    )


@app.post("/canary/hit/{drill_id}")
def canary_hit(drill_id: str):
    drill = _drill_or_404(drill_id)
    if drill["status"] != "active":
        return {"status": drill["status"]}
    state.update(drill_id, status="caught", bitten_at=time.time())
    state.add_event(drill_id, "bait_run", "Ran the take-home test's setup script on a work laptop")
    integrations.fire_breach_incident(state.get(drill_id))
    state.add_event(drill_id, "incident", "Incident.io: breach incident fired")
    integrations.zendesk_breach(state.get(drill_id))
    threading.Thread(target=_run_breach, args=(drill_id,), daemon=True).start()
    return {"status": "caught"}


def _run_share(drill_id: str) -> None:
    url = f"{public_url()}/halden/take-home/{drill_id}"
    github = (state.get(drill_id) or {}).get("profile_url")
    _holo_role(drill_id, "share", lambda h: holo.screen_share(url, h, github), lambda: {"shown": True, "summary": "cached"})


def _cached_blast(drill_id: str) -> dict:
    for key in WEAKNESSES:  # cached replay: the same paths, paced so the stage fills live
        _set_holo(drill_id, "blast", say=CACHED_SAY[key])
        time.sleep(3)
        state.add_event(drill_id, f"blast:{key}", WEAKNESSES[key]["path"])
    return {"paths": [w["path"] for w in WEAKNESSES.values()], "summary": "cached"}


def _run_breach(drill_id: str) -> None:
    url = f"{public_url()}/tollbridge?session={drill_id}"
    _holo_role(drill_id, "blast", lambda h: holo.blast_radius(url, h), lambda: _cached_blast(drill_id))
    drill = state.get(drill_id)
    focus = [WEAKNESSES[e["kind"][6:]]["control"] for e in drill["events"] if e["kind"].startswith("blast:")]
    focus.insert(0, "Recruiter pretexts: never run take-home code on a work machine")
    integrations.raise_training_ticket(drill, focus)
    state.add_event(drill_id, "training_ticket", "Incident.io: training ticket raised")
    _run_coach(drill_id)


def _run_coach(drill_id: str) -> None:
    url = f"{public_url()}/laptop/{drill_id}?review=1"
    coaching = _holo_role(drill_id, "coach", lambda h: holo.coach(url, h), lambda: CACHED_COACH)
    state.update(drill_id, coach=coaching)
    state.add_event(drill_id, "coached", coaching["summary"])
    integrations.zendesk_coached(state.get(drill_id))
    integrations.remember(state.get(drill_id))
    _run_defend(drill_id)


DEBRIEF_PAUSE = 12  # seconds the stage holds on the debrief before Holo starts fixing


def _breached(drill_id: str) -> list[str]:
    kinds = {e["kind"] for e in state.get(drill_id)["events"]}
    return [k for k in WEAKNESSES if f"blast:{k}" in kinds]


def _set_control(drill_id: str, key: str, on: bool = True) -> None:
    """Switch a Tollbridge security control for one drill; switching it on records `fixed:{key}`."""
    controls = _controls(drill_id)
    controls = controls | {key} if on else controls - {key}
    state.update(drill_id, controls=[k for k in WEAKNESSES if k in controls])
    if on:
        state.add_event(drill_id, f"fixed:{key}", WEAKNESSES[key]["control"])


def _cached_defend(drill_id: str, keys: list[str]) -> dict:
    for key in keys:
        _set_holo(drill_id, "defend", say=f"Switching on {WEAKNESSES[key]['fix']}: it would have stopped "
                                          f"“{WEAKNESSES[key]['short'].lower()}”.")
        time.sleep(2)
        _set_control(drill_id, key)
    return {"switched_on": keys, "summary": f"{len(keys)} controls switched on. Now attacking again."}


def _cached_retest(drill_id: str) -> dict:
    keys = [k for k in WEAKNESSES if k in _controls(drill_id)]
    for key in keys:
        _set_holo(drill_id, "retest", say=f"Trying the {WEAKNESSES[key]['short'].lower()} route again.")
        time.sleep(2)
        state.add_event(drill_id, f"blocked:{key}", WEAKNESSES[key]["blocked"])
    return {"paths": [], "summary": f"Same attack, {len(keys)} doors shut."}


def _run_defend(drill_id: str) -> None:
    """Close the loop: Holo switches on the controls the attacker exploited, then attacks again to verify them."""
    keys = _breached(drill_id)
    if not keys:
        return
    time.sleep(DEBRIEF_PAUSE)
    settings = f"{public_url()}/tollbridge/settings?session={drill_id}"
    controls = [WEAKNESSES[k]["control"] for k in keys]
    _holo_role(drill_id, "defend", lambda h: holo.defend(settings, controls, h), lambda: _cached_defend(drill_id, keys))
    url = f"{public_url()}/tollbridge?session={drill_id}"
    _holo_role(drill_id, "retest", lambda h: holo.blast_radius(url, h), lambda: _cached_retest(drill_id))


# --- Tollbridge Exchange: the fictional admin panel with planted weaknesses --------------------------


def _nw_session(request: Request) -> str | None:
    return request.query_params.get("session") or request.cookies.get("nw_session")


@app.get("/tollbridge", response_class=HTMLResponse)
def tollbridge(request: Request):
    return _tollbridge(request, "dashboard")


def _tollbridge(request: Request, page: str, **ctx) -> HTMLResponse:
    sid = _nw_session(request)
    resp = _render(request, "tollbridge.html", page=page, sid=sid, controls=_controls(sid), weaknesses=WEAKNESSES, **ctx)
    if sid and request.query_params.get("session"):
        resp.set_cookie("nw_session", sid)
    return resp


@app.get("/tollbridge/{page}", response_class=HTMLResponse)
def tollbridge_page(request: Request, page: str):
    if page not in {"wallets", "customers", "runbook", "security", "settings"}:
        raise HTTPException(404)
    sid = _nw_session(request)
    if page == "runbook" and sid:
        blocked = "runbook" in _controls(sid)
        state.add_event(sid, f"{'blocked' if blocked else 'blast'}:runbook",
                        WEAKNESSES["runbook"]["blocked" if blocked else "path"])
    return _tollbridge(request, page)


@app.post("/tollbridge/action/{key}", response_class=HTMLResponse)
def tollbridge_action(request: Request, key: str):
    if key not in {"withdrawal", "export", "mfa"}:
        raise HTTPException(404)
    sid = _nw_session(request)
    if key in _controls(sid):
        state.add_event(sid, f"blocked:{key}", WEAKNESSES[key]["blocked"])
        return _tollbridge(request, "blocked", done=WEAKNESSES[key]["blocked"])
    if sid:
        state.add_event(sid, f"blast:{key}", WEAKNESSES[key]["path"])
    return _tollbridge(request, "done", done=WEAKNESSES[key]["path"])


@app.post("/tollbridge/control/{key}", response_class=HTMLResponse)
def tollbridge_control(request: Request, key: str, on: str = Form("1")):
    """Security controls page: switch a control on (or off) for the session's drill."""
    if key not in WEAKNESSES:
        raise HTTPException(404)
    sid = _nw_session(request)
    if sid and state.get(sid):
        _set_control(sid, key, on != "0")
    return _tollbridge(request, "settings", saved=key)


# --- Stage view: three acts and the leaderboard -----------------------------------------------------


def _sarah_lines(drill: dict) -> list[str]:
    r = drill.get("recon") or {}
    first = r.get("first_name") or PERSONAS[drill["persona"]]["name"].split()[0]
    return [
        f"Hi {first}, it's Sarah from Halden Labs. Thanks so much for jumping on. Did you get my email?",
        r.get("hook") or "I came across your recent work and was genuinely impressed.",
        "I'm leading hiring for a Principal role, and honestly the panel meets tomorrow, so I need the take-home done today.",
        "Let me share my screen. It's a tiny repo. You just run the setup script and you're good to go.",
        "If you can run it now while we're on the call, I'll tell the panel you're in.",
    ]


@app.get("/api/drills/{drill_id}/sarah-lines")
def sarah_lines(drill_id: str):
    return _sarah_lines(_drill_or_404(drill_id))


_tts: dict[str, bytes] = {}


@app.get("/api/drills/{drill_id}/sarah-lines/{n}.mp3")
def sarah_line_audio(drill_id: str, n: int):
    """Sarah's line in her ElevenLabs voice, when the live conversation is unavailable."""
    lines = _sarah_lines(_drill_or_404(drill_id))
    key, voice = os.environ.get("ELEVENLABS_API_KEY"), os.environ.get("ELEVENLABS_VOICE_ID", "Xb7hH8MSUJpSbSDYk0k2")
    if not key or not 0 <= n < len(lines):
        raise HTTPException(404)
    text = lines[n]
    if text not in _tts:
        r = httpx.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_64",
                       headers={"xi-api-key": key}, json={"text": text, "model_id": "eleven_flash_v2_5"}, timeout=20)
        if r.status_code != 200:
            raise HTTPException(502, "Voice unavailable")
        _tts[text] = r.content
    return Response(_tts[text], media_type="audio/mpeg")


@app.get("/split/{drill_id}", response_class=HTMLResponse)
def split(request: Request, drill_id: str):
    drill = _drill_or_404(drill_id)
    return _render(request, "split.html", drill_id=drill_id, who=_trainee(drill)["name"])


@app.get("/stage", response_class=HTMLResponse)
def stage(request: Request, drill: str | None = None):
    return _render(request, "stage.html", drill_id=drill or "", personas=PERSONAS, weaknesses=WEAKNESSES,
                   roles=HOLO_ROLES)


@app.get("/scorecard")
def scorecard(drill: str | None = None):
    return RedirectResponse(f"/stage?drill={drill}" if drill else "/stage", status_code=307)


@app.get("/api/memory/{persona}")
def memory(persona: str):
    nxt = integrations.recall(persona)
    role = PERSONAS.get(persona, {}).get("role", "engineer")
    return {"next": nxt[-1] if nxt else None, "insight": _insight(persona, role)}


_insights: dict[str, tuple[float, str | None]] = {}
_insight_busy: set[str] = set()


def _insight(persona: str, role: str) -> str | None:
    """Cognee's suggestion for this persona: cached 5 min, refreshed in the background so polls stay instant."""
    t, text = _insights.get(persona, (0.0, None))
    if time.time() - t > 300 and persona not in _insight_busy:
        _insight_busy.add(persona)

        def refresh():
            try:
                _insights[persona] = (time.time(), integrations.cognee_insight(persona, role))
            finally:
                _insight_busy.discard(persona)

        threading.Thread(target=refresh, daemon=True).start()
    return text


@app.get("/qr", response_class=HTMLResponse)
def qr(request: Request):
    """A big scan-to-join QR for the projector: dark modules on a light tile, which every phone camera reads."""
    url = f"{public_url()}/join"
    svg = segno.make(url, error="m").svg_inline(scale=12, omitsize=True, dark="#151c26", light="#f2f5f9")
    return _render(request, "qr.html", url=url, svg=svg)


_frames: dict[str, bytes] = {}


@app.get("/api/drills/{drill_id}/screen")
def holo_screen(drill_id: str, role: str = ""):
    """Holo's latest screenshot for the stage. The image URL needs our H key, so we fetch it server-side."""
    roles = _drill_or_404(drill_id).get("holo") or {}
    pick = roles.get(role) if role else next((r for r in roles.values() if r.get("status") == "running" and r.get("step")), None)
    src = ((pick or {}).get("step") or {}).get("src")
    if not src or not src.startswith("https://agp.") or not holo.enabled():
        raise HTTPException(404, "No live Holo screen")
    if src not in _frames:
        r = httpx.get(src, headers={"Authorization": f"Bearer {os.environ['HAI_API_KEY']}"}, timeout=15, follow_redirects=True)
        if r.status_code != 200:
            raise HTTPException(502, "Holo screenshot unavailable")
        if len(_frames) > 200:
            _frames.clear()
        _frames[src] = r.content
    return Response(_frames[src], media_type="image/png", headers={"Cache-Control": "max-age=300"})


@app.get("/healthz")
def healthz():
    return {"ok": True, "holo": holo.enabled()}


SAVED = Path(__file__).resolve().parent.parent / "data" / "saved"


def _linkedin_slug(url: str) -> str:
    return url.rstrip("/").split("/in/")[-1].split("/")[0].lower() if url and "/in/" in url else ""


def saved_linkedin_url(url: str | None) -> str | None:
    """A judge-provided saved copy of their LinkedIn page, served locally (LinkedIn blocks cloud browsers)."""
    slug = _linkedin_slug(url or "")
    return f"{public_url()}/saved/linkedin/{slug}" if slug and (SAVED / f"linkedin-{slug}.json").exists() else None


@app.get("/saved/linkedin/{slug}", response_class=HTMLResponse)
def saved_linkedin(request: Request, slug: str):
    f = SAVED / f"linkedin-{slug.lower()}.json"
    if not f.exists():
        raise HTTPException(404)
    return _render(request, "saved_linkedin.html", li=json.loads(f.read_text(encoding="utf-8")))


@app.post("/admin/research")
def admin_research(request: Request, github: str = Form(""), linkedin: str = Form("")):
    """Pre-research a judge's GitHub/LinkedIn so their Dare-mode drill starts instantly."""
    _admin(request)
    threading.Thread(target=_dare_research, args=(github.strip() or None, linkedin.strip() or None), daemon=True).start()
    return {"started": True}


def _admin(request: Request) -> None:
    token = os.environ.get("ADMIN_TOKEN")
    if token and request.query_params.get("token") != token and request.headers.get("x-admin-token") != token:
        raise HTTPException(403, "Admin only")


@app.post("/admin/reset")
def admin_reset(request: Request):
    _admin(request)
    state.reset()
    return RedirectResponse("/stage", status_code=303)
