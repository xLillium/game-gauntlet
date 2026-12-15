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

## Mode B: `action-strip` (Best for Combat VFX, Camera Juice, Hitstop, Animation, 2D/3D Action)
Static idle frames hide combat feel and VFX. Capture a **3-frame deterministic burst** at fixed simulation ticks (`t = 0.08s`, `t = 0.16s`, `t = 0.32s` after triggering an action) and either:
- Pass the 3 frames directly as `before_1..3.png` / `after_1..3.png` (`Anticipation`, `Impact`, `Follow-Through`), OR
- Stitch each 3-frame burst into a horizontal contact strip per view so the Blind Judge evaluates temporal choreography side by side.

**Contract:**
- Fixed timestep (`dt = 1/60`) with seeded RNG.
- Trigger the exact same scripted input sequence (`window.__gauntletTrigger("heavy_slash")` or CLI replay) on both builds.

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
