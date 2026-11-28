# Decisions

- **2026-11-28 One FastAPI app for the whole world.** Profiles, Halden Labs, the laptop, Tollbridge and the scorecard are routes in one app behind one `cloudflared` tunnel, because H's cloud browser can't reach localhost and we have one day.
- **2026-11-28 Cached fallbacks everywhere.** Without `HAI_API_KEY`, or when a Holo run fails, recon and the blast radius replay cached runs so the judge demo never blocks.
- **2026-11-28 Call in the browser, not a phone line.** The ElevenLabs widget pops up on the laptop page: no telephony setup, and the whole table hears it.
- **2026-11-28 One bait first.** The take-home `setup.sh` canary. More baits only after the loop works end to end.
- **2026-11-28 Fictional personas by default.** A judge's real GitHub or personal site is an opt-in nice-to-have; recon never targets professional-network sites, which block cloud browsers.
- **2026-11-28 No overnight loop today.** The team builds live, so issues are labelled `backlog` with owners instead of `overnight`.
- **2026-11-28 A judge's real profile gets 30 s.** Live recon of a judge's `profile_url` is abandoned after 30 s for the persona's cached recon. Judge data lives only in `data/state.json`, and `/admin/reset` clears it.
