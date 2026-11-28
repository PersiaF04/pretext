# Design

**Brief.** Pretext's stage view is read by judges on a projector while a drill runs live. One job: make the slip and its cost obvious at a glance. Anti-reference: a SaaS dashboard of cards and charts.

**Concept.** The stage behaves like a blast map because one slip spreads outward from a person to their laptop to the company's most valuable systems. Three acts in one system: an evidence board (recon: each attack line threaded to the public post it came from), the live blast map (breach), and a flight recorder (debrief: time to breach, every event, Holo's coaching).

**Directions.** A evidence board, B blast map, C flight recorder (`.web-design/directions/sheet.jpg`). Persia picked B as the system with A and C as acts.

**Tokens.** Apple system type: SF Pro and SF Mono via `-apple-system` / `ui-monospace` on Apple devices, Inter and JetBrains Mono elsewhere. Palette: hazard yellow oklch(88% .18 98) on warm near-black oklch(17% .006 85). Ground oklch(24% .03 245), surface 29%, ink 96%, ink-2 76%, rule 42%. One accent with one job: hit oklch(64% .23 15) for anything compromised (text uses 70% for contrast); safe oklch(78% .12 160) for fixes and held lines; wait oklch(80% .12 85) for Holo running. 4px spacing, square cards, no shadows. Motion: acts enter in 450ms ease-out, nodes fill in 400ms; none under reduced motion.

**Trainee laptop.** Deliberately plain and light: it is a mundane work mail client, and the contrast with the stage is the point. No drill or Holo UI on it.

**Exceptions** (slop-check `--allow`): dark-ground (projected in a dark venue; chosen direction), mono-labels (mono marks data and timestamps), spacing-grid (remaining off-grid values are dot offsets).

**Names.** Fictional people and companies were renamed from stock AI names (Priya, Northwind, Apex, Kestrel) to Ffion Baptiste, Tollbridge Exchange and Halden Labs.
