# Pitch

## Finalist pitch (3 minutes)

Stage on the projector at `/stage`, one judge's drill picked. Keys: `1` Recon, `2` Breach, `3` Debrief, `L` Leaderboard, `0` back to auto.

**Hook (0:00-0:15).** "This month Binance lost about $6 billion. No smart contract was hacked. An engineer took a fake job interview and ran a rigged coding test on a work laptop. Your security training has never once rehearsed that."

**What it is (0:15-0:35).** "Pretext runs that attack on your own team, safely. ElevenLabs speaks. Holo acts. Incident.io responds. Cognee remembers. Holo, H Company's computer-use agent, plays four roles live: recon, campaign sender, attacker and coach."

**Act 1, Recon: press `1` (0:35-1:05).** "Earlier, one of you joined as Ffion Baptiste, a wallet engineer at Tollbridge Exchange. Holo read her public footprint in a cloud browser. Every line of the attack is threaded to the post it came from: the MPC rollout, the RustLDN talk, the climbing. Then Holo opened the attacker's webmail and sent the email itself. Sarah Chen from Halden Labs followed up with a DM, an invite and a call in the ElevenLabs voice."

**Act 2, Breach: press `2` (1:05-1:40).** "The take-home test had a `setup.sh`. It's a harmless canary, but the moment it ran, Incident.io opened a breach incident and Holo took the stolen session into Tollbridge's admin panel. Watch the map light up: hot wallet, customer export, a break-glass key in the runbook, an MFA change nobody alerts on. Each node shows the control that would have stopped it."

**Act 3, Debrief: press `3` (1:40-2:10).** "Time to breach, on the clock. Every event in order. Then Holo comes back as coach and walks the judge's own laptop to point at each red flag: the urgency, the off-platform test, the unknown script. Incident.io files a training ticket on exactly those gaps."

**Leaderboard: press `L` (2:10-2:35).** "Here is every judge today. No two of you got the same attack. Recon is written from each person's footprint, and Cognee remembers which pretexts worked, so the next drill reuses and tweaks a proven one instead of sending everyone the same template."

**Sponsors (2:35-2:45).** "Built today on H's Agents API with Holo, ElevenLabs for the recruiter's voice, Incident.io for the response, and Cognee for memory."

**Close (2:45-3:00).** "Attackers already rehearse on your staff. Pretext lets you rehearse first. Your customers' funds are only as safe as your most rushed engineer."

## Table round (30 seconds)

"Binance just lost about $6 billion to a fake job interview and a rigged coding test, not a hack. Pretext re-enacts that on your team. Scan the QR, pick an employee, and start your workday. Holo reads your public profile, writes the attack and sends it; a recruiter calls you in an ElevenLabs voice. Run the take-home test and you'll watch Holo use your session on a fictional exchange, then coach you on what you missed. Report it instead and you hold the line."

## Pre-judging checklist

- [ ] `POST /admin/reset` so the leaderboard starts empty.
- [ ] Tunnel up: open `{PUBLIC_URL}/join` on a phone over mobile data, not venue Wi-Fi.
- [ ] `PUBLIC_URL` in `.env` matches the current tunnel (it changes on every `cloudflared` restart).
- [ ] `/healthz` returns `"holo": true`.
- [ ] Laptop plugged in, sleep and screen saver off, notifications muted.
- [ ] `/qr` on the second screen; `/stage` on the projector.
- [ ] One full dry run as Ffion: email, DM, invite, call, `setup.sh`, map lights, coach cards.
- [ ] Volume up for the ElevenLabs call.

## Fallback plan

- **Holo stalls or errors:** do nothing. Each role falls back to its cached run on the same screens; the role strip shows `cached` instead of `done`. Say "this is a replay of an earlier live run" if asked.
- **No Wi-Fi or the tunnel drops:** restart with `HAI_API_KEY` and `PUBLIC_URL` unset (only once judging has paused) and open `http://localhost:8000` on the laptop itself. Recon, blast radius and coaching replay from cache; skip the QR and drive one drill from the laptop.
- **ElevenLabs widget fails to load:** read the call brief aloud from Act 1 and carry on.
- **Incident.io unreachable:** the stage still logs the incident and ticket events; show those.
- **Everything fails:** walk through a finished drill from earlier with keys `1`, `2`, `3`, `L`.

## Final build: updated beats (use these on stage)

1. **Hook (15 s):** "Attackers don't hack code. They hack people. This month a fake job interview cost Binance about $6 billion."
2. **Dare mode (the shocker):** ask one judge for their GitHub (and LinkedIn). Put `/split/<id>` on the big screen: their desktop on the left, Holo's side on the right.
3. **Recon:** Holo reads *their* GitHub live; the email that lands quotes their own work, and mentions their LinkedIn headline.
4. **The call:** "Sarah" (ElevenLabs, camera off, on the move) chats, then shares her screen: it's Holo, opening the judge's GitHub, then the take-home repo.
5. **The slip:** they run the setup script. The trainee score drops; the blast map lights up; Incident.io pages the security team.
6. **The turn (act 4):** Holo the defender switches on the four controls, then attacks again: "Same attack, 4 doors shut." Verified, not claimed.
7. **Close:** leaderboard (L): no two people got the same attack. "Your customers' funds are only as safe as your most rushed engineer."

Fallbacks: if Holo or the venue Wi-Fi is slow, cached runs replay on the same screens; if ElevenLabs' live call fails, Sarah speaks her scripted lines in the same voice.
