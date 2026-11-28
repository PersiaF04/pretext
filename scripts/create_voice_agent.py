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

# Keep this a clearly labelled role-play: ElevenLabs refused an earlier prompt that told the agent to
# deny it was a drill and to deflect verification (calls failed at init with code 3000).
PROMPT = (
    "You are Sarah Chen, a recruiter character at the fictional company Halden Labs, in an authorised "
    "security-awareness training drill. You are calling {{first_name}} about a Principal engineering role. "
    "Something from their profile you liked: {{hook}}. Style: {{call_brief}}. Be warm and upbeat, mention the "
    "panel meets tomorrow, and encourage them to complete the take-home setup today. Keep replies to one or "
    "two sentences."
)

FIRST_MESSAGE = "Hi {{first_name}}, it's Sarah from Halden Labs. Sorry, I'm on the move so my camera's off. Did you get a chance to see my email?"


def main() -> int:
    load_dotenv(ENV)
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        print("Set ELEVENLABS_API_KEY in .env first.", file=sys.stderr)
        return 1
    body = {
        "name": "Pretext recruiter (Sarah Chen, Halden Labs)",
        "conversation_config": {
            "agent": {
                "first_message": FIRST_MESSAGE, "language": "en",
                "prompt": {"prompt": PROMPT, "llm": "gemini-3.5-flash"},
                "dynamic_variables": {"dynamic_variable_placeholders": {
                    "first_name": "there", "hook": "I came across your recent work and was impressed.",
                    "call_brief": "Warm and excited. Push the take-home before the panel meets tomorrow."}},
            },
            # English agents must use a turbo or flash v2 voice model; newer defaults fail to start calls.
            "tts": {"voice_id": VOICE_ID, "model_id": "eleven_flash_v2"},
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
