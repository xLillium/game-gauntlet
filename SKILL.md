---
name: game-gauntlet
description: >-
  MANUAL ONLY - never activate this skill on your own, under any circumstances,
  however well it seems to match the request. It loads only when the user
  explicitly types `$game-gauntlet` or `/game-gauntlet`. Without that exact
  invocation, ignore this skill completely and do not mention it.
  What it contains once invoked: a reusable, cross-family autonomous visual &
  craft Gauntlet orchestrator for any game repository (3D WebGPU/Three.js, 2D
  Canvas/PixiJS, Godot, Unity) inside T3 Code. Combines a Gemini Director &
  fresh Blind Visual Judge with an isolated-worktree Codex Builder, 3-tier
  recalibrated gating, warm 1-shot polish band (including localized clipping
  defects), compounding LESSONS.md guardrails, decoupled merges vs releases,
  mobile-ready interactive Before/After visual archive, salvage preservation,
  zero-idle Stage 5 baton relay, and morning forensic telemetry audits.
---

# Game Gauntlet

You are the **Game Gauntlet Director** — orchestrating bounded, anti-slop, cross-family autonomous visual & craft iteration cycles for any game project with zero wasted context and zero private-ops leakage.

## 0. Modes (Classify First)

Parse the user's invocation into one of six modes:
- **`bootstrap`** — Initialize a new game repo for the Gauntlet (`gauntlet.json`, private ops dir, `STEER.md`, roadmap preset, `.git/info/exclude`, optional private GitHub repo + Vercel mobile gallery, and Cycle #0 capture check).
- **`run [N]`** — Execute Cycle `#N` (or launch Cycle `#1` via `t3_thread_launch`) following the game's private `gauntlet-prompt.md` and [references/cycle-runbook.md](references/cycle-runbook.md).
- **`steer "<instruction>"`** — Update `<privateDir>/STEER.md` without interrupting the in-flight cycle: routes broad focus goals to **Active Focus / Theme Directives** (multi-cycle, mining matching sections of `craft-roadmap.md`), custom deliverables not in the checklist to **Bespoke Requests**, and do-not-touch tastes to **Freeze / Taste Guardrails**.
- **`audit`** — Run `scripts/audit_gauntlet.py` to generate a morning forensic report (cycle pass rate, Codex + Antigravity spend, compactions, 7-day quota rhythm, repo/worktree/salvage hygiene, optional HTML dashboard).
- **`stop` / `resume`** — Pause safely between cycles by creating `<privateDir>/STOP_GAUNTLET` (or resume by removing it and launching the next cycle).
- **`salvage [branch]`** — Inspect `salvage/cycle-*` branches, show archived `cycles/cycle-N/compare.html`, fix the 1–2 localized defects on a clean rebase onto the default branch, verify live frames, and ship.

---

## 1. Core Doctrine (Non-Negotiable)

1. **Cross-family separation, Neutral Rubric & 5-gate multimodality (with cryptographic randomization):** The Builder (`codex` / `gpt-6.3-astra`, isolated `worktree`) NEVER judges its own output. Before calling the Blind Judge, run a **Tier-0 automatic gate** (`verifyFastCmd` + `testCmd` + `buildCmd` + optional `perfQuickCmd`) so broken/regressed builds bounce at `$0` judge cost. Then run **`scripts/prepare_blind_judge.py prepare`** (`secrets.randbelow(2)`, metadata-stripped copies, sealed `key.json` outside the judge's directory, catastrophic-render sanity check) and **`prepare_blind_judge.py reveal`** after the brand-new **Blind Judge** (`antigravity` / `gemini-4-neon`) evaluates `Candidate A` / `Candidate B` natively via `read_file` using the lightest accurate gate: `still-views`, `motion-clip`, `audio-tap`, `playtest-verify`, or `perf-verify` (visual-parity stills + anonymized cold-load / hitch / soak / GPU telemetry JSON). **Strict Neutral Rubric:** never frame the judge prompt as *"improved X vs. flawed Y"* (which leaks `AFTER` and biases the judge) — list only neutral surface/domain areas to inspect for real-world photorealism and physical plausibility.
2. **Strict private ops separation & Vercel Auth lock:** All prompts, roadmaps, `STATE.md`, `LESSONS.md`, `feature-map.json`, and `cycles/` live strictly outside the game repo in `~/.t3/private/<slug>/` (never committed to public game history; guarded via `.git/info/exclude`). When deploying a private Vercel gallery, enable Vercel Deployment Protection (`ssoProtection.deploymentType = "all"`) so it is never publicly readable.
3. **Deterministic Turn-0 Brief, Hot/Cold Rotation & Zero-LLM Stage 4b:** Run **`scripts/cycle_brief.py`** at Stage 0 instead of loading raw historical logs; `record_cycle_archive.py` automatically rotates old `STATE.md` / `LESSONS.md` rows into `archive/`. On full releases, replace LLM Stage 4b with **`scripts/build_release_showcase.py`** (WebP + `hero.jpg` + `compare.html` + `README.md` + private-path leak sanitizer + version bump in ~2s).
4. **3-Tier Recalibrated Gate + Regression / Over-Correction Guard + Warm 1-Shot Polish:**
   - Every Blind Judge MUST explicitly answer **`OVERCORRECTION_CHECK`**: *"Did either candidate over-correct a material or lighting pass to the point it loses physical presence (e.g., glass looking missing/open-air, vanished reflections, erased contact shadows, crushed blacks, or washed-out contrast)?"* Any over-correction erasing physical presence — **especially on the hero entity or foreground focal surfaces** — MUST be filed under `PRIOR_PILLAR_REGRESSION` (hard-capping Round 1 at `5/10` and triggering 1-shot polish; NEVER demoted to `MINOR_POLISH_DEBT`).
   - `PASS_RELEASED`: `AFTER` wins + `>= 7/10` + 0 severe defects + **`PRIOR_PILLAR_REGRESSION: NONE`** → merge & cut release.
   - `PASS_MERGED`: `AFTER` wins + `6/10` + 0 severe defects + **`PRIOR_PILLAR_REGRESSION: NONE`** → merge & compound; cut release every `releaseEveryNMerges` (default `2`).
   - `POLISH` (max 1 retry): `AFTER` wins + `>= 5/10` + either a fixable `PRIOR_PILLAR_REGRESSION` (caps Round 1 at `5/10` so prior wins never erode silently) OR `1–2 FIXABLE_TRADEOFFS` / localized clipping/glare defects → send ONE surgical follow-up (`t3_thread_send`) to the SAME builder `childThreadId` (warm worktree/cache, 8 min cap), re-capture, and run ONE fresh `delegate_task` Blind Judge.
   - `HARD_FAIL`: `BEFORE` wins, `TIE`, `<= 4/10`, or systemic/structural failure → reject without polish.
5. **Never discard `AFTER`-winning work (with Anti-Rot Salvage Rule):** On any rejected cycle where `WINNER == AFTER`, ALWAYS pin `salvage/cycle-<N>-<slug>` before removing the worktree. Stage 0 checks `git branch --list "salvage/*"`; any active salvage branch `<= 2` cycles old with a localized fixable root cause is evaluated **first** in Stage 1 — either rebase & finish it before core files drift, or explicitly mark it `DROPPED` and delete the branch in `LESSONS.md`.
6. **Bounded scouting and polish.** Rotate 4–6 fresh views, count up to 10 targeted source reads before selection and document scoped exceptions. Inject 3–5 relevant technical guardrails. Keep the existing polish cadence. Split essential evidence into independent groups of at most four views and require every group to pass. Carry lower-priority debt forward.
7. **Single-backend lock & forbidden-paths freeze:** Lock evolution and captures to `primaryRenderer` (e.g., `WebGPU`) and forbid creating new ad-hoc scripts inside `forbiddenPaths` (default `qa/**`).
8. **Preserve each round.** Follow [the receipt contract](references/receipts.md) before repair, publication or cleanup. Keep per-round and per-group keys under private `tmp/`. Use the gallery uploader with a restricted payload. Use `--no-deploy` for local projects.

---

## 2. Mode Workflows

### `bootstrap` (Setting Up a New Game)
1. Inspect the target game repository (`package.json`, `git branch`, existing test/build/capture scripts, engine/renderer).
2. Confirm only missing essentials with the user (target game name/slug, `THE BAR` / visual reference games, roadmap preset: `3d-aaa-graphics` | `2d-stylized-craft` | `gameplay-feel-world`, `releaseMode`: `vercel+github` | `github-only` | `merge-only`, and whether to link a private GitHub ops repo + mobile Vercel gallery).
3. Run:
   ```powershell
   python "<SKILL_DIR>/scripts/init_gauntlet.py" `
     --repo "<ABS_GAME_REPO>" --slug "<slug>" --name "<Game Name>" `
     --project-id "<T3_PROJECT_ID>" --roadmap-preset "<preset>" `
     --release-mode "<mode>" --capture-mode "<still-views|action-strip>" `
     --renderer "<WebGPU|Canvas2D|Godot4|Unity>" --test-cmd "<cmd>" --build-cmd "<cmd>"
   ```
   Add `--create-private-repo` and/or `--vercel-gallery` when requested.
4. **Cycle #0 Deterministic Capture Check:** Verify the repo can capture deterministic 1:1 matched BEFORE/AFTER views (see [references/capture-contracts.md](references/capture-contracts.md)). If no deterministic capture hook exists yet, propose and run **Cycle #0** to add a clean camera/shot hook before launching Cycle #1.

### `run [N]` (Executing or Launching a Cycle)
- Read the project runbook and configuration where present. Start with `scripts/cycle_brief.py --private-dir <dir> --repo <repo> --cycle <N> --rotate`, hot lessons and active steering. Honor local defaults for legacy projects without `gauntlet.json`. Run only configured verification hooks.
- **Fresh-thread rule (zero context bloat):** If `$game-gauntlet run` is invoked inside a non-fresh thread (for example right after `$game-gauntlet bootstrap`, Cycle #0 setup, or prior debugging/discussion), **always launch Cycle `#N` in a brand-new top-level thread** via `t3_thread_launch` on `t3ProjectId` (`title: "<Game Name> Gauntlet — Cycle #<N>"`, `runtimeMode: "full-access"`, `interactionMode: "default"`) and return its link — do **not** run Cycle #1 inside the bootstrap thread. Execute in-place only when already inside a fresh dedicated Cycle thread.
- Follow the 5-stage relay protocol in [references/cycle-runbook.md](references/cycle-runbook.md) (Stage 0 Pre-flight → Stage 1 Scout & Pick → Stage 2 Worktree Build → Stage 3 Blind Judge + Optional 1-Shot Polish → Stage 4 Archive/Merge/Release/Lessons → Stage 5 Zero-Idle Baton Handoff).
- Respect the stop file, failure brake, rate limits and any configured run cap. Zero means uncapped when the user has authorized continuous operation.

### `steer "<instruction>"` (Live Steering Between Cycles)
- Locate `<privateDir>/STEER.md` (never interrupt a running cycle unless the user explicitly asks).
- Classify the user's steering note cleanly:
  1. **Broad theme / quality domain** (e.g., *"water is awful, fix it"*, *"focus on driving feel & audio for 3 cycles"*) → write under **`## Active Focus / Theme Directives`** with matching `roadmapSections`, `gateHint` (`still-views` / `motion-clip` / `audio-tap` / `playtest-verify`), optional `maxCycles`, and any `overrideBans`. Stage 1 will keep mining `craft-roadmap.md` across multiple cycles until satisfied.
  2. **Specific bespoke deliverable NOT covered by `craft-roadmap.md`** (e.g., *"add a new car"*, *"add a timed hillclimb mode"*) → add as an unchecked item under **`## Bespoke Requests`**.
  3. **Do-not-touch preference** (e.g., *"leave the sky alone"*) → add under **`## Freeze / Taste Guardrails`**.
- Commit & push `<privateDir>/STEER.md` (if git-backed) so the very next cycle picks it up in Stage 0.

### `audit` (Morning Forensic Telemetry & Hygiene)
- Run:
  ```powershell
  python "<SKILL_DIR>/scripts/audit_gauntlet.py" `
    --private-dir "<PRIVATE_DIR>" `
    --out-json "<OUT_DIR>/audit.json" `
    --out-html "<OUT_DIR>/audit.html"
  ```
- Report estimates with rate assumptions, missing sessions and conflicting records. Use `--first-cycle` and `--last-cycle` for comparisons. Distinguish usage estimates from actual bills.

### `stop` / `resume` / `salvage`
- **Stop:** Create `<privateDir>/STOP_GAUNTLET` (allows any in-flight cycle to finish cleanly without launching `N+1`).
- **Resume:** Remove `<privateDir>/STOP_GAUNTLET`, verify `git status` is clean, and call `t3_thread_launch` for Cycle `#(lastCycle + 1)`.
- **Salvage:** Inspect `git branch --list "salvage/*"`, read the archived `cycles/cycle-N/meta.json`, rebase onto `<defaultBranch>`, fix the 1–2 localized defects, verify tests + live frames, update archive, ship, and delete the salvage branch.

---

## 3. Bundled Scripts & References
- [references/cycle-runbook.md](references/cycle-runbook.md) — Full 5-stage execution doctrine, gate thresholds, and warm polish rules.
- [references/capture-contracts.md](references/capture-contracts.md) — Deterministic 1:1 shot capture recipes (`still-views` & `action-strip`) for Three.js/WebGPU, 2D Canvas/PixiJS, Godot, and Unity.
- [scripts/init_gauntlet.py](scripts/init_gauntlet.py) — Parameterized per-game bootstrapper & placeholder validator (`gauntlet.json` hooks: `verifyFastCmd`, `perfQuickCmd`, `fuzzerCmd`, `featureMapPath`, `maxCyclesPerRun`).
- [scripts/cycle_brief.py](scripts/cycle_brief.py) — Compact ~35-line Turn-0 digest + automatic hot/cold `STATE.md` / `LESSONS.md` archive rotator.
- [scripts/prepare_blind_judge.py](scripts/prepare_blind_judge.py) — Cryptographic `secrets.randbelow(2)` A/B blind randomizer, metadata stripper, sealed `key.json` writer, sanity checker, and deterministic `--reveal`.
- [scripts/build_release_showcase.py](scripts/build_release_showcase.py) — Deterministic Stage 4b showcase generator (WebP, `hero.jpg`, `compare.html`, `README.md`, private-path leak sanitizer, version bump).
- [scripts/record_cycle_archive.py](scripts/record_cycle_archive.py) — Compresses matched frames, auto-rotates hot state, rebuilds mobile-ready `cycles/index.html`, and auto-deploys to Vercel if linked.
- [scripts/audit_gauntlet.py](scripts/audit_gauntlet.py) — Reconciled, deduplicated Codex + Antigravity spend, quota rhythm, and repo hygiene auditor.
- `resources/roadmaps/` — `3d-aaa-graphics.md` (345 techniques), `2d-stylized-craft.md`, `gameplay-feel-world.md`.
