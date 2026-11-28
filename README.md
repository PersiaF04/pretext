<h1 align="center">Pretext</h1>

<p align="center">
  <a href="https://github.com/PersiaF04/pretext/actions/workflows/ci.yml"><img src="https://github.com/PersiaF04/pretext/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/kind-hack-orange" alt="kind: hack">
  <a href="https://luma.com/hcompany-6xo3"><img src="https://img.shields.io/badge/event-Computer%20Use%20Agents%20Hackathon%20London-blue" alt="event"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/FastAPI-H%20Agents%20API-009688" alt="FastAPI + H Agents API">
</p>

<p align="center"><strong>ElevenLabs speaks. Holo acts. Incident.io responds. Cognee remembers.</strong><br>
Social-engineering drills that feel real, so your team meets the Binance attack before attackers do.</p>

## Try it live (2 minutes, two browser tabs)

You play a Tollbridge Exchange employee. Holo, H Company's computer-use agent, plays the attacker. Live on 28 Nov 2026 from the team's laptop through a Cloudflare tunnel, with real Holo sessions.

1. **Open the stage in one tab:** [https://transcript-missed-audio-long.trycloudflare.com/stage](https://transcript-missed-audio-long.trycloudflare.com/stage). This is the big-screen view the room watches. The strip at the top shows Holo's four jobs and what Holo says it is doing, live.
2. **Start your drill in another tab:** [https://transcript-missed-audio-long.trycloudflare.com/join](https://transcript-missed-audio-long.trycloudflare.com/join). Type your name, pick who to play (e.g. Ffion Baptiste, Senior Wallet Engineer) and press **Start my workday**. You land in your work inbox.
3. **Wait about a minute.** Holo is reading your persona's public profile and sending you a recruiter email from its own webmail. The stage's *Recon* act threads each line of the email back to the post it came from.
4. **Your inbox fills up:** the email, then a DM, a calendar invite, and a call from "Sarah Chen, Halden Labs".
5. **Choose:** click **Run ./setup.sh** (take the bait) or **Report to security** (hold the line).
   - Took the bait: the stage switches to *Breach*. Holo uses your session on the fake exchange and the blast map lights up as each door opens. Then *Debrief* shows your time to breach, the timeline and Holo's coaching.
   - Held the line: you can **Take the next drill**, a harder one.
6. Press **L** on the stage for the leaderboard: every person, the different attack each one got, and the outcome.

Other pages: [https://transcript-missed-audio-long.trycloudflare.com/qr](https://transcript-missed-audio-long.trycloudflare.com/qr) (QR code to join) and [https://transcript-missed-audio-long.trycloudflare.com/](https://transcript-missed-audio-long.trycloudflare.com/) (the fictional people and companies Holo reads). Everything is fictional and nothing touches real systems. If the link is down, run it yourself (below): without keys it replays recorded Holo runs.

## At a glance

![Pretext overview](docs/architecture/overview.svg)

## The idea

In November 2026 Binance reported the largest crypto theft on record, about $6.3B. No smart contract was hacked: attackers went around the cryptography with a fake job interview and a rigged coding test on a work laptop. Training videos and fake phishing emails don't prepare anyone for that.

Pretext re-enacts the attack, safely:

1. **Holo does recon** on a fictional employee's public footprint and writes the attack: a hook, a spear-phishing email, a call brief.
2. **The campaign builds trust:** email, DM, calendar invite, then the **ElevenLabs** recruiter's call, in the browser.
3. **The bait** is a take-home `setup.sh` that only reports that it ran.
4. **Holo explores the blast radius** with the stolen session on Tollbridge Exchange, a fictional admin panel with planted weaknesses.
5. **Incident.io** fires a breach incident and a training ticket on what to work on.
6. **Cognee remembers** which attacks worked, so the next drill reuses and tweaks a proven one, unique to each person.

Everything in the simulated world is fictional.

## Run it

```powershell
uv sync
uv sync --extra cognee     # optional: Cognee memory (needs LLM_API_KEY in .env)
cp .env.example .env        # add keys; everything falls back to cached runs without them
./run.ps1                   # app on :8000 plus a cloudflared tunnel
# put the tunnel's https URL in PUBLIC_URL in .env, then restart the app
uv run pytest -q
```

| Key | What it unlocks |
| --- | --- |
| `PUBLIC_URL` | The tunnel URL, so Holo's cloud browser can reach the app |
| `HAI_API_KEY` | Live Holo recon and blast radius ([get a key](https://platform.hcompany.ai/settings/api-keys)) |
| `ELEVENLABS_AGENT_ID` | The recruiter call pop-up |
| `INCIDENT_IO_ALERT_URL`, `INCIDENT_IO_TOKEN` | Breach incidents and training tickets |
| `LLM_API_KEY` | Cognee memory |

### Set up Incident.io in 3 minutes

1. In incident.io, add an alert source and choose **HTTP** ([alert sources](https://docs.incident.io/alerts/alert-sources)).
2. Copy its URL (`https://api.incident.io/v2/alert_events/http/<id>`) into `INCIDENT_IO_ALERT_URL` and its secret into `INCIDENT_IO_TOKEN` (sent as `Authorization: Bearer`). If the URL already ends in `?token=...`, the token can stay empty.
3. Optional: add an alert route ([auto-create incidents](https://docs.incident.io/incidents/auto-create)) that creates an incident when the alert's `metadata.kind` is `breach`, and a lower-urgency one (or a follow-up only) for `training`.

Each drill sends `title`, `status: firing`, `description`, `deduplication_key` (`pretext-breach-<id>` / `pretext-training-<id>`), `metadata` and a `source_url` back to `/stage?drill=<id>`, as in the [HTTP alert event API](https://docs.incident.io/api-reference/alert-events-v2/create).

## Demo

1. A judge opens `/join`, picks a persona and starts their workday on `/laptop/{id}`.
2. Holo's recon runs; the email, DM, invite and call arrive.
3. They run the take-home test (breached) or report it (held the line).
4. `/scorecard` shows the attack path, the blast radius with the missing controls, and the judge leaderboard.

Fallback: with no keys, or if Holo stalls, cached recon and blast-radius runs replay on the same screens.

## Architecture

Model: [`docs/architecture/architecture.yaml`](docs/architecture/architecture.yaml). Decisions: [`docs/decisions.md`](docs/decisions.md).

```mermaid
C4Context
  Person(judge, "Judge / trainee")
  Person(trainer, "Training team")
  System(pretext, "Pretext")
  System_Ext(h, "H Agents API (Holo)")
  System_Ext(el, "ElevenLabs")
  System_Ext(inc, "Incident.io")
  System_Ext(cog, "Cognee")
  Rel(judge, pretext, "Plays a persona, gets drilled")
  Rel(pretext, h, "Recon and blast-radius sessions")
  Rel(h, pretext, "Cloud browser reads profiles, attacks Tollbridge")
  Rel(judge, el, "Recruiter call in the browser")
  Rel(pretext, inc, "Breach incident, training ticket")
  Rel(inc, trainer, "Tickets")
  Rel(pretext, cog, "Remember and recall attacks")
```

```mermaid
C4Container
  Person(judge, "Judge")
  System_Boundary(p, "Pretext (FastAPI)") {
    Container(world, "Simulated world", "/profiles, /halden")
    Container(laptop, "Laptop", "/join, /laptop")
    Container(canary, "Canary", "/canary/*")
    Container(nw, "Tollbridge admin", "/tollbridge/*")
    Container(score, "Scorecard", "/scorecard")
    ContainerDb(store, "Drill state", "data/state.json")
  }
  System_Ext(h, "H Agents API")
  Rel(judge, laptop, "Uses")
  Rel(laptop, canary, "Runs the bait")
  Rel(canary, h, "Starts the blast radius")
  Rel(h, nw, "Clicks through weaknesses")
  Rel(h, world, "Reads profiles")
  Rel(nw, store, "Records the attack path")
  Rel(score, store, "Reads")
```
