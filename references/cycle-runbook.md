# Game Gauntlet — 5-Stage Cycle Runbook & Doctrine

This reference defines the exact operational contract for every autonomous Gauntlet cycle.

---

## Stage 0 — Pre-Flight & Kill-Switch Check (~2 min)
1. **Check `<privateDir>/STOP_GAUNTLET`.** If it exists, halt immediately and do not launch a follow-up thread.
2. **Verify clean workspace:** Check `git status` on `<defaultBranch>` in `<repoPath>` and ensure no leftover dev server, preview server, headless browser, or Blender/DCC GPU render job from an earlier run is active.
3. **Load live memory & check active salvage branches:** Read `<privateDir>/AGENTS.md`, `STATE.md`, `LESSONS.md`, `STEER.md` (if present), and `craft-roadmap.md`, and run `git branch --list "salvage/*"` in `<repoPath>`. Never load giant historical log files.

---

## Stage 1 — Director Scout & Pick (~5 min)
1. **Capture live baseline:** Start the game locally on `127.0.0.1` (`devUrl`), capture fresh **`primaryRenderer`** views matching `captureMode` (`still-views` or `action-strip`), and **shut the server down immediately**.
2. **Diagnose against THE BAR:** Compare the live frames ruthlessly against target AAA/indie visual references and `THE BAR` in `gauntlet.json`.
3. **Obey `STEER.md` & `LESSONS.md` cooldowns:**
   - **Active Focus / Theme Directives (multi-cycle):** If an active theme exists in `STEER.md`, treat it as a persistent multi-cycle goal (never a forced 1-cycle checkbox). Mine ALL matching sections of `craft-roadmap.md` (`Water`, `Reflections`, `Game Feel`, `Audio`, `VFX & Physics`, etc.) for the highest-impact 1–3 unchecked techniques advancing that theme right now, and honor any `overrideBans`.
   - **Bespoke Requests:** If an unchecked custom deliverable exists (not covered by `craft-roadmap.md`), scope 1 clean slice toward it.
   - **Freeze / Taste Guardrails:** Never alter systems frozen in `STEER.md`.
   - **Anti-Rot Salvage Check (before drifting):** If `git branch --list "salvage/*"` has an active `AFTER`-winning `salvage/cycle-<N>-<slug>` branch `<= 2` cycles old with a localized fixable root cause (and no urgent `STEER.md` override blocks it), evaluate it **first** — either pick rebasing & finishing it in this cycle before core files mutate underneath it (delete the salvage branch once merged), OR explicitly mark it `DROPPED` in `LESSONS.md` and delete the branch so zero salvage branches ever rot silently.
   - **Periodic Studio Polish Sweep:** Every `polishSweepEveryNCycles` (default `5`) feature cycles, if `>= 3` unchecked items exist under `## Open Polish Debt` in `LESSONS.md` (and no urgent `STEER.md` Active Theme overrides it), run a 1-cycle bundled **Studio Polish Sweep** clearing the top 3–5 open polish items in one shot and resetting `cyclesSincePolishSweep: 0`.
   - **Cooldowns:** Never re-attempt a failed `LESSONS.md` angle unless explicitly solving its logged root cause.
4. **Pick ONE player-visible pillar + 1–3 exact techniques + the lightest matching Gate Mode:**
   - `still-views` (visuals/lighting/materials/water/world): 2–3 pixel-locked PNGs (~12s capture, ~3–5k judge tokens).
   - `motion-clip` (game feel/camera/physics/hitstop/VFX/animation): 1 deterministic `5–6 s` `720p@30fps` scripted clip + <=30-line telemetry JSON (~15s capture, ~2–4k judge tokens).
   - `audio-tap` (engine/footsteps/spatial audio/reverb/Doppler/SFX): 1 deterministic `6–8 s` headless `.wav` tap + RMS/peak/clipping JSON (~12s capture, ~1–2k judge tokens).
   - `playtest-verify` (core gameplay loops/AI/controls/UI flow): deterministic Playwright bot scorecard + 1 short `5 s` clip + 1–2 visual-regression guard PNGs (~20s capture, ~3–5k judge tokens).
5. **Lock deterministic BEFORE artifacts:** Save the matched BEFORE artifacts for the chosen Gate Mode to `<captureTmpDir>/` along with exact camera poses/URLs/input script/seed so Stage 3 matches 1:1. Clean up any extra exploratory scout captures before Stage 2.

---

## Stage 2 — Isolated Worktree Build (45 min cap)
1. Call `orchestrator_capabilities` once per thread before the first `delegate_task`.
2. Dispatch Builder via `delegate_task`:
   - Default roster: `providerInstanceId: "codex"`, `model: "gpt-6.3-astra"`, `options: [{ "id": "reasoningEffort", "value": "high" }, { "id": "serviceTier", "value": "default" }]`, `isolation: "worktree"`.
   - Using `serviceTier: "default"` instead of priority/ultra preserves ~4–5× more weekly quota with zero loss in craft quality.
3. **Builder brief checklist (mandatory):**
   - **THE BAR:** State studio-level expectations verbatim.
   - **Single Goal + Exact Vocabulary:** Name the one player-visible upgrade and its 1–3 `craft-roadmap.md` techniques.
   - **Injected Guardrails (~150 tokens):** Paste the 3–5 most relevant `Hard Guardrails` & `Reusable Proven Patterns` from `LESSONS.md`.
   - **OWNS / MUST NOT TOUCH:** Enumerate owned source/asset paths and explicitly ban `forbiddenPaths` (e.g., `qa/**`).
   - **Single-Backend Lock:** Evolve and test strictly on `primaryRenderer`; do not waste turns adding parity to frozen fallback backends.
   - **Performance & Correctness Bar:** Preserve `performanceBudget`, `testCmd`, and `buildCmd`.
   - **Hygiene:** Bind any server to `127.0.0.1`, shut it down before returning, delete temp captures, commit cleanly on the worktree branch, and disclose any known flaws or unverified assumptions.

---

## Stage 3 — Capture AFTER, Blind Judge & Warm 1-Shot Polish (5–15 min)

### 3a. Matched AFTER Capture
In Builder's worktree, verify `testCmd` and `buildCmd` pass. Serve the built output on `previewUrl`, capture the **exact same 1:1 AFTER artifacts** for this cycle's Gate Mode (`still-views` PNGs, `motion-clip` video + telemetry, `audio-tap` `.wav` + stats, or `playtest-verify` scorecard + clip + regression stills), and **immediately stop the preview server**.

### 3b. Fresh Blind Multimodal Judge
Spawn a **brand-new** `delegate_task` (`antigravity` / `gemini-4-neon`, `thought_level: "high"` or `"xhigh"`, no worktree).
- **Cryptographic `Candidate A` vs `Candidate B` randomization:** Run `scripts/prepare_blind_judge.py prepare` (`secrets.randbelow(2)`, metadata-stripped `cand_a_*` / `cand_b_*` copies, sealed out-of-dir `key.json`, `--expect-visual-diff` sanity check) and reveal with `prepare_blind_judge.py reveal` after the judge finishes; NEVER reveal which candidate is Before vs After.
- **Native multimodal inspection:** Tell the judge to inspect the artifacts directly via `read_file` — PNGs for `still-views`, video clips + anonymized telemetry for `motion-clip`, `.wav` files + RMS/clipping stats for `audio-tap`, or playtest clip + anonymized scorecard + regression stills for `playtest-verify`.
- **Zero contamination & Strict Neutral Rubric:** Never forward Builder's claims, diff stats, or self-reported numbers to the judge. **NEVER frame the evaluation rubric as *"improved X vs. flawed Y"* (e.g., *"clearer glass vs. unnatural milky haze"* or *"crisp borders vs. blurry splats"*)** — directional framing leaks which candidate is `AFTER` and triggers confirmation bias. List ONLY neutral surface/domain areas to inspect purely for real-world photorealism, lighting coherence, and physical material plausibility.
- **Focused-pillar grading rubric:** Ask the judge to grade this focused visual pass on its own merits without penalizing it for unrelated pillars:
  - `WINNER`: `Candidate A` | `Candidate B` | `TIE`
  - `SCORE` (`1–10`):
    - `1–4`: regression, broken/artificial slop, or indistinguishable
    - `5`: unmistakable improvement in its pillar, held back by 1–2 specific fixable trade-offs or localized defects
    - `6`: clean, unmistakable single-pillar visual craft win with zero severe defects and zero distracting trade-offs
    - `7–8`: standout studio-grade upgrade clearly felt in live play
    - `9–10`: generational leap
  - `SEVERE_DEFECTS`: `NONE` or explicit **structural / systemic** defects (broken renderer/lighting, missing core geometry, widespread scene-wide clipping, texture corruption)
  - `OVERCORRECTION_CHECK`: *"Did either candidate over-correct a material or lighting pass to the point it loses physical presence (e.g., glass looking missing/open-air, vanished reflections, erased contact shadows, crushed blacks, or washed-out contrast)?"* Any over-correction that erases physical material presence — **especially on the hero entity or foreground focal surfaces** — MUST be filed under `PRIOR_PILLAR_REGRESSION` (NEVER demoted to `MINOR_POLISH_DEBT`, even if other views in a multi-view sweep look strong).
  - `PRIOR_PILLAR_REGRESSION`: `NONE` or concrete visible regressions degrading an **already-shipped pillar** (e.g., TAA smearing crisp foreground tarmac/shadows, lighting washing out clean signage, or over-corrected glass losing physical reflections). Any non-`NONE` regression hard-caps Round 1 `SCORE` at `5/10` (must be fixed in 1-shot polish or rejected/salvaged).
  - `FIXABLE_TRADEOFFS` / `MINOR_POLISH_DEBT`: `NONE` or 1–2 concrete **localized** imperfections in the *new* feature (allowed to ship on `>= 6/10`, automatically logged under `## Open Polish Debt` in `LESSONS.md` for the next periodic Studio Polish Sweep).
  - Per-view `What Improved` + `Trade-Offs`.

### 3c. 3-Tier Gate, Regression Guard & Warm 1-Shot Polish Band
| Verdict | Criteria | Next Action |
|---|---|---|
| **`PASS_RELEASED`** | `AFTER` wins + `>= 7/10` + `SEVERE_DEFECTS: NONE` + `PRIOR_PILLAR_REGRESSION: NONE` + 0 unfixed localized defects | Stage 4 Branch A (Merge + Release; log any `MINOR_POLISH_DEBT`) |
| **`PASS_MERGED`** | `AFTER` wins + `6/10` + `SEVERE_DEFECTS: NONE` + `PRIOR_PILLAR_REGRESSION: NONE` + 0 unfixed defects | Stage 4 Branch B (Compound merge; cut release every `N` merges; log any `MINOR_POLISH_DEBT`) |
| **`POLISH`** (max 1 retry) | `AFTER` wins + `>= 5/10` + `SEVERE_DEFECTS: NONE` (or 1–2 localized defects) + either a fixable `PRIOR_PILLAR_REGRESSION` OR `1–2 FIXABLE_TRADEOFFS` | Send **ONE** `t3_thread_send` to the SAME Builder `childThreadId` (warm worktree/cache, 8 min cap) fixing ONLY those exact items → re-capture → run **ONE fresh** `delegate_task` Blind Judge → route strictly to `PASS_RELEASED`, `PASS_MERGED`, or `FAIL` |
| **`HARD_FAIL`** | `BEFORE` wins, `TIE`, `<= 4/10`, OR systemic/structural defects | Skip polish → Stage 4 Branch C (Reject) |

> **Why warm 1-shot polish matters:** In production runs, ~40% of cycles hit `5/10` on Round 1 due to 1–2 localized issues (e.g., near-field fog haze, a single bloom hotspot, a blotchy gravel patch, or a clipped planter). Sending a surgical 8-minute follow-up on the warm Builder thread converts nearly all of them into clean `6–7/10` wins at a fraction of the cost of discarding and restarting.

---

## Stage 4 — Mandatory Visual Archive, Ship Gate & Institutional Memory

### 4.0 Mandatory Visual Archive (EVERY Cycle)
Write `<captureTmpDir>/manifest.json` and run:
```powershell
python "<SKILL_DIR>/scripts/record_cycle_archive.py" --private-dir "<PRIVATE_DIR>" --manifest "<CAPTURE_TMP_DIR>/manifest.json"
```
This archives compressed JPEGs, builds `cycles/cycle-N/compare.html`, updates `cycles/index.html` (mobile `touch-action: none` slider + click-flip + side-by-side + `robots.txt`), and deploys ONLY `cycles/` to Vercel if linked.

### 4.1 Verdict Routing
- **Branch A — Full Release (`PASS_RELEASED`, or `PASS_MERGED` when `mergesSinceRelease + 1 >= releaseEveryNMerges`):**
  1. Merge Builder's worktree branch into `<defaultBranch>`, verify `testCmd`, bump version, reset `mergesSinceRelease: 0`.
  2. If `releaseMode` is `vercel+github` or `github-only`, delegate **Stage 4b** (`codex` / `gpt-6.3-astra`, `medium`, 5 min cap, shared checkout) to produce compressed `.webp` pairs, `hero.jpg`, interactive `public/releases/<tag>/compare.html`, and player-facing `docs/releases/<tag>/README.md` (strictly excluding private ops filenames/paths).
  3. Build, push `<defaultBranch>`, deploy (if `vercel+github`), publish GitHub Release, and verify HTTP `200`.
  4. Update `craft-roadmap.md` (`[x]`), `STATE.md`, `LESSONS.md`, re-run archive with `releaseTag`, commit private ops, prune worktree, delete temp captures.
- **Branch B — Compounding Merge (`PASS_MERGED` when `mergesSinceRelease + 1 < releaseEveryNMerges`):**
  1. Merge Builder's branch into `<defaultBranch>`, verify `testCmd` + `buildCmd`, push `<defaultBranch>`.
  2. Increment `mergesSinceRelease`, check off `craft-roadmap.md`, append pattern to `LESSONS.md`, commit private ops, prune worktree, delete temp captures.
- **Branch C — Reject (`FAIL` or `HARD_FAIL`):**
  1. Never merge or push the game repo.
  2. **Salvage protection:** If `WINNER == AFTER`, ALWAYS create `salvage/cycle-<N>-<slug>` pointing to Builder's commit before removing the worktree! Only delete the branch outright if `BEFORE` won, `TIE`, or systemic breakage occurred.
  3. Append 1 structured row (Root Cause, What Worked, Hard Guardrail, Cooldown) to `LESSONS.md` + 1 bullet in `STATE.md`, commit private ops, delete temp captures.

---

## Stage 5 — Zero-Idle Baton Handoff
1. Confirm zero stray processes and clean `git status`.
2. **Stop cleanly if ANY brake triggers:**
   - `<privateDir>/STOP_GAUNTLET` exists
   - `consecutiveFailures >= maxConsecutiveFailures`
   - Any provider quota or rate-limit error occurred
3. Otherwise call `t3_thread_launch` on `t3ProjectId` (`runtimeMode: "full-access"`, `interactionMode: "default"`) for Cycle `#(N+1)` and end the current thread cleanly with the verbatim link to Cycle `#(N+1)`.
