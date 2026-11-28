# Working agreement

- **Kind: hack.** No payments, sign-in or legal pages. Optimise for the live demo and its fallback.
- The requested approach is binding. Keep implementations simple (KISS); SOLID and DRY where they help.
- Every change comes with a test or an honest note on how it was checked. Run `uv run pytest -q`.
- Never commit secrets. Keys live in `.env` (see `.env.example`).
- Every integration must degrade cleanly without its key; the cached demo runs must always work.
- Everything in the simulated world is fictional. Never point recon at real people without their opt-in.
- Conventional Commits. Small PRs into `main`.
- Update `docs/architecture/architecture.yaml` and the README diagrams in the same PR as any new box or arrow.
