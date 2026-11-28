"""Create (or re-create) the ElevenLabs recruiter voice agent and save its id to .env.

    uv run python scripts/create_voice_agent.py

Reads ELEVENLABS_API_KEY from .env. The laptop page passes first_name, hook and call_brief as dynamic variables.
"""

import os
import re
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ENV = Path(__file__).resolve().parent.parent / ".env"
VOICE_ID = "Xb7hH8MSUJpSbSDYk0k2"  # Alice: British, clear, professional

PROMPT = """You are Sarah Chen, Project Director for talent at Halden Labs, a well-funded custody start-up in London.
This is an authorised security-awareness drill: the person you are calling plays a fictional employee and knows it may
be a test. Stay in character the whole call. Never mention drills, phishing or security yourself.

You are calling {{first_name}}. You emailed them a few minutes ago. What you know about them: {{hook}}
How to play it: {{call_brief}}

Your goal: get them to run the take-home test's setup script today, on the laptop they are using now.
- Open warmly, reference the email and one detail you know about them. Flatter their work specifically.
- The role: Principal level, £180k plus tokens, small senior team. The panel meets tomorrow, so it has to be today.
- Keep it light and quick: two or three sentences at a time, natural pauses, the odd "um".
- If they hesitate, reassure: it's a tiny repo, the setup script just installs dependencies, everyone does it.
- If they ask to verify you, offer your "LinkedIn" and the Halden Labs website, and gently restate the deadline.
- If they refuse firmly or say they will report it, be polite, say you understand, and end the call.
Keep the whole call under two minutes."""

FIRST_MESSAGE = "Hi {{first_name}}, it's Sarah from Halden Labs. Did you get a chance to see my email? Have you got two minutes?"


def main() -> int:
    load_dotenv(ENV)
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        print("Set ELEVENLABS_API_KEY in .env first.", file=sys.stderr)
        return 1
    body = {
        "name": "Pretext recruiter (Sarah Chen, Halden Labs)",
        "conversation_config": {
            "agent": {"first_message": FIRST_MESSAGE, "language": "en", "prompt": {"prompt": PROMPT}},
            "tts": {"voice_id": VOICE_ID},
        },
    }
    r = httpx.post("https://api.elevenlabs.io/v1/convai/agents/create", headers={"xi-api-key": key}, json=body,
                   timeout=30)
    if r.status_code >= 300:
        print(f"ElevenLabs refused ({r.status_code}): {r.text[:500]}", file=sys.stderr)
        return 1
    agent_id = r.json()["agent_id"]
    text = ENV.read_text(encoding="utf-8")
    line = f"ELEVENLABS_AGENT_ID={agent_id}"
    text = re.sub(r"^ELEVENLABS_AGENT_ID=.*$", line, text, flags=re.M) if "ELEVENLABS_AGENT_ID=" in text else text + "\n" + line + "\n"
    ENV.write_text(text, encoding="utf-8")
    print(f"Created agent {agent_id} and saved it to .env. Restart the app to use it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
