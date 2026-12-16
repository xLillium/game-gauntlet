# Game Gauntlet (`$game-gauntlet`)

> **A reusable, cross-family autonomous visual & craft Gauntlet skill for game projects.**  
> Built for **T3 Code** + **Antigravity (Gemini 4 Neon)** + **Codex (GPT-6.3 Astra)** — compatible with 3D WebGPU/Three.js, 2D Canvas/PixiJS, Godot, and Unity games.

Game Gauntlet replaces runaway single-thread "keep improving the game" loops with a disciplined, self-chaining **5-stage relay**: a fresh **Director** scouts live frames and picks one high-impact craft pillar, an isolated-worktree **Builder** implements it under a hard time cap and injected institutional guardrails, a **fresh Blind Visual Judge** evaluates randomized Before/After frames with zero builder prose, a **warm 1-shot polish band** rescues `5/10` near-misses without throwing away work, every cycle is archived into a **mobile-ready Before/After visual gallery**, and clean wins compound automatically into releases.

---

## Architecture Overview

```mermaid
flowchart LR
    S0["Stage 0: Pre-Flight\nKill-switch · Clean git · Read LESSONS.md"]
    S1["Stage 1: Neon Scout & Pick\nCapture 1:1 BEFORE frames · Pick 1 gap + 1–3 roadmap terms"]
    S2["Stage 2: Astra Worktree Build\nIsolated worktree · 45m cap · Injected Hard Guardrails"]
    S3["Stage 3: Fresh Blind Judge\nRandomized A/B frames · Zero builder claims"]
    POL["Warm 1-Shot Polish\nSame builder thread · 8m cap · Fresh Judge Rd 2"]
    S4A["Stage 4A: Full Release\nMerge · Stage 4b compare.html · GitHub / Vercel"]
    S4B["Stage 4B: Compound Merge\nMerge to default branch · Increment mergesSinceRelease"]
    S4C["Stage 4C: Reject & Learn\nPin salvage/ if AFTER won · Log LESSONS.md"]
    ARC["Step 4.0: Mandatory Archive\nCompress JPEGs · Rebuild gallery · Auto-deploy mobile viewer"]
    S5["Stage 5: Zero-Idle Baton\nSafety brakes check · t3_thread_launch Cycle #(N+1)"]

    S0 --> S1 --> S2 --> S3
    S3 -->|"AFTER ≥ 7/10 · 0 defects"| ARC
    S3 -->|"AFTER 6/10 · 0 defects"| ARC
    S3 -->|"AFTER ≥ 5/10 + 1–2 fixable/localized flaws"| POL
    POL --> ARC
    S3 -->|"BEFORE / TIE / ≤4 / systemic"| ARC
    ARC -->|"PASS_RELEASED or Nth merge"| S4A --> S5
    ARC -->|"PASS_MERGED (< N merges)"| S4B --> S5
    ARC -->|"FAIL / HARD_FAIL"| S4C --> S5
```

---

## Empirical Production Results

Measured on a real WebGPU open-world driving showcase comparing a traditional 25-hour single mega-thread against an overnight 11-cycle Game Gauntlet relay (`Cycles #3 → #13`, 9 public releases in 8h 18m):

| Metric (Per Public Release) | Legacy 25h Mega-Thread | Game Gauntlet Relay | Improvement |
|---|---:|---:|---:|
| **Codex API-Equiv Spend / Release** | `$55.01` | `$14.06` | **3.91× cheaper** |
| **Combined Spend (Codex + Neon) / Release** | `$55.01` | `$25.88` | **2.13× cheaper** |
| **Codex Cached Input Tokens / Release** | `103.3M` | `23.5M` | **-77.3% tokens** |
| **7-Day Codex Pro Quota / Release** | `~3.0%` (`48%` in 25h) | `~0.67%` (`6%` in 8.3h) | **4.5× longer runway** |
| **Context Compactions / Release** | `2.94` | `0.33` (`0` in last 5) | **8.8× fewer** |
| **Wall-Clock Time / Release** | `93.8 min` | `55.4 min` | **1.69× faster** |
| **Overnight Pass Rate** | — | **11 / 11 PASS** (5 rescued by 1-shot polish) | Zero wasted blind passes |

---

## Key Features

- **Cross-Family Anti-Slop Gating:** Builder (`gpt-6.3-astra`, `high`, `default` tier) never judges its own output. Every candidate is graded blind by a fresh `gemini-4-neon` judge seeing randomized `A/B` frames with zero builder chat or metrics.
- **3-Tier Recalibrated Gate + Regression Guard + Warm 1-Shot Polish Band:** Separates `7–10/10` milestone releases, `6/10` compounding merges, and `5/10` near-misses; blocks silent erosion of previously shipped pillars (`PRIOR_PILLAR_REGRESSION` caps score at `5/10`), rescues localized defects via an 8-minute warm follow-up on the same builder thread, and logs harmless `MINOR_POLISH_DEBT` for automatic **Studio Polish Sweeps** every 5 feature cycles (clearing 3–5 accumulated blemishes in one pass).
- **Zero Lost Work (`salvage/` Pinning):** If a rejected cycle still had `WINNER == AFTER`, its commit is automatically pinned to `salvage/cycle-<N>-<slug>` before worktree teardown.
- **Compounding Institutional Memory (`LESSONS.md`):** Every failure and pass feeds concise `Hard Guardrails` (~150 tokens) directly into future builders and enforces cooldowns against repeated mistakes.
- **Strict Private Ops Separation:** All prompts, roadmaps, `STATE.md`, `LESSONS.md`, and `cycles/` live outside the game repository (`~/.t3/private/<slug>/`) with automatic `.git/info/exclude` protection so your "secret sauce" never leaks into a public game repo.
- **Live Creative Director Steering (`STEER.md` & `$game-gauntlet steer`):** Steer running loops asynchronously without interrupting the in-flight cycle — drop multi-cycle **Focus Themes** (which mine matching sections of `craft-roadmap.md` across as many cycles as needed), **Bespoke Requests** (for custom features not in the checklist), and **Freeze Guardrails** (protecting areas you already love).
- **Five evaluation modes** cover matched stills, motion, audio, playtests and performance. Choose the lightest mode with complete evidence. Run optional fast, quick, full and seeded fuzz checks only where configured.
- **Bounded scouting** starts with 4–6 rotating views and up to 10 targeted source reads. Record scoped exceptions. Keep every polish review to four matched views or fewer. All groups must pass.
- **Private history** keeps round evidence, hashes and usage references outside the gallery. Read [the receipt contract](references/receipts.md) before using the archive. Run `python -B -m unittest discover -s tests` for the offline bootstrap, privacy and accounting checks.
- **Mobile-Ready Visual, Video & Audio Cycle Archive:** Every cycle (PASS, MERGED, or FAIL) is archived into an interactive drag-slider / click-flip / side-by-side HTML viewer (`cycles/index.html`, with synced `<video>` and `<audio>` A/B players, `touch-action: none`, `robots.txt` `Disallow: /`) with optional zero-touch Vercel deployment.
- **Built-in Morning Forensic Audit (`audit_gauntlet.py`):** Scans both Codex `archived_sessions/` & `sessions/` (including exact 7-day `rate_limits` quota progression) plus Antigravity usage cache and git/worktree hygiene, generating terminal tables, JSON, and a standalone dark-mode HTML dashboard.
- **3 Bundled Craft Roadmaps:**
  - `3d-aaa-graphics.md` — 345 professional 3D lighting, shadow, reflection, ray-tracing, PBR material, geometry, sky, water, foliage, post-processing, animation, VFX, game-feel, audio, world-building, and performance techniques.
  - `2d-stylized-craft.md` — 2D lighting, shaders, parallax depth, animation juice, particles, and HUD polish.
  - `gameplay-feel-world.md` — camera feel, controls/kinesthetics, combat feedback, living world/NPCs, spatial audio, and UX flow.

---

## Prerequisites

- **T3 Code** with Antigravity (`gemini-4-neon`) and Codex (`gpt-6.3-astra`) providers configured
- **Python 3.10+** with **Pillow** (`pip install Pillow`)
- **Git 2.30+** (worktree support)
- Optional: **GitHub CLI (`gh`)** for GitHub Releases and private ops repo creation
- Optional: **Vercel CLI (`vercel`)** for production deploys and mobile-ready cycle gallery hosting

---

## Quick Installation

See [docs/installation.md](docs/installation.md) for full details across Windows, macOS, and Linux.

### Windows (PowerShell)
```powershell
# 1. Clone into your canonical Antigravity skills directory
git clone git@github.com:xLillium/game-gauntlet.git "$env:USERPROFILE\.gemini\config\skills\game-gauntlet"

# 2. Install Python dependency
pip install Pillow

# 3. Link into your active T3 Code Antigravity skills folder & shared ~/.agents/skills
$t3Skills = Get-ChildItem "$env:USERPROFILE\.t3\userdata\providers\antigravity" -Directory | Select-Object -First 1
cmd /c mklink /J "$($t3Skills.FullName)\config\skills\game-gauntlet" "$env:USERPROFILE\.gemini\config\skills\game-gauntlet"
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.agents\skills" | Out-Null
cmd /c mklink /J "$env:USERPROFILE\.agents\skills\game-gauntlet" "$env:USERPROFILE\.gemini\config\skills\game-gauntlet"
```

### macOS / Linux
```bash
git clone git@github.com:xLillium/game-gauntlet.git "$HOME/.gemini/config/skills/game-gauntlet"
pip install Pillow
mkdir -p "$HOME/.agents/skills"
ln -s "$HOME/.gemini/config/skills/game-gauntlet" "$HOME/.agents/skills/game-gauntlet"
```

---

## Usage (6 Modes)

`$game-gauntlet` is marked **`MANUAL ONLY`** — it never activates automatically. Invoke it explicitly in T3 Code:

| Command | What It Does |
|---|---|
| `$game-gauntlet bootstrap` | Inspects your game repo, runs `init_gauntlet.py` to create `~/.t3/private/<slug>/` (including `STEER.md`), updates `.git/info/exclude`, optionally sets up a private ops repo + mobile Vercel gallery, and verifies Cycle #0 deterministic captures. |
| `$game-gauntlet run` | Starts or executes the next Gauntlet cycle (launches a fresh top-level thread when invoked post-bootstrap; Stage 0 → Stage 5 zero-idle relay). |
| `$game-gauntlet steer "..."` | Adds a multi-cycle **Focus Theme** (mining `craft-roadmap.md`), a **Bespoke Request**, or a **Freeze Guardrail** into `<privateDir>/STEER.md` so the very next cycle obeys it without interrupting the running cycle. |
| `$game-gauntlet audit` | Runs `audit_gauntlet.py` for morning telemetry (pass rate, Codex + Antigravity cost, compactions, 7-day quota climb, git/worktree/salvage hygiene) + interactive HTML dashboard. |
| `$game-gauntlet stop` | Drops `<privateDir>/STOP_GAUNTLET` so any in-flight cycle finishes cleanly and halts before launching `N+1`. |
| `$game-gauntlet salvage` | Lists `salvage/cycle-*` branches, lets you inspect their archived frames, rebases onto your default branch, fixes the 1–2 localized defects, and ships. |

### Direct CLI Usage (Scripts)

```powershell
# Bootstrap a new game project manually
python scripts/init_gauntlet.py `
  --repo "C:\dev\my-game" `
  --slug "my-game" `
  --name "My Game" `
  --roadmap-preset "3d-aaa-graphics" `
  --release-mode "vercel+github" `
  --capture-mode "still-views" `
  --renderer "WebGPU" `
  --test-cmd "npm test" `
  --build-cmd "npm run build"

# Archive a cycle's Before/After frames and rebuild the gallery
python scripts/record_cycle_archive.py `
  --private-dir "C:\Users\YOU\.t3\private\my-game" `
  --manifest "qa/tmp/gauntlet/manifest.json"

# Run a morning forensic audit with an HTML dashboard
python scripts/audit_gauntlet.py `
  --private-dir "C:\Users\YOU\.t3\private\my-game" `
  --out-json "audit.json" `
  --out-html "audit.html"
```

---

## Repository Structure

```text
game-gauntlet/
├── SKILL.md                         # Antigravity / T3 Code skill entrypoint (MANUAL ONLY)
├── README.md                        # Project overview & quickstart
├── LICENSE                          # MIT
├── docs/
│   ├── installation.md              # Windows / macOS / Linux setup & optional Vercel gallery
│   └── architecture.md              # Deep dive: cost mechanics, gating math, privacy model
├── references/
│   ├── cycle-runbook.md             # Full 5-stage operational doctrine
│   └── capture-contracts.md         # Cycle #0 deterministic capture recipes (Three.js, 2D, Godot, Unity)
├── resources/
│   ├── gauntlet.template.json       # Per-game configuration schema
│   ├── gauntlet-prompt.template.md  # Parameterized autonomous relay prompt
│   ├── AGENTS.template.md           # Per-game ops rules template
│   ├── STATE.template.md            # Running state & release counter template
│   ├── LESSONS.template.md          # Institutional memory & cooldown template
│   ├── compare.template.html        # Digital Foundry-style public release slider template
│   └── roadmaps/
│       ├── 3d-aaa-graphics.md       # 345-item 3D AAA rendering & craft checklist
│       ├── 2d-stylized-craft.md     # 2D lighting, shader, parallax & juice checklist
│       └── gameplay-feel-world.md   # Camera, kinesthetics, world-life & audio checklist
└── scripts/
    ├── init_gauntlet.py             # Game bootstrapper + placeholder validation + git exclude
    ├── record_cycle_archive.py      # Visual archive compressor + gallery builder + Vercel deploy
    └── audit_gauntlet.py            # Forensic Codex + Antigravity telemetry & hygiene auditor
```

---

## License

MIT — see [LICENSE](LICENSE).
