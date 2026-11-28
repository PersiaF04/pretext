<p align="center"><img src="app/static/logo.png" alt="Pretext" width="420"></p>
<h1 align="center">Pretext</h1>

<p align="center">
  <a href="https://github.com/PersiaF04/pretext/actions/workflows/ci.yml"><img src="https://github.com/PersiaF04/pretext/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/kind-hack-orange" alt="kind: hack">
  <a href="https://luma.com/hcompany-6xo3"><img src="https://img.shields.io/badge/event-Computer%20Use%20Agents%20Hackathon%20London-blue" alt="event"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/FastAPI-H%20Agents%20API-009688" alt="FastAPI + H Agents API">
</p>

<p align="center"><strong>ElevenLabs speaks. Holo acts. Incident.io responds. Cognee remembers.</strong><br>
Social-engineering drills that feel real. Holo runs the attack on your team first, safely, and no two drills are the same.</p>

## Demo video

[**Watch the 1:48 demo**](https://github.com/PersiaF04/pretext/releases/download/harness-videos-47/walkthrough.mp4): a live drill in split screen, with the trainee's screen on the left and Holo's side on the right.

## Try it live

### **[https://pretext-drill.vercel.app](https://pretext-drill.vercel.app)**

One link. Press **Start a drill**, pick who you play, and do your job. Open the stage from the same page to watch Holo work.

Live on 28 Nov 2026 from the team's laptop with real Holo sessions. Everything is fictional and nothing touches real systems. If the link is down, run it yourself (below): without keys it replays recorded Holo runs.

## At a glance

![Pretext overview](docs/architecture/overview.svg)

## The idea

In November 2026 Binance reported the largest crypto theft on record, about $6.3B. No smart contract was hacked: attackers went around the cryptography with a fake job interview and a rigged coding test on a work laptop. Training videos and fake phishing emails don't prepare anyone for that.

Pretext re-enacts the attack, safely:

Holo, H Company's computer-use agent, plays **seven roles** in one drill, each visible live on the stage (its screen, clicks and reasoning):

1. **Recon:** reads the target's public footprint: a fictional persona, or in **Dare mode** the judge's own GitHub, plus their LinkedIn headline from a public search snippet.
2. **Campaign:** sends the spear-phishing email itself, from the attacker's webmail.
3. **Screen-share:** in a Teams-style interview, **ElevenLabs** voices recruiter "Sarah" (camera off, on the move) while Holo is her shared screen: the judge's GitHub, then the take-home repo.
4. **Attacker:** after `setup.sh` runs, explores Tollbridge Exchange with the stolen session and reports each door it opens.
5. **Coach:** reviews the trainee's inbox and points at every red flag.
6. **Defender:** switches on the controls that would have stopped it.
7. **Re-test:** attacks again to prove the doors are shut (act 4: "Same attack, 4 doors shut").

Meanwhile **Incident.io** fires a breach alert and a training ticket, **Zendesk** keeps one ticket per drill, and **Cognee** remembers which attacks worked so the next drill is different for each person. A live **trainee score** rates every decision.

Everything in the simulated world is fictional; the trainee's camera preview never leaves their browser.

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
| `ELEVENLABS_API_KEY`, `ELEVENLABS_AGENT_ID` | Sarah's voice on the call (`uv run python scripts/create_voice_agent.py` creates the agent and fills the id) |
| `INCIDENT_IO_ALERT_URL`, `INCIDENT_IO_TOKEN` | Breach alerts and training tickets |
| `ZENDESK_SUBDOMAIN`, `ZENDESK_EMAIL`, `ZENDESK_API_TOKEN` | One Zendesk ticket per drill |
| `COGNEE_SERVICE_URL`, `COGNEE_API_KEY`, `COGNEE_TENANT_ID` | Cognee Cloud memory: stores each drill, suggests the next attack |

### Set up Incident.io in 3 minutes

1. In incident.io, add an alert source and choose **HTTP** ([alert sources](https://docs.incident.io/alerts/alert-sources)).
2. Copy its URL (`https://api.incident.io/v2/alert_events/http/<id>`) into `INCIDENT_IO_ALERT_URL` and its secret into `INCIDENT_IO_TOKEN` (sent as `Authorization: Bearer`). If the URL already ends in `?token=...`, the token can stay empty.
3. Optional: add an alert route ([auto-create incidents](https://docs.incident.io/incidents/auto-create)) that creates an incident when the alert's `metadata.kind` is `breach`, and a lower-urgency one (or a follow-up only) for `training`.

Each drill sends `title`, `status: firing`, `description`, `deduplication_key` (`pretext-breach-<id>` / `pretext-training-<id>`), `metadata` and a `source_url` back to `/stage?drill=<id>`, as in the [HTTP alert event API](https://docs.incident.io/api-reference/alert-events-v2/create).

### Set up Cognee Cloud in 2 minutes

1. In [platform.cognee.ai](https://platform.cognee.ai), open **API Keys** and create a key.
2. From the **Connection** panel copy the **API base URL** (`https://tenant-<id>.<cloud>.cognee.ai`) and the tenant id.
3. Fill `COGNEE_SERVICE_URL`, `COGNEE_API_KEY` and `COGNEE_TENANT_ID`. Each drill is sent to the `pretext-attacks` dataset (`POST /api/v1/remember`), and the stage asks Cognee's graph which attack to try next (`POST /api/v1/search`). Without them, memory stays in a local file.

### Dare mode: GitHub and LinkedIn

- Holo reads the judge's GitHub live. LinkedIn sends cloud browsers to its sign-in wall, so Holo reads the profile's public search result instead, or a **saved copy** the profile owner provides: put `data/saved/linkedin-<slug>.json` (git-ignored, never published) and Holo reads it at `/saved/linkedin/<slug>`.
- Researching someone takes 1–2 minutes. To make a judge's drill instant, pre-research their links before the demo: `curl -X POST <app>/admin/research -d "github=<url>&linkedin=<url>"`; the result is reused for 3 hours.

### Set up Zendesk in 3 minutes

1. Start a [14-day free trial](https://www.zendesk.com/register/) (no card) and note your subdomain (`<subdomain>.zendesk.com`).
2. In Admin Center, [turn on API token access and create a token](https://support.zendesk.com/hc/en-us/articles/8662004958746).
3. Fill `ZENDESK_SUBDOMAIN`, `ZENDESK_EMAIL` (an agent's email) and `ZENDESK_API_TOKEN`; calls use HTTP Basic as `<email>/token`.
4. Optional: add a [trigger](https://support.zendesk.com/hc/en-us/articles/4408823703962) on the tag `pretext-breach` to escalate.

When a drill's email goes out, Pretext opens an internal ticket (tags `pretext`, `pretext-drill`) linking to `/stage?drill=<id>`. A breach adds a note, sets it pending and tags `pretext-breach`; a report tags `pretext-held`; coaching adds the red flags and solves it. Calls run in the background and are skipped without the three keys.

## Demo

1. Open `/join`: type your name, pick a persona, optionally add your GitHub and LinkedIn (Dare mode).
2. Your work desktop opens (mail, chat, calendar, Meet, terminal, browser) with a short briefing.
3. Within about a minute: the recruiter's email, a DM, an invite, then an incoming call. Join it.
4. Run the take-home (breached) or report it (held the line).
5. Watch Holo's side: `/stage?drill=<id>` (keys 1–4 and L), or both at once on **`/split/<id>`**.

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
  System_Ext(zd, "Zendesk")
  Rel(judge, pretext, "Plays a persona, gets drilled")
  Rel(pretext, h, "Recon and blast-radius sessions")
  Rel(h, pretext, "Cloud browser reads profiles, attacks Tollbridge")
  Rel(judge, el, "Recruiter call in the browser")
  Rel(pretext, inc, "Breach incident, training ticket")
  Rel(inc, trainer, "Tickets")
  Rel(pretext, cog, "Remember and recall attacks")
  Rel(pretext, zd, "One internal ticket per drill")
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
