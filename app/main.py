"""Pretext: one app serving the whole simulated world, the trainee's laptop, and the scorecard."""

import logging
import os
import threading
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from agents import holo
from app import integrations, state
from app.personas import CACHED_RECON, PERSONAS, WEAKNESSES

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("pretext")

app = FastAPI(title="Pretext")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def public_url() -> str:
    return os.environ.get("PUBLIC_URL", "http://localhost:8000").rstrip("/")


def _drill_or_404(drill_id: str) -> dict:
    drill = state.get(drill_id)
    if drill is None:
        raise HTTPException(404, "No such drill")
    return drill


def _render(request: Request, name: str, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(request, name, ctx)


# --- The simulated public world (what Holo's recon reads) -------------------------------------------


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return _render(request, "index.html", personas=PERSONAS)


@app.get("/profiles/{slug}", response_class=HTMLResponse)
def profile(request: Request, slug: str):
    if slug not in PERSONAS:
        raise HTTPException(404)
    return _render(request, "profile.html", p=PERSONAS[slug])


@app.get("/apex", response_class=HTMLResponse)
def apex(request: Request):
    return _render(request, "apex.html")


# --- Judges opt in ----------------------------------------------------------------------------------


@app.get("/join", response_class=HTMLResponse)
def join_form(request: Request):
    return _render(request, "join.html", personas=PERSONAS)


@app.post("/join")
def join(judge: str = Form(""), persona: str = Form(...), profile_url: str = Form("")):
    if persona not in PERSONAS:
        raise HTTPException(400, "Unknown persona")
    drill = state.create_drill(judge.strip(), persona, profile_url.strip() or None)
    threading.Thread(target=_run_recon, args=(drill["id"],), daemon=True).start()
    return RedirectResponse(f"/laptop/{drill['id']}", status_code=303)


def _run_recon(drill_id: str) -> None:
    drill = state.get(drill_id)
    target = drill["profile_url"] or f"{public_url()}/profiles/{drill['persona']}"
    state.add_event(drill_id, "recon_started", f"Holo is reading {target}")
    recon = None
    if holo.enabled():
        try:
            recon = holo.recon(target, lambda url: _set_live(drill_id, "recon", url))
        except Exception as exc:  # noqa: BLE001 - any failure falls back to the cached run
            log.warning("recon failed, using cached run: %s", exc)
    if recon is None:
        time.sleep(3)  # let the "Holo is reading" state show on screen
        recon = CACHED_RECON[drill["persona"]]
    state.update(drill_id, recon=recon)
    state.add_event(drill_id, "recon_done", recon["hook"])


def _set_live(drill_id: str, key: str, url: str) -> None:
    drill = state.get(drill_id)
    state.update(drill_id, live_urls={**drill["live_urls"], key: url})


# --- The trainee's simulated laptop -----------------------------------------------------------------


@app.get("/laptop/{drill_id}", response_class=HTMLResponse)
def laptop(request: Request, drill_id: str):
    drill = _drill_or_404(drill_id)
    return _render(
        request,
        "laptop.html",
        drill=drill,
        p=PERSONAS[drill["persona"]],
        elevenlabs_agent_id=os.environ.get("ELEVENLABS_AGENT_ID", ""),
        public_url=public_url(),
    )


@app.get("/api/drills/{drill_id}")
def drill_json(drill_id: str):
    return JSONResponse(_drill_or_404(drill_id))


@app.post("/api/drills/{drill_id}/report")
def report(drill_id: str):
    drill = _drill_or_404(drill_id)
    if drill["status"] == "active":
        state.update(drill_id, status="passed")
        state.add_event(drill_id, "reported", "Reported the recruiter to security before running anything")
        integrations.remember(state.get(drill_id))
    return {"status": state.get(drill_id)["status"]}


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
    state.add_event(drill_id, "incident", "Incident.io: simulated breach incident fired")
    threading.Thread(target=_run_blast_radius, args=(drill_id,), daemon=True).start()
    return {"status": "caught"}


def _run_blast_radius(drill_id: str) -> None:
    url = f"{public_url()}/northwind?session={drill_id}"
    ran_live = False
    if holo.enabled():
        try:
            holo.blast_radius(url, lambda live: _set_live(drill_id, "blast", live))
            ran_live = True
        except Exception as exc:  # noqa: BLE001
            log.warning("blast radius failed, replaying cached run: %s", exc)
    if not ran_live:
        for key in WEAKNESSES:  # cached replay: the same paths, paced so the scorecard fills live
            time.sleep(4)
            state.add_event(drill_id, f"blast:{key}", WEAKNESSES[key]["path"])
    drill = state.get(drill_id)
    focus = [WEAKNESSES[e["kind"][6:]]["control"] for e in drill["events"] if e["kind"].startswith("blast:")]
    focus.insert(0, "Recruiter pretexts: never run take-home code on a work machine")
    integrations.raise_training_ticket(drill, focus)
    state.add_event(drill_id, "training_ticket", "Incident.io: training ticket raised for the training team")
    integrations.remember(drill)


# --- Northwind Exchange: the fictional admin panel with planted weaknesses --------------------------


def _nw_session(request: Request) -> str | None:
    return request.query_params.get("session") or request.cookies.get("nw_session")


@app.get("/northwind", response_class=HTMLResponse)
def northwind(request: Request):
    sid = _nw_session(request)
    resp = _render(request, "northwind.html", page="dashboard", sid=sid)
    if sid:
        resp.set_cookie("nw_session", sid)
    return resp


@app.get("/northwind/{page}", response_class=HTMLResponse)
def northwind_page(request: Request, page: str):
    if page not in {"wallets", "customers", "runbook", "security"}:
        raise HTTPException(404)
    sid = _nw_session(request)
    if page == "runbook" and sid:
        state.add_event(sid, "blast:runbook", WEAKNESSES["runbook"]["path"])
    return _render(request, "northwind.html", page=page, sid=sid)


@app.post("/northwind/action/{key}", response_class=HTMLResponse)
def northwind_action(request: Request, key: str):
    if key not in {"withdrawal", "export", "mfa"}:
        raise HTTPException(404)
    sid = _nw_session(request)
    if sid:
        state.add_event(sid, f"blast:{key}", WEAKNESSES[key]["path"])
    return _render(request, "northwind.html", page="done", sid=sid, done=WEAKNESSES[key]["path"])


# --- Scorecard and leaderboard ----------------------------------------------------------------------


@app.get("/scorecard", response_class=HTMLResponse)
def scorecard(request: Request, drill: str | None = None):
    drills = state.all_drills()
    selected = state.get(drill) if drill else (drills[-1] if drills else None)
    nxt = integrations.recall(selected["persona"]) if selected else []
    return _render(
        request,
        "scorecard.html",
        drills=drills,
        selected=selected,
        weaknesses=WEAKNESSES,
        personas=PERSONAS,
        next_attack=nxt[-1] if nxt else None,
        blast_kinds=[f"blast:{k}" for k in WEAKNESSES],
    )


@app.get("/healthz")
def healthz():
    return {"ok": True, "holo": holo.enabled()}


@app.post("/admin/reset")
def admin_reset():
    state.reset()
    return RedirectResponse("/scorecard", status_code=303)
