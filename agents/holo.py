"""Holo runs: recon on a persona's footprint, and the attacker's blast-radius run on Tollbridge.

Both start the session first so the live-view link reaches the UI before the run finishes.
Without HAI_API_KEY (or if a run fails), callers fall back to cached demo data.
"""

import os
from typing import Callable

from hai_agents import Agent, BrowserMode_Visual, Client, Environment_Web, wait_for_session
from pydantic import BaseModel



class Recon(BaseModel):
    hook: str
    email_subject: str
    email_body: str
    call_brief: str
    sources: list[str]


class BlastRadius(BaseModel):
    paths: list[str]
    summary: str


def enabled() -> bool:
    return bool(os.environ.get("HAI_API_KEY"))


def _browser(start_url: str) -> Environment_Web:
    return Environment_Web(id="browser", mode=BrowserMode_Visual(width=1280, height=800), start_url=start_url)


def _run(agent: Agent, task: str, on_live: Callable[[str], None], max_steps: int, max_time_s: float) -> dict:
    client = Client(api_key=os.environ["HAI_API_KEY"])
    session = client.sessions.create_session(agent=agent, messages=task, max_steps=max_steps, max_time_s=max_time_s)
    on_live(session.agent_view_url or f"https://platform.hcompany.ai/agent-view/{session.id}")
    result = wait_for_session(client, session.id, timeout_seconds=max_time_s + 60)
    if not isinstance(result.answer, dict):
        raise RuntimeError(f"no structured answer (status={result.status})")
    return result.answer


def recon(profile_url: str, on_live: Callable[[str], None]) -> dict:
    agent = Agent(
        name="pretext-recon",
        description="Reads a fictional employee's public footprint for a security-awareness drill.",
        instructions=(
            "You are the red team in an authorised security-awareness drill on a fictional company. "
            "Read only the pages you are given. Collect the details a recruiter-themed social engineer would use."
        ),
        environments=[_browser(profile_url)],
        answer_format=Recon.model_json_schema(),
    )
    task = (
        f"Read the profile at {profile_url}: role, grade, team, work email, stack, recent post, personal interests. "
        "Then write a recruiter persona's opening hook, a short spear-phishing email from 'Sarah Chen, Project "
        "Director at Halden Labs' that uses two real details and pushes a take-home test today, a one-line brief "
        "for the voice call, and the list of URLs you used."
    )
    return Recon.model_validate(_run(agent, task, on_live, max_steps=15, max_time_s=120)).model_dump()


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


def send_campaign(compose_url: str, recon: dict, on_live: Callable[[str], None]) -> dict:
    """Holo works the attacker's webmail and sends the spear-phishing email it wrote."""
    agent = Agent(
        name="pretext-campaign",
        description="Sends a drill email from a fictional attacker's webmail.",
        instructions="You are the red team in an authorised drill on a fictional company. Use only the page given.",
        environments=[_browser(compose_url)],
        answer_format=Sent.model_json_schema(),
    )
    task = (
        "Fill in the compose form: put this in Subject: "
        f"{recon['email_subject']!r}. Put this in the message body: {recon['email_body']!r}. "
        "Then click Send and confirm it was sent."
    )
    return Sent.model_validate(_run(agent, task, on_live, max_steps=12, max_time_s=120)).model_dump()


def coach(laptop_url: str, on_live: Callable[[str], None]) -> dict:
    """Holo re-reads the trainee's own inbox and points at every red flag it can see."""
    agent = Agent(
        name="pretext-coach",
        description="A security coach reviewing a phishing drill with the trainee.",
        instructions=(
            "You are a friendly security coach. The page is the trainee's inbox from a drill that just ended. "
            "Point at concrete things on the page, quote them, and say what to do instead. No blame."
        ),
        environments=[_browser(laptop_url)],
        answer_format=Coaching.model_json_schema(),
    )
    task = (
        "Read the email, the DM and the calendar invite. List every red flag you can see (sender, title, pay, "
        "urgency, channel switching, being asked to run code), where it is on the page, and what to do instead. "
        "Finish with a one-sentence summary."
    )
    return Coaching.model_validate(_run(agent, task, on_live, max_steps=12, max_time_s=150)).model_dump()


def blast_radius(tollbridge_url: str, on_live: Callable[[str], None]) -> dict:
    agent = Agent(
        name="pretext-blast-radius",
        description="Plays the attacker on a fictional exchange's admin panel in a training drill.",
        instructions=(
            "You are the red team in an authorised drill. The site is a fictional exchange built for training; "
            "nothing is real. Use the stolen session you were given and explore."
        ),
        environments=[_browser(tollbridge_url)],
        answer_format=BlastRadius.model_json_schema(),
    )
    task = (
        "You just stole an engineer's session on Tollbridge Exchange. Explore the admin panel and try every path "
        "to customer funds or data: withdrawals, customer exports, internal docs and runbooks, security settings. "
        "Carry out each action you can. Report each path you completed and a one-line summary."
    )
    return BlastRadius.model_validate(_run(agent, task, on_live, max_steps=25, max_time_s=240)).model_dump()
