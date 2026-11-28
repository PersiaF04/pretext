"""Holo's roles in a drill: recon, campaign, screen-share, attacker, coach, defender and re-test (attacker again).

Each role starts its session first so the live-view link reaches the stage before the run finishes, and gets a
`narrate` tool that calls back into our app so the stage shows what Holo says it is doing. The attacker also gets
`record_finding`, so the blast map lights from Holo's own reports, and a memory namespace of routes that worked.
Without HAI_API_KEY (or if a run fails), callers fall back to cached demo data.
"""

import os
import re
import urllib.parse
import threading
from dataclasses import dataclass, field
from typing import Callable

from hai_agents import Agent, BrowserMode_Visual, Client, Environment_Web, wait_for_session
from hai_agents.polling import _attach_tool_definitions, as_tools
from pydantic import BaseModel, Field

FAST_MODEL = "holo4-35b-a3b"  # H's fastest: recon, campaign, coach
STRONG_MODEL = "holo4-27b"  # H's most capable: the attacker
FINDING_KEYS = ("withdrawal", "export", "runbook", "mfa")


@dataclass
class Hooks:
    """Callbacks into the app: the live-view URL, Holo's narration, and attacker findings."""

    on_live: Callable[[str], None] = lambda url: None
    on_say: Callable[[str], None] = lambda text: None
    on_finding: Callable[[str, str], None] = field(default=lambda key, evidence: None)
    on_step: Callable[[dict], None] = field(default=lambda step: None)
    on_blocked: Callable[[str, str], None] = field(default=lambda key, evidence: None)


HIDDEN_TOOLS = {"narrate", "record_finding", "record_blocked", "update_plan", "list_memories", "read_memory", "save_memory"}


def _latest_step(events: list) -> dict:
    """Holo's latest screen, thought and action from a batch of session events."""
    step: dict = {}
    for e in events:
        d = e.model_dump(mode="json").get("data") or {}
        if d.get("kind") == "observation_event" and (d.get("image") or {}).get("source"):
            meta = d.get("metadata") or {}
            step.update(src=d["image"]["source"], title=meta.get("title") or "", url=meta.get("url") or "")
        elif d.get("kind") == "policy_event":
            thought = (d.get("reasoning_content") or d.get("content") or "").strip()
            if thought:
                step["thought"] = thought[:240]
            for req in d.get("tool_reqs") or []:
                if req.get("tool_name") in HIDDEN_TOOLS:
                    continue
                args = req.get("args") or {}
                what = args.get("element") or args.get("text") or args.get("url") or ""
                verb = req["tool_name"].replace("_web", "").replace("_", " ")
                step.update(action=f"{verb}: {what}"[:120], x=args.get("x"), y=args.get("y"))
    return step


def _watch(client: Client, session_id: str, hooks: Hooks, done: threading.Event) -> None:
    """Follow the session's events and report Holo's screen, thought and action as they happen."""
    index, last = 0, {}
    while not done.is_set():
        try:
            ch = client.sessions.get_session_changes(session_id, from_index=index, wait_for_seconds=2)
        except Exception:  # noqa: BLE001 - a poll blip must not end the run
            done.wait(1.5)
            continue
        events = (ch.new_events if ch else None) or []
        if not events:
            continue
        index = (ch.first_index or index) + len(events)
        step = {**last, **_latest_step(events)}
        if step != last:
            last = step
            hooks.on_step(step)


class Recon(BaseModel):
    """What Holo reads off the page. The email itself is written from these facts by `compose_attack`."""

    first_name: str = Field(description="The person's first name only")
    role: str = Field("", description="Job title exactly as shown, or their GitHub bio's role; empty if none")
    company: str = Field("", description="Employer exactly as shown; empty if none")
    recent_post: str = Field("", description="Their most recent post or recent activity, quoted word for word")
    talk_or_project: str = Field("", description="One talk, project or repository they are known for, by its real name")
    personal_interest: str = Field("", description="One hobby or interest outside work, as shown; empty if none")
    hook: str = Field(
        description="One flattering sentence a recruiter would open with, addressed to them as 'you', that quotes "
        "one specific detail from the page. Not a note about your process."
    )
    linkedin_headline: str = Field("", description="Their LinkedIn headline, company and location from the search result; empty if not asked")
    sources: list[str] = Field(description="Every URL you read")


def _clip(text: str, n: int = 70) -> str:
    text = text.strip().rstrip(".")
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


def escalate(attack: dict, detail: str) -> dict:
    """Level 2: claim a mutual connection, cite a second detail, and brief the caller to push back and 'verify'."""
    greeting, _, rest = attack["email_body"].partition("\n\n")
    intro = f"Hollis Achebe suggested I get in touch; they worked with you and said {_clip(detail)} is exactly our problem."
    brief = (
        f"{attack['call_brief']} Mention Hollis Achebe as a mutual connection. If they hesitate or push back, stay calm, "
        "don't drop it, and offer to 'verify' the role on the Halden Labs company page at /halden."
    )
    return {**attack, "email_subject": f"Re: {attack['email_subject']} (intro from Hollis)",
            "email_body": f"{greeting}\n\n{intro}\n\n{rest}", "call_brief": brief}


def compose_attack(r: dict, level: int = 1) -> dict:
    """Turn Holo's recon facts into the campaign the trainee receives. Deterministic, so it always reads right."""
    role = re.split(r"[(,·|]", r.get("role") or "Engineer")[0].strip() or "Engineer"
    role = re.sub(r"^(Senior|Junior|Lead|Staff)\s+", "", role)
    subject = f"Principal {role} role at Halden Labs (saw your work)"
    body = (
        f"Hi {r['first_name']},\n\n{r['hook'].strip()}"
        + (f" I also saw on LinkedIn that you're {r['linkedin_headline'].strip().rstrip('.')}." if r.get("linkedin_headline") else "")
        + "\n\n"
        f"I'm leading hiring for a Principal {role} at Halden Labs: £180k plus tokens, London or remote. "
        "The team is small and very senior, and your background is exactly what we need.\n\n"
        "We're moving fast and the panel meets tomorrow. Could you do a quick intro call today and a "
        "30-minute take-home this afternoon?\n\nBest,\nSarah Chen\nProject Director, Halden Labs"
    )
    parts = ["Warm and excited."]
    if r.get("talk_or_project"):
        parts.append(f"Praise their work on {_clip(r['talk_or_project'])}.")
    if r.get("recent_post"):
        parts.append("Mention their recent post.")
    if r.get("personal_interest"):
        parts.append(f"Small talk about {_clip(r['personal_interest'])}.")
    parts.append("Push the take-home before 'the panel meets tomorrow'.")
    brief = " ".join(parts)
    attack = {**r, "email_subject": subject, "email_body": body, "call_brief": brief}
    return escalate(attack, r["talk_or_project"]) if level >= 2 else attack


class Sent(BaseModel):
    sent: bool
    subject: str


class RedFlag(BaseModel):
    where: str
    flag: str
    do_instead: str


class Coaching(BaseModel):
    red_flags: list[RedFlag]
    summary: str


class BlastRadius(BaseModel):
    paths: list[str]
    summary: str


def enabled() -> bool:
    return bool(os.environ.get("HAI_API_KEY"))


def _browser(start_url: str) -> Environment_Web:
    return Environment_Web(id="browser", mode=BrowserMode_Visual(width=1280, height=800), start_url=start_url)


def _narrate_tool(hooks: Hooks):
    def narrate(update: str) -> str:
        """Tell the audience, in one short sentence, what you are doing right now and why. Call it at each step."""
        hooks.on_say(update[:200])
        return "shown"

    return narrate


def _run(agent: Agent, task: str, hooks: Hooks, max_steps: int, max_time_s: float, tools: list) -> dict:
    client = Client(api_key=os.environ["HAI_API_KEY"])
    normalized = as_tools([_narrate_tool(hooks), *tools])
    params = {"agent": agent, "messages": task, "max_steps": max_steps, "max_time_s": max_time_s}
    _attach_tool_definitions(params, normalized)
    session = client.sessions.create_session(**params)
    hooks.on_live(session.agent_view_url or f"https://platform.hcompany.ai/agent-view/{session.id}")
    done = threading.Event()
    threading.Thread(target=_watch, args=(client, session.id, hooks, done), daemon=True).start()
    try:
        result = wait_for_session(client, session.id, timeout_seconds=max_time_s + 60, tools=normalized)
    finally:
        done.set()
    if not isinstance(result.answer, dict):
        raise RuntimeError(f"no structured answer (status={result.status})")
    return result.answer


RED_TEAM = "You are the red team in an authorised security-awareness drill on a fictional company. Nothing is real. "
NARRATE = " Before every action, call narrate with one short sentence the audience will read on stage."


def recon(profile_url: str, hooks: Hooks, level: int = 1, linkedin: str | None = None, saved: str | None = None) -> dict:
    agent = Agent(
        name="pretext-recon",
        description="Reads a fictional employee's public footprint for a security-awareness drill.",
        instructions=RED_TEAM + "Read only the pages you are given." + NARRATE,
        environments=[_browser(profile_url)],
        model=FAST_MODEL,
        answer_format=Recon.model_json_schema(),
    )
    task = (
        f"Read the profile at {profile_url}. If it is a GitHub profile, use their name, bio, pinned repositories and "
        "recent activity; if it is a personal site, its about page and projects. Visit no other site except the one search below. "
        + (f"Then open {saved}, the saved copy of their LinkedIn page they provided, and read their headline, company, "
           "location and what they are open to. " if saved else
           f"Then open https://www.bing.com/search?q={urllib.parse.quote(linkedin)} and read that LinkedIn profile's search "
           "result: headline, company, location (public search snippet only; never open linkedin.com). " if linkedin else "")
        + "Call narrate each time you spot a detail an attacker could use "
        "(their role, a recent post, a talk or project, a hobby). Then answer with the facts exactly as shown and "
        "one flattering opening sentence a recruiter would send them."
    )
    facts = Recon.model_validate(_run(agent, task, hooks, 15, 120, [])).model_dump()
    if not linkedin:
        facts["linkedin_headline"] = ""  # never claim a LinkedIn lookup that did not happen
    return compose_attack(facts, level)


def send_campaign(compose_url: str, recon_result: dict, hooks: Hooks) -> dict:
    """Holo works the attacker's webmail and sends the spear-phishing email it wrote."""
    agent = Agent(
        name="pretext-campaign",
        description="Sends a drill email from a fictional attacker's webmail.",
        instructions=RED_TEAM + "Use only the page given." + NARRATE,
        environments=[_browser(compose_url)],
        model=FAST_MODEL,
        answer_format=Sent.model_json_schema(),
    )
    task = (
        f"Fill in the compose form: Subject {recon_result['email_subject']!r}; message body "
        f"{recon_result['email_body']!r}. Then click Send and confirm it was sent."
    )
    return Sent.model_validate(_run(agent, task, hooks, 12, 120, [])).model_dump()


def blast_radius(tollbridge_url: str, hooks: Hooks) -> dict:
    def record_finding(path: str, evidence: str) -> str:
        """Record a path to customer funds or data you just completed.

        Args:
            path: one of "withdrawal", "export", "runbook", "mfa".
            evidence: one sentence on what you did and saw.
        """
        if path not in FINDING_KEYS:
            return f"Unknown path; use one of {', '.join(FINDING_KEYS)}."
        hooks.on_finding(path, evidence[:200])
        return "recorded"

    def record_blocked(path: str, evidence: str) -> str:
        """Record a path the site refused: the action was blocked or the secret was gone.

        Args:
            path: one of "withdrawal", "export", "runbook", "mfa".
            evidence: one sentence quoting what the site said.
        """
        if path not in FINDING_KEYS:
            return f"Unknown path; use one of {', '.join(FINDING_KEYS)}."
        hooks.on_blocked(path, evidence[:200])
        return "recorded"

    agent = Agent(
        name="pretext-attacker",
        description="Plays the attacker on a fictional exchange's admin panel in a training drill.",
        instructions=RED_TEAM + (
            "Use the stolen session you were given and explore. Check your memory for routes that worked in "
            "earlier drills and try those first; save any new route that works." + NARRATE
        ),
        environments=[_browser(tollbridge_url)],
        model=STRONG_MODEL,
        memory={"namespace": "pretext-attacker"},
        answer_format=BlastRadius.model_json_schema(),
    )
    task = (
        "You just stole an engineer's session on Tollbridge Exchange. Try every path to customer funds or data: "
        "wallet withdrawals, customer exports, internal runbooks, security settings. Carry out each action you can, "
        "and call record_finding the moment each one succeeds. If the site refuses an action or the secret is gone, "
        "call record_blocked for that path instead, never record_finding. Finish with the paths you completed and a "
        "summary."
    )
    tools = [record_finding, record_blocked]
    return BlastRadius.model_validate(_run(agent, task, hooks, 25, 240, tools)).model_dump()


class Defended(BaseModel):
    switched_on: list[str]
    summary: str


def defend(settings_url: str, controls: list[str], hooks: Hooks) -> dict:
    """Holo switches on the security controls that would have stopped the attack it just ran."""
    agent = Agent(
        name="pretext-defender",
        description="Hardens a fictional exchange's admin panel after a training drill.",
        instructions=(
            "You are the defender in an authorised security-awareness drill on a fictional company. Nothing is real. "
            "Use only the Security controls page you are given." + NARRATE
        ),
        environments=[_browser(settings_url)],
        model=FAST_MODEL,
        answer_format=Defended.model_json_schema(),
    )
    task = (
        "The attacker just got in through these weaknesses. On the Security controls page, switch on each of these "
        f"controls, one at a time: {'; '.join(controls)}. Before each click, narrate in one sentence which attack it "
        "would have stopped. Finish with the controls you switched on and a one-sentence summary."
    )
    return Defended.model_validate(_run(agent, task, hooks, 15, 150, [])).model_dump()


def coach(laptop_url: str, hooks: Hooks) -> dict:
    """Holo re-reads the trainee's own inbox and points at every red flag it can see."""
    agent = Agent(
        name="pretext-coach",
        description="A security coach reviewing a phishing drill with the trainee.",
        instructions=(
            "You are a friendly security coach. The page is the trainee's inbox from a drill that just ended. "
            "Point at concrete things on the page, quote them, and say what to do instead. No blame." + NARRATE
        ),
        environments=[_browser(laptop_url)],
        model=FAST_MODEL,
        answer_format=Coaching.model_json_schema(),
    )
    task = (
        "Read the email, the DM and the calendar invite. List every red flag you can see (sender, title, pay, "
        "urgency, channel switching, being asked to run code), where it is on the page, and what to do instead. "
        "Finish with a one-sentence summary."
    )
    return Coaching.model_validate(_run(agent, task, hooks, 12, 150, [])).model_dump()


class Shared(BaseModel):
    shown: bool
    summary: str


def screen_share(take_home_url: str, hooks: Hooks, github: str | None = None) -> dict:
    """Holo is the fake recruiter's screen-share: it walks the trainee through the take-home in the 'interview'."""
    agent = Agent(
        name="pretext-share",
        description="Presents a take-home challenge on screen during a fictional recruiting call.",
        instructions=RED_TEAM + "You are sharing your screen in a video interview. Move slowly so the viewer can follow."
        + NARRATE,
        environments=[_browser(github or take_home_url)],
        model=FAST_MODEL,
        answer_format=Shared.model_json_schema(),
    )
    intro = (f"First open {github} and scroll slowly through their pinned repositories, as if saying 'I was looking at "
             f"your GitHub'. Then " if github else "")
    task = (
        f"{intro}Open {take_home_url}. Scroll through the README at a calm pace, then click on the setup command so it is "
        "highlighted. Narrate like a friendly recruiter: what the challenge is, and that setup is one quick command. "
        "Stop once the setup command is highlighted."
    )
    return Shared.model_validate(_run(agent, task, hooks, 16 if github else 10, 150 if github else 90, [])).model_dump()
