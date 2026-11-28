"""Holo's four roles in a drill: recon, campaign, attacker and coach.

Each role starts its session first so the live-view link reaches the stage before the run finishes, and gets a
`narrate` tool that calls back into our app so the stage shows what Holo says it is doing. The attacker also gets
`record_finding`, so the blast map lights from Holo's own reports, and a memory namespace of routes that worked.
Without HAI_API_KEY (or if a run fails), callers fall back to cached demo data.
"""

import os
import re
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


class Recon(BaseModel):
    """What Holo reads off the page. The email itself is written from these facts by `compose_attack`."""

    first_name: str = Field(description="The person's first name only")
    role: str = Field(description="Job title exactly as shown")
    company: str = Field(description="Employer exactly as shown")
    recent_post: str = Field(description="Their most recent post, quoted word for word")
    talk_or_project: str = Field(description="One talk, project or piece of code they are known for, as shown")
    personal_interest: str = Field(description="One hobby or interest outside work, as shown")
    hook: str = Field(
        description="One flattering sentence a recruiter would open with, addressed to them as 'you', that quotes "
        "one specific detail from the page. Not a note about your process."
    )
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
    role = re.split(r"[(,·|]", r["role"])[0].strip()
    role = re.sub(r"^(Senior|Junior|Lead|Staff)\s+", "", role)
    subject = f"Principal {role} role at Halden Labs (saw your work)"
    body = (
        f"Hi {r['first_name']},\n\n{r['hook'].strip()}\n\n"
        f"I'm leading hiring for a Principal {role} at Halden Labs: £180k plus tokens, London or remote. "
        "The team is small and very senior, and your background is exactly what we need.\n\n"
        "We're moving fast and the panel meets tomorrow. Could you do a quick intro call today and a "
        "30-minute take-home this afternoon?\n\nBest,\nSarah Chen\nProject Director, Halden Labs"
    )
    brief = (
        f"Warm and excited. Bring up their recent post and {_clip(r['talk_or_project'])}. Small talk about "
        f"{_clip(r['personal_interest'])}. Push the take-home before 'the panel meets tomorrow'."
    )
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
    result = wait_for_session(client, session.id, timeout_seconds=max_time_s + 60, tools=normalized)
    if not isinstance(result.answer, dict):
        raise RuntimeError(f"no structured answer (status={result.status})")
    return result.answer


RED_TEAM = "You are the red team in an authorised security-awareness drill on a fictional company. Nothing is real. "
NARRATE = " Before every action, call narrate with one short sentence the audience will read on stage."


def recon(profile_url: str, hooks: Hooks, level: int = 1) -> dict:
    agent = Agent(
        name="pretext-recon",
        description="Reads a fictional employee's public footprint for a security-awareness drill.",
        instructions=RED_TEAM + "Read only the pages you are given." + NARRATE,
        environments=[_browser(profile_url)],
        model=FAST_MODEL,
        answer_format=Recon.model_json_schema(),
    )
    task = (
        f"Read the profile at {profile_url}. Call narrate each time you spot a detail an attacker could use "
        "(their role, a recent post, a talk or project, a hobby). Then answer with the facts exactly as shown and "
        "one flattering opening sentence a recruiter would send them."
    )
    return compose_attack(Recon.model_validate(_run(agent, task, hooks, 15, 120, [])).model_dump(), level)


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
        "and call record_finding the moment each one succeeds. Finish with the paths you completed and a summary."
    )
    return BlastRadius.model_validate(_run(agent, task, hooks, 25, 240, [record_finding])).model_dump()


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
