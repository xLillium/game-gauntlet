# {{GAME_NAME}} Gauntlet — Creative Director Steering (`STEER.md`)

Edit this file anytime (or use `$game-gauntlet steer "..."` from any thread) to steer upcoming cycles **without interrupting the running cycle**. Stage 0/1 reads this file at the start of every cycle.

---

## Active Focus / Theme Directives (Multi-Cycle · Mines `craft-roadmap.md`)
*(Leave empty for autonomous Director scouting. Active themes stay in effect across as many cycles as needed: each cycle, Stage 1 inspects live frames/telemetry against the theme and picks the next 1–3 unchecked items across ALL relevant sections of `craft-roadmap.md`. Only mark a theme `SATISFIED` when the user clears it, `maxCycles` expires, or the Blind Judge grades that domain `>= 8/10` with zero major remaining gaps.)*

<!-- Example:
- **Theme:** Improve water reflections, shoreline foam & depth until studio-grade
  - `gateHint`: `still-views`
  - `roadmapSections`: `Water`, `Reflections`
  - `cyclesSpent`: `0` / `maxCycles`: `unlimited`
  - `overrideBans`: `none`
-->

<!-- Example (switching to gameplay/feel/audio):
- **Theme:** Graphics look strong — focus on driving feel, suspension physics, camera dynamics & engine/surface audio
  - `gateHint`: `motion-clip | audio-tap | playtest-verify`
  - `roadmapSections`: `Game Feel`, `Audio`, `VFX & Physics`, `Post-Processing & Camera`
  - `cyclesSpent`: `0` / `maxCycles`: `4`
  - `overrideBans`: `none`
-->

---

## Bespoke Requests (Specific Deliverables NOT in `craft-roadmap.md`)
*(Use ONLY for concrete custom features that have no matching checklist technique — e.g. adding a specific vehicle, weapon, level, or game mode. Check `[x]` only when the full deliverable passes its gate.)*

<!-- Example:
- [ ] Add a playable classic hot-hatch with cockpit dashboard & distinct exhaust note (`gateHint: still-views + audio-tap`)
-->

---

## Freeze / Taste Guardrails (Do Not Touch / Preserve)
*(Injected into Stage 1 & Stage 2 so the loop never alters areas you are already happy with.)*

<!-- Example:
- Sky & volumetric clouds look great — do not alter sky shaders unless fixing a regression.
-->

---

## Completed / Satisfied Steering History
*(Director moves satisfied themes and completed bespoke requests here with cycle numbers.)*
