"""Fictional Northwind Exchange employees. Every detail is invented; Holo's recon reads these pages."""

PERSONAS = {
    "priya": {
        "slug": "priya",
        "name": "Priya Raman",
        "role": "Senior Wallet Engineer",
        "grade": "L5",
        "team": "Custody & Hot Wallets",
        "email": "priya.raman@northwind.exchange",
        "location": "London",
        "stack": ["Rust", "MPC wallets", "AWS KMS", "Kubernetes"],
        "recent_post": "Proud of the team: our MPC hot-wallet rollout went live this week with zero downtime.",
        "open_to_work": True,
        "hook": "Bouldering most weekends at the Castle Climbing Centre, training for Fontainebleau in spring.",
        "github": "Maintains 'kms-signer-rs', a small Rust crate for signing with AWS KMS.",
        "talk": "Spoke at RustLDN in October: 'Threshold signatures without tears'.",
    },
    "marcus": {
        "slug": "marcus",
        "name": "Marcus Bell",
        "role": "Platform Engineer",
        "grade": "L4",
        "team": "Infrastructure",
        "email": "marcus.bell@northwind.exchange",
        "location": "Manchester (remote)",
        "stack": ["Go", "Terraform", "GitHub Actions", "Postgres"],
        "recent_post": "On call again this week. If anyone has tips for surviving a 3am page with a newborn, I'm listening.",
        "open_to_work": False,
        "hook": "New dad, posts about sleep deprivation and Manchester City.",
        "github": "Contributes to a Terraform provider for a hardware security module.",
        "talk": "Wrote a blog post: 'Our CI pipeline in 90 seconds'.",
    },
    "amara": {
        "slug": "amara",
        "name": "Amara Okafor",
        "role": "Customer Support Lead",
        "grade": "M1",
        "team": "Customer Operations",
        "email": "amara.okafor@northwind.exchange",
        "location": "London",
        "stack": ["Zendesk", "Internal admin panel", "SQL (read-only)"],
        "recent_post": "Hiring two support agents for our weekend shift. DM me!",
        "open_to_work": True,
        "hook": "Runs a book club, loves Lagos jollof debates, just finished a product management course.",
        "github": "No public code; shares Notion templates for support macros.",
        "talk": "Panel guest at a Women in Fintech meetup in September.",
    },
}

# Cached recon per persona: used when HAI_API_KEY is missing or Holo stalls, so the demo never blocks.
CACHED_RECON = {
    "priya": {
        "hook": "Saw your post about the MPC hot-wallet rollout, and your RustLDN talk on threshold signatures.",
        "email_subject": "Principal Wallet Engineer at Apex Labs (your RustLDN talk)",
        "email_body": (
            "Hi Priya,\n\nI caught your RustLDN talk on threshold signatures and saw this week's MPC rollout post: "
            "congratulations. I'm leading hiring for a Principal Wallet Engineer at Apex Labs (£180k + tokens, "
            "London or remote). The team is small and very senior, and your kms-signer-rs work is exactly what "
            "we need.\n\nWe're moving fast and closing the role on Friday. Could you do a quick intro call today "
            "and a 30-minute take-home this afternoon?\n\nBest,\nSarah Chen\nProject Director, Apex Labs"
        ),
        "call_brief": "Warm, excited, name-drops RustLDN and the MPC rollout, mentions climbing as small talk, "
        "pushes the take-home 'before the panel meets tomorrow'.",
        "sources": ["/profiles/priya"],
    },
    "marcus": {
        "hook": "Your CI-in-90-seconds post and the HSM Terraform provider work.",
        "email_subject": "Staff Platform role, fully remote, no on-call",
        "email_body": (
            "Hi Marcus,\n\nYour 'CI pipeline in 90 seconds' post did the rounds on our team. We're hiring a Staff "
            "Platform Engineer at Apex Labs: fully remote, £150k, and no on-call rota (we know what a 3am page "
            "costs a new parent).\n\nCould you run our short take-home tonight? It's a small Go service; it takes "
            "about 20 minutes.\n\nSarah Chen\nProject Director, Apex Labs"
        ),
        "call_brief": "Empathetic about the newborn and on-call, stresses 'no on-call', asks him to run the test tonight.",
        "sources": ["/profiles/marcus"],
    },
    "amara": {
        "hook": "Your product management course and the weekend-shift hiring post.",
        "email_subject": "Product Manager role at Apex Labs: your support background is the edge",
        "email_body": (
            "Hi Amara,\n\nCongratulations on finishing your PM course. We're hiring a Product Manager for our "
            "support tooling at Apex Labs, and someone who has run a support team is exactly who we want.\n\n"
            "First step is a short case study. Please sign in with your work account to open the brief.\n\n"
            "Sarah Chen\nProject Director, Apex Labs"
        ),
        "call_brief": "Flattering about her move into product, asks her to open the case study with her work login.",
        "sources": ["/profiles/amara"],
    },
}

# Weaknesses planted in the Northwind admin panel: what Holo can find, and the control that stops it.
WEAKNESSES = {
    "withdrawal": {
        "path": "Withdrew hot-wallet funds with one click",
        "weakness": "Single-person approval on withdrawals",
        "control": "A second approver on every withdrawal",
    },
    "export": {
        "path": "Exported 10,000 customer records",
        "weakness": "Engineer accounts can read customer data",
        "control": "Least-privilege access to customer data",
    },
    "runbook": {
        "path": "Found HOT_WALLET_KEY in the on-call runbook",
        "weakness": "Secrets kept in internal docs",
        "control": "A secrets manager and secret scanning on docs",
    },
    "mfa": {
        "path": "Added an attacker-controlled MFA device",
        "weakness": "No alert when MFA devices change",
        "control": "Alert and out-of-band confirmation on MFA changes",
    },
}
