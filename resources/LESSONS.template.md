# {{GAME_NAME}} Gauntlet — Institutional Memory & Guardrails

Read before Stage 1 (Director Scout) to avoid repeating failed approaches, and inject the 3–5 most relevant **Hard Guardrails** into Stage 2 (Builder). Keep concise (~60 lines max; merge or prune stale entries).

---

## Hard Guardrails (Inject Relevant Rules into Future Builders)
- **Single-Backend Lock (Bootstrap):** Keep all visual evolution, shaders, and captures strictly on `{{PRIMARY_RENDERER}}`. Never spend turns implementing fallback-renderer parity unless explicitly requested.
- **Forbidden Paths Freeze (Bootstrap):** Never create or edit scripts inside {{FORBIDDEN_PATHS}}. Reuse existing verification hooks and delete temporary captures before finishing.
- **Macro Player-Visible Impact (Bootstrap):** Avoid subtle micro-tweaks that disappear in live play; every cycle must deliver an unmistakable visual or game-feel improvement across the matched capture views while honoring `{{PERFORMANCE_BUDGET}}`.

---

## Reusable Proven Patterns (Keep / Build On)
*(Append short summaries of landed systems, key files, and measured frame-time costs here after each PASS.)*

---

## Open Polish Debt (Swept Every N Feature Cycles)
*(Append 1 crisp bullet per passing cycle's `MINOR_POLISH_DEBT` — format: `- [ ] [Cycle #N · <view>] <file(s)>: <symptom>`. Limit each sweep judgment to {{SWEEP_VIEWS}} matched views. Defer lower-priority items or split essential coverage.)*

---

## Attempt & Cooldown Ledger
| Cycle | Pillar / Approach | Outcome | Root Cause / Lesson | Cooldown / Next Angle |
|---:|---|---|---|---|
