# Deterministic Visual Capture Contracts (Cycle #0)

The Blind Visual Judge only works when **BEFORE** and **AFTER** frames are **pixel-locked 1:1** (identical camera position, orientation, FOV, resolution, time-of-day, weather, and RNG seed). If the camera drifts or lighting shifts randomly between captures, the judge wastes signal on framing differences instead of craft differences.

Before launching **Cycle #1**, verify that the target game satisfies one of the two capture modes below. If it doesn't yet, run a fast **Cycle #0** to add a minimal deterministic shot hook.

---

## Mode A: `still-views` (Best for Environments, Lighting, Materials, Architecture, 2D Worlds)
Capture **2 to 3 fixed viewpoints** representing distinct lighting or compositional stress tests:
- **View 1 (Hero / Wide):** Broad framing showing sky, horizon, lighting mood, and macro silhouette density.
- **View 2 (Mid / Street or Gameplay Distance):** Normal play camera distance where textures, shadows, foliage, and grounding live.
- **View 3 (Stress / Alternate Mood or Close-Up):** Shade/sun transition, dusk/night/rain, water reflection, or close-up surface detail.

**Contract:**
- Same viewport dimensions (`1920x1080` or native game aspect).
- Fixed deterministic world clock / weather / seed (`?shot=hero&time=16.5&seed=42`).
- Wait for asset streaming + shaders + 10–30 warmup frames before grabbing the canvas/framebuffer.
- Output files: `<captureTmpDir>/before_1.png .. before_3.png` and `after_1.png .. after_3.png`.

---

## Mode B: `motion-clip` (Best for Game Feel, Camera Dynamics, Physics, Hitstop, Combat VFX, Animation)
Static frames hide responsiveness, camera weight, suspension travel, hitstop, and particle choreography. Keep video **short and crisp (`5–6 seconds`, `1280x720 @ 30fps`)** so capture finishes in ~15s and Gemini 4 Neon blind judging stays within ~2–4k tokens.

**Contract:**
- Replay the **exact same deterministic input script** on both builds (e.g., 1s idle → 2s hard launch/attack → 1.5s sharp corner drift/jump/impact → 1s brake/settle) with fixed timestep (`dt = 1/60`) and seeded RNG.
- Record via Playwright `recordVideo: { dir, size: { width: 1280, height: 720 } }` (producing `.webm`, or transcode to `.mp4` with `ffmpeg` if desired) AND emit a compact `<= 30`-line telemetry JSON (`inputToResponseMs`, `maxSlipAngle`, `suspensionTravel`, `hitstopFrames`, `cameraLagMs`, `frameTimeP99Ms`).
- Blind Judge calls `read_file` directly on randomized `cand_A.webm` vs `cand_B.webm` + anonymized telemetry JSON.

---

## Mode C: `audio-tap` (Best for Engine Sound, Footsteps, Surface Transitions, Spatial Reverb, Doppler, SFX/Music)
Headless Chromium normally mutes audio unless launched with explicit flags and tapped in-page. Capturing a **short `6–8 second` `.wav` clip** directly from the game's `AudioContext` is 100% deterministic, fast (~12s), and costs only **~1–2k tokens** when Gemini 4 Neon listens natively via `read_file`.

**Contract:**
- Launch Chromium with `channel: 'chromium'`, `args: ['--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream']`.
- Inject a tiny `page.addInitScript` tap on `AudioContext.prototype` (or connect a `ScriptProcessorNode` / `AudioWorklet` / `MediaStreamDestination` tee off `audioCtx.destination`) to capture PCM float samples into a standard `16-bit 44.1kHz WAV` buffer (`before_audio.wav` / `after_audio.wav`) while running a scripted 6–8s gameplay sequence (idle → rev/accelerate → surface transition → impact/brake).
- Also compute a tiny 10-line stats JSON (`durationSec`, `rmsDb`, `peakDb`, `clippedSamples`, `silenceRatio`, `activeNodeCount`) to catch muted audio (`rmsDb < -60`) or digital clipping (`peakDb >= -0.3`) automatically.
- Blind Judge calls `read_file` directly on randomized `cand_A.wav` vs `cand_B.wav` + anonymized stats JSON.

---

## Mode D: `playtest-verify` (Best for Core Gameplay Loops, AI/Traffic, Progression, Controls, UI Flow)
- Run a deterministic Playwright bot script exercising 2–3 core scenarios (e.g., full lap/encounter, edge-case collision, pause/resume/restart) emitting a compact JSON scorecard (`completed`, `softlocks`, `consoleErrors`, `aiStuckEvents`, `goalReachable`, `frameTimeP99Ms`).
- Pair with **1 short `5 s` clip + 1–2 visual-regression guard PNGs** so the Blind Judge confirms both gameplay/pacing improvement AND zero visual regressions.

*(Legacy `action-strip` — 3 fixed-tick PNGs at `t = 0.08s / 0.16s / 0.32s` — remains supported whenever video recording isn't available.)*

---

## Engine Recipes

### 1. Three.js / WebGPU / Vite Browser Games
Expose a tiny read-only query-param or debug hook (gated behind `?shot=` or dev/preview build):
```js
// Example query params: ?shot=plaza&quality=native&t=0
if (params.has("shot")) {
  applyPresetCamera(params.get("shot"));
  freezeClockAt(Number(params.get("t") || 0));
  window.__GAUNTLET_READY = false;
  waitForAssetsAndWarmupFrames(20).then(() => { window.__GAUNTLET_READY = true; });
}
```
Capture via Playwright / Chromium (`channel: 'chromium'`, `headless: true`, `--enable-unsafe-webgpu`, `deviceScaleFactor: 1`, `viewport: { width: 1920, height: 1080 }`):
- **Important WebGPU Playwright gotcha:** Always launch with **`channel: 'chromium'`** (the full Chromium binary, not Playwright's stripped headless shell) so hardware WebGPU adapter initialization succeeds on try #1.
- **Three.js TSL InstancedMesh migration gotcha:** When porting custom WebGL `#include <project_vertex>` billboard/instanced shaders to Three.js WebGPU TSL, use `material.vertexNode` (not `positionNode`) — `positionNode` runs before `InstanceNode` and can double-multiply `instanceMatrix`.
- Wait for `window.__GAUNTLET_READY === true`.
- Screenshot the canvas (`page.locator("canvas").screenshot({ path })`).
- Always shut down the Vite dev/preview server immediately afterward.

### 2. 2D Canvas / PixiJS / Phaser Browser Games
- Seed PRNG (`?seed=1337`), disable idle camera bob during `?shot=`, advance a deterministic number of fixed ticks (`step(1/60)`), then capture the `<canvas>` with Playwright.
- For pixel-art games, capture at exact integer scale (`image-rendering: pixelated`) so resampling blur never confuses the Blind Judge.

### 3. Godot 4 (CLI Headless / Windowed Movie-Maker or `--shot`)
Add a minimal CLI argument handler in an autoload script:
```gdscript
# godot --path . -- --gauntlet-shot=vista --out=qa/tmp/gauntlet/before_1.png
```
Wait `await get_tree().process_frame` (10 frames for GI/SDFGI/Volumetric Fog warmup), save `get_viewport().get_texture().get_image().save_png(out_path)`, then `get_tree().quit(0)`.

### 4. Unity (Batch / PlayMode Capture Hook)
Run Unity with `-executeMethod GauntletCapture.Run -shot vista -out qa/tmp/gauntlet/before_1.png` using `ScreenCapture.CaptureScreenshot` after advancing fixed frames and setting `Time.captureFramerate = 60`.

---

## Verification Checklist Before Cycle #1
- [ ] Running the capture command twice in a row on the same commit produces near-identical frames (no random clouds, camera drift, or unloaded placeholder textures).
- [ ] Capture finishes in **< 60 seconds** total for all 2–3 views.
- [ ] Local dev/preview server terminates cleanly with zero orphaned processes.
- [ ] `captureCmd` is saved in `<privateDir>/gauntlet.json`.
