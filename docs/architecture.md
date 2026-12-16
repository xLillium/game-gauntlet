# Architecture & Design Rationale

Game Gauntlet distills hard-won lessons from running dozens of hours of autonomous multi-model game craft into a repeatable, cost-efficient engineering system.

---

## 1. Why Fresh Threads Beat Long Mega-Threads

Long single-thread autonomous loops suffer from quadratic context growth and repeated compactions:
- Every turn re-sends `100k–250k` cached tokens, triggering repeated context compactions (`~3/release`) that erase architectural nuances.
- Model fatigue causes the agent to lose track of visual regressions it introduced 40 turns earlier.
- Self-judging creates confirmation bias: the model that wrote a shader almost always convinces itself the shader looks great.

**Game Gauntlet's fix:**
1. **One cycle = one fresh Director thread** (`Stage 5` hands the baton via `t3_thread_launch` to a brand-new thread with zero carry-over bloat).
2. **One build = one isolated git worktree** on a fresh Codex Builder thread capped at 45 minutes.
3. **One verdict = one brand-new Blind Judge thread** seeing ONLY randomized `Candidate A` / `Candidate B` frames — zero builder chat, zero diff stats, zero FPS claims.
4. **Institutional memory stays compressed (~60 lines):** `STATE.md` + `LESSONS.md` replace 200k tokens of raw chat history with dense, actionable engineering guardrails.

---

## 2. Why Cross-Family Pairing Works

| Role | Default Model | Strength Leveraged |
|---|---|---|
| **Director (Stage 0, 1, 4, 5)** | `gemini-4-neon` (`high`) | Vision acuity, holistic art-direction critique, clean orchestration |
| **Builder (Stage 2 & 3c Polish)** | `gpt-6.3-astra` (`high`, `default` tier) | Deep shader/graphics/engine implementation discipline, low hallucination |
| **Blind Judge (Stage 3b)** | `gemini-4-neon` (`high`, fresh thread) | Ruthless, uncontaminated visual evaluation against studio craft standards |
| Release showcase | `scripts/build_release_showcase.py` | Generate the comparison, images and release notes locally from a reviewed spec. Skip for local merges. |

Using `serviceTier: "default"` on Codex avoids unnecessary quota multipliers while keeping full `high` reasoning depth for shaders, compute passes, and scene geometry.

---

## 3. The 3-Tier Gate & Warm 1-Shot Polish Economics

Binary `PASS / FAIL` gates create two opposite failure modes:
- **Too strict (`≥7/10` only):** Throws away clean `6/10` wins or `5/10` builds that won every view except for one clipped prop or one specular bloom hotspot.
- **Too loose:** Lets visual regressions or distracting artifacts compound onto `main`.

The **3-Tier Gate + Warm Polish Band** solves both:
1. **`PASS_RELEASED` (`≥7/10`, 0 defects):** Ships immediately.
2. **`PASS_MERGED` (`6/10`, 0 defects):** Merges cleanly into `defaultBranch` to compound, cutting a public release automatically every `releaseEveryNMerges` (default `2`) merges so release history stays meaningful.
3. **`POLISH` (`≥5/10` + `AFTER` wins + 1–2 fixable/localized flaws):** Sends ONE surgical follow-up (`t3_thread_send`) to the **same** Builder thread (keeping its warm worktree and prompt cache, 8-minute cap) followed by a **brand-new** Blind Judge thread. Never polishes twice.
4. **`HARD_FAIL` (`BEFORE` wins, `TIE`, `≤4/10`, or systemic breakage):** Rejects immediately without wasting polish tokens, logs the root cause & cooldown in `LESSONS.md`, and preserves `salvage/cycle-<N>-<slug>` if `AFTER` had won.

---

## 4. Privacy & Secret-Sauce Separation

Game repositories are often public, whereas your prompts, craft roadmaps, institutional guardrails (`LESSONS.md`), and failed-cycle screenshots are your competitive workflow.

```text
Public / Game Repo (repoPath)               Private Ops Workspace (~/.t3/private/<slug>/)
├── src/                                    ├── gauntlet.json
├── public/releases/vX.Y.Z/compare.html     ├── gauntlet-prompt.md
├── docs/releases/vX.Y.Z/README.md          ├── AGENTS.md
└── .git/info/exclude  ◄── auto-guarded     ├── STATE.md
                                            ├── LESSONS.md
                                            ├── craft-roadmap.md
                                            └── cycles/
                                                ├── robots.txt (Disallow: /)
                                                ├── index.html (mobile viewer)
                                                └── cycle-N/ (before/after JPEGs + meta.json)
```

- `init_gauntlet.py` automatically writes a guarded exclusion block into `<repoPath>/.git/info/exclude`.
- Stage 4b release instructions explicitly forbid referencing private ops filenames or paths in public release notes or commit messages.
- If a mobile Vercel gallery is linked, ONLY `cycles/` is linked and deployed — never prompts, roadmaps, or lessons.

---

## 5. Telemetry & Forensic Auditing

`scripts/audit_gauntlet.py` reconciles three independent sources of truth:
1. `<privateDir>/cycles/cycle-*/meta.json` — ground-truth verdicts, scores, tags, and timestamps.
2. `~/.codex/archived_sessions/*.jsonl` **AND** `~/.codex/sessions/**/*.jsonl` — completed T3 Code Codex threads move into `archived_sessions/`, so scanning both ensures zero missing sessions. Extracts exact token counts, compactions, and `rate_limits.primary.used_percent` / `window_minutes` quota progression.
3. `~/.t3/userdata/usage-antigravity-cache-v1.json` — computes exact session windows via `min(ts)` and `max(ts)` across call rows (handling out-of-order cache entries safely).
