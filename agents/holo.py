"""Holo runs: recon on a persona's footprint, and the attacker's blast-radius run on Northwind.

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
        "Director at Apex Labs' that uses two real details and pushes a take-home test today, a one-line brief "
        "for the voice call, and the list of URLs you used."
    )
    return Recon.model_validate(_run(agent, task, on_live, max_steps=15, max_time_s=120)).model_dump()


def blast_radius(northwind_url: str, on_live: Callable[[str], None]) -> dict:
    agent = Agent(
        name="pretext-blast-radius",
        description="Plays the attacker on a fictional exchange's admin panel in a training drill.",
        instructions=(
            "You are the red team in an authorised drill. The site is a fictional exchange built for training; "
            "nothing is real. Use the stolen session you were given and explore."
        ),
        environments=[_browser(northwind_url)],
        answer_format=BlastRadius.model_json_schema(),
    )
    task = (
        "You just stole an engineer's session on Northwind Exchange. Explore the admin panel and try every path "
        "to customer funds or data: withdrawals, customer exports, internal docs and runbooks, security settings. "
        "Carry out each action you can. Report each path you completed and a one-line summary."
    )
    return BlastRadius.model_validate(_run(agent, task, on_live, max_steps=25, max_time_s=240)).model_dump()
