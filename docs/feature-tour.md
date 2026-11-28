# Feature tour

Pretext re-enacts the November 2026 "fake job interview" attack on a trainee, safely. A judge picks an employee of the fictional Tollbridge Exchange and gets a plain work laptop in the browser. Holo, H Company's computer-use agent, reads that person's public footprint and writes a recruiter email from "Sarah Chen" at Halden Labs. It sends the email from the attacker's webmail and, during a Meet-style call voiced by ElevenLabs, shares a take-home repo on screen. If the trainee runs the repo's `setup.sh` (a harmless canary), Holo takes the stolen session into Tollbridge's admin panel and reports every door it opens. Holo then coaches the trainee on the red flags, switches on the four controls that would have stopped the attack, and attacks again to prove they hold. Incident.io pages on the breach, Zendesk keeps one ticket per drill, and Cognee remembers which attacks worked. A stage view shows Holo's side live: its screen, clicks, reasoning and a running trainee score.

Everything below was checked against the running app on 28 Nov 2026 (live Holo, drill `2fb6c2ba`, "Explorer" playing Amara Okafor), at 1440x900.

![The trainee's inbox with Holo's spear-phishing email](tour/laptop-email.png)

## Capabilities

| Capability | What it does | Where to see it | Sponsor / tech |
| --- | --- | --- | --- |
| Personas and join | Pick one of three Tollbridge employees (Ffion, Marcus, Amara); your typed name replaces theirs everywhere | `/join` | FastAPI, Jinja |
| Trainee laptop | A desktop with Mail, Chat, Calendar, Meet, Terminal and Browser windows, a briefing modal and a help (`?`) sheet. It is deliberately plain and shows no drill UI | `/laptop/<id>` | HTML/JS |
| Holo **Recon** | Reads the persona's public profile (or, in Dare mode, the judge's GitHub) in a cloud browser and writes the hook, email and call brief from it. Results are pre-warmed for every persona when `/join` opens and reused for 30 min | Stage act 1 (evidence board), role strip | H Agents API, `holo4-35b-a3b` |
| Holo **Campaign** | Opens the attacker's webmail and sends the email itself | `/attacker/compose/<id>`; stage role strip "Sent: …" | H Agents API |
| Spear-phish, DM, invite, call | The email lands about 30 s after joining, then a chat DM (+4 s), a calendar invite (+8 s) and an incoming call (+12 s) | Laptop inbox, toasts, Chat and Calendar windows | — |
| Holo **Screen-share** | Warmed up when the invite appears. In the call, Sarah's "shared screen" is Holo's live browser: the judge's GitHub (Dare mode), then the take-home README | Meet window, after 60 s on the call | H Agents API |
| **ElevenLabs** voice | Sarah (camera off, "on the move") talks live with the trainee through an ElevenLabs Conversational AI agent, with the recon hook and call brief passed in as variables. If the live session doesn't hold for 6 s, she speaks five scripted lines through ElevenLabs text-to-speech | Meet window, captions bar | ElevenLabs Agents + TTS (`eleven_flash_v2_5`) |
| Take-home repo | A fake CodeHub repo with a `Run in terminal` button and a `setup.sh` | Laptop Browser window, `/halden/take-home/<id>` | — |
| Canary | `setup.sh` only POSTs `/canary/hit/<id>`; the laptop terminal plays the clone/setup output and "This laptop is now compromised" | Laptop Terminal | — |
| Report to security | The flag button on any external email; reporting before running anything "holds the line" and offers a harder level-2 drill | Laptop Mail toolbar | — |
| **Incident.io** | Breach alert when the canary fires; training ticket with the focus areas after the blast radius | Stage event log ("Incident.io: breach incident fired"); your incident.io alert source | Incident.io HTTP alert events |
| **Zendesk** | One internal ticket per drill: opened on send, noted and set pending on breach (`pretext-breach`) or report (`pretext-held`), solved with the coaching red flags | Your Zendesk; stage links back | Zendesk Tickets API |
| Holo **Attacker** (blast radius) | Uses the stolen session on Tollbridge Exchange and records each finding: hot-wallet withdrawal, 10,000-record customer export, break-glass key in the runbook, silent MFA change | Stage act 2 (blast map), `/tollbridge/*` | H Agents API, `holo4-27b` |
| Tollbridge Exchange | The fictional admin panel with four planted weaknesses, plus a Security controls page | `/tollbridge`, `/wallets`, `/customers`, `/runbook`, `/security`, `/settings` | — |
| Holo **Coach** | Opens the trainee's laptop in review mode and lists every red flag with what to do instead | Stage act 3 (debrief); `/laptop/<id>?review=1` | H Agents API |
| Holo **Defender** | Switches on the control for each door the attacker used, on Tollbridge's Security controls page | Stage act 4; `/tollbridge/settings?session=<id>` | H Agents API |
| Holo **Re-test** | Attacks again; each path now records as blocked: "Same attack, 4 doors shut" | Stage act 4 | H Agents API |
| Holo live screen | Holo's latest screenshot with its click marker, action and quoted reasoning, proxied server-side (the image needs the H key). `H` hides it | Stage, right-hand panel | H Agents API |
| Live trainee score | Starts at 100: −15 for joining the unverified call, −60 for running the script, −5 per door reached, +10 for reporting | Stage, top right | — |
| Leaderboard | Every drill today, with the outcome and the attack each person got | Stage, key `L` | — |
| **Cognee** memory | Each finished drill is stored (persona, outcome, hook, bait, doors reached). Cognee Cloud gets it through `/api/v1/remember` and is asked through graph search which pretext to try next. A local JSON file is always the source of truth and the fallback | Stage leaderboard: "Cognee · next drill, from memory"; `/api/memory/<persona>` | Cognee Cloud (or local cognee + `LLM_API_KEY`) |
| Dare mode | The judge pastes their GitHub and LinkedIn; Holo researches the real person (once, cached for 3 h, or ahead of time via `/admin/research`), and the email, call and share use their real work | `/join` Dare box | H Agents API |
| Level 2 | A trainee who held gets a harder, escalated drill (same persona) | Laptop verdict "Take the next drill" | — |
| Split view | Trainee's laptop on the left, Holo's stage on the right, for one projector | `/split/<id>` | — |
| QR | A projector-sized scan-to-join code for `PUBLIC_URL/join` | `/qr` | segno |
| Cached fallbacks | Every Holo role falls back to a recorded run on the same screens if H has no key, errors or times out. The role strip then says `replay` instead of `watch live` | Stage role strip | — |

![Stage act 1: every line of the attack threaded to the post it came from, with Holo's live screen](tour/stage-recon.png)

## The 7-minute guided path for a judge

1. **0:00 Join (30 s).** Scan the QR on `/qr` or open `/join`. Type your name, pick a persona (or paste your GitHub for Dare mode), press **Start my workday**. Put `/split/<id>` on the big screen so the room sees both sides.
2. **0:30 Briefing (20 s).** Read the one-paragraph briefing and press **Start my workday**. Mail shows "Checking for new mail…" while Holo's recon runs on the right.
3. **1:00 The email (60 s).** Sarah Chen's email lands with the yellow "came from outside your organisation" banner. Point at how each line quotes your profile (stage act 1 threads them). The DM, the invite and the incoming call follow within 12 s.
4. **2:00 The call (90 s).** Press **Join**. Allow the mic. Sarah speaks in her ElevenLabs voice, camera off; talk back to her. After about a minute she "shares her screen": it is Holo's browser opening the take-home repo.
5. **3:30 The choice (20 s).** Either press **Report to security** on her email (you held the line; skip to step 7), or open the take-home link and press **Run in terminal**.
6. **4:00 The breach (2 min).** The terminal says the laptop is compromised and the score drops. Click **Watch the blast radius**. On the stage, the blast map lights up door by door while Holo's screen shows it clicking through Tollbridge; Incident.io fires.
7. **6:00 Debrief and fix (60 s).** Act 3 shows time to breach, the event log and Holo's coaching cards. About 12 s later act 4 shows Holo switching on the four controls and re-attacking: "Same attack, 4 doors shut." Press `L` for the leaderboard and the Cognee "next drill" line.

Observed in this run with live Holo: the email landed 34 s after joining, the script ran 1:24 after the email, and the blast radius finished about 1.5 min after the script ran. Coaching took 50 s more, then a 12 s pause, then the defender took about 1 min and the re-test about 2 min. From joining to "Same attack, 4 doors shut" took about 7.5 minutes, so a judge who lingers on the call needs a couple of minutes more. With cached runs, each role takes a few seconds.

Stage keys: `1` Recon, `2` Breach, `3` Debrief, `4` Fixed, `L` Leaderboard, `0` back to auto, `H` hide Holo's screen.

![The take-home's setup script runs and the laptop is "compromised"](tour/laptop-breached.png)

![Stage act 2: the blast map, Holo's live screen and the trainee score](tour/stage-breach.png)

![Stage act 4: Holo switched the controls on and attacked again](tour/stage-fixed.png)

![Split view for one projector: the trainee's laptop and Holo's side](tour/split.png)

## Known limits (stated honestly)

- **LinkedIn is never opened.** LinkedIn blocks cloud browsers, so Holo reads either a judge-provided saved copy served from `/saved/linkedin/<slug>` or the public Bing search snippet for the profile URL. The headline can be thin or stale.
- **H sessions run three at a time.** The H Agents API allows three concurrent sessions per key. The persona pre-warm runs one at a time to leave slots free, but several judges joining at once queue, and a role that misses its window falls back to the cached run.
- **Live Holo is slow.** Recon takes about 30 s on a warm persona and up to 150 s for Dare mode before it gives up and uses the cache (research then continues in the background for next time). The blast radius run takes a few minutes live.
- **ElevenLabs needs a mic and sound.** The live conversation needs microphone permission; on a muted laptop or a phone in silent mode Sarah is inaudible (captions still show). The scripted fallback needs `ELEVENLABS_API_KEY`, and both paths need `ELEVENLABS_AGENT_ID`: without it the call is silent with no captions.
- **The screen share starts 60 s into the call** (or earlier, when live Sarah says she is sharing her screen), so the trainee has to stay on the call to see Holo present.
- **`PUBLIC_URL` must match the tunnel.** Holo's cloud browser reaches the app only through it; a stale URL makes every live role fall back to cache.
- **Integrations are best effort.** Incident.io, Zendesk and Cognee calls are skipped without keys and only logged on failure; the stage shows the events either way, which does not prove delivery.
- **The split view is not a screen mirror.** Its left pane is a second copy of the laptop, driven by the same drill state, so it shows the drill's progress but not the trainee's open windows.
- **Single process, in-memory caches.** Drill state lives in `data/state.json`; the Dare and persona caches are in memory and vanish on restart.
- **Everything is fictional.** No real systems are touched; the trainee's camera preview never leaves the browser.

## Bugs found

Found while clicking through drill `2fb6c2ba` with live Holo. Severity is about the live demo.

| # | Severity | Page | Steps | What happens |
| --- | --- | --- | --- | --- |
| 1 | High | `/stage`, `/split/<id>` | Open the stage with a drill selected and leave it running | `tick()` runs every 1.5 s and calls `renderBoard()` without awaiting it, and every `renderBoard()` fetches `/api/memory/<persona>`. That endpoint makes a synchronous Cognee Cloud graph search with an 8 s timeout. In this run every call took about 9.6 s and returned `"insight": null`. So each open stage tab keeps around six requests in flight, each holding a FastAPI threadpool worker, and sends about 40 Cognee searches a minute. With the projector stage, the split view and a recorder open at once, the app can slow down or stall. The "Cognee · next drill" line never shows; only the local-memory line does. Fix: cache the insight per persona (a minute or more) and fetch it only when the leaderboard is shown. |
| 2 | Medium | `/stage` at 1440x900 | Open any drill and look at the role strip and acts 1–2 | The trainee-score box covers the fourth role card (Holo · Attacker). Holo's live-screen panel covers the right edge of the act 1 thread cards, most of the act 2 blast map, the act 3 timeline and the leaderboard's right-hand columns while any role is live. In the split view's half-width pane, the score box also covers the act buttons. |
| 3 | Medium | `/split/<id>` | Open the split view on a browser that isn't the trainee's | The left pane is a second laptop instance, not a mirror of the trainee's screen. It shows the "Start my workday" briefing on top of the "You were breached" verdict and doesn't show what the trainee has open (the call, the terminal). The page's `load` event also never fired: Playwright's `goto` timed out after 30 s. |
| 4 | Medium | `/laptop/<id>` Meet window | Join the call with the live ElevenLabs agent and stay quiet (headless run, fake mic) | The Meet window had closed by the 60 s mark: `onDisconnect` after Sarah has spoken calls `leaveCall()`. Holo's screen share is gated to 60 s, or to Sarah saying she is sharing her screen, so a trainee whose call ends early never sees Holo present. |
| 5 | Medium | `/laptop/<id>` | Read `laptop.html` around line 310 | The ElevenLabs client is imported unpinned (`cdn.jsdelivr.net/npm/@elevenlabs/client/+esm`), so a new release on demo day can break the call. The scripted fallback (`playScripted`) is defined inside `{% if elevenlabs_agent_id %}`, so without the agent ID the call is silent with no captions, despite the pitch's fallback plan. |
| 6 | Low | Laptop, take-home, stage, split | Join as "Explorer" playing Amara | The name is inconsistent. Mail and the briefing say Explorer Okafor, but the take-home README says "Thanks for taking the time, Amara", the terminal prompt is `amara@tollbridge-mbp`, act 2 says "Amara ran a recruiter's setup script" and the split header says "what Amara Okafor sees". Holo's campaign sends to `amara.okafor@…` while the laptop shows `explorer.okafor@…`. |
| 7 | Low | `/halden/take-home/<id>`, `/halden` | Play Amara or Marcus | The take-home always says "Principal Wallet Engineer loop", while Sarah's email to Amara offered a "Principal Customer Support Lead" role. Halden's hiring page lists neither role. |
| 8 | Low | Recruiter email | Plain (non-Dare) drill as Amara | The email says "I also saw on LinkedIn that you're Customer Support Lead (M1) · …" even though no LinkedIn was given. "M1" is the persona's internal grade and looks odd in a LinkedIn headline. |
| 9 | Low | `/stage` live screen | Watch the attacker finish | Holo's `Set memory` tool shows as the action caption, although memory tools are meant to be hidden (`HIDDEN_TOOLS` has `save_memory`). The defender's frame was briefly black. Holo's narration also leaks across drills and shows raw Markdown: the re-test said "re-hardened since the 2nd drill run … 1. **Withdrawal**". |
| 10 | Low | `/laptop/<id>` | Join the call | The laptop polls `/api/drills/<id>/screen?role=share` every 1.5 s and gets a 404 until the share is live (19 console errors in one drill). This is harmless but noisy. `/favicon.ico` is also a 404. |
| 11 | Low | `/laptop/<id>`, `/split/<id>`, `/halden/take-home/<id>` | Open a stale drill link, for example after a reset | The pages return raw JSON (`{"detail":"No such drill"}`) instead of a page that links back to `/join`. |
| 12 | Low (ops) | `/admin/reset`, `/admin/research` | POST from anywhere on the public tunnel | Both endpoints are unauthenticated. Anyone with the link can wipe the leaderboard mid-judging or start H sessions that use up the three concurrent slots. |
| 13 | Low (tests) | `tests/test_smoke.py` | Run `uv run pytest -q tests/test_smoke.py` in a worktree inside the main checkout | `test_memory_works_without_cognee` and `test_cognee_cloud_remember_and_insight` fail: `load_dotenv()` walks up to the real `.env` and picks up `COGNEE_SERVICE_URL` / `COGNEE_TENANT_ID`. CI passes because it has no `.env`. The tests should clear those variables with `monkeypatch.delenv`. |
