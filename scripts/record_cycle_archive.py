#!/usr/bin/env python3
"""
Record any Game Gauntlet cycle (PASS_RELEASED, PASS_MERGED, POLISH_PASS, FAIL,
or HARD_FAIL) into a game's private visual archive and rebuild the interactive
mobile-ready Before/After gallery (with optional automatic Vercel deploy).

Usage:
  python record_cycle_archive.py --private-dir /path/to/private/game --manifest manifest.json
  python record_cycle_archive.py --private-dir /path/to/private/game --rebuild-only
  python record_cycle_archive.py --private-dir /path/to/private/game --bundle-cycle 4 --out cycle4.html
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import os
import shutil
import tempfile
from gallery_payload import deploy
from round_history import atomic_write, preserve_original, write_round
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from PIL import Image
except ImportError as exc:
    raise SystemExit(
        "Pillow is required for record_cycle_archive.py. Install with: pip install Pillow"
    ) from exc

DEFAULT_MAX_WIDTH = 1600
DEFAULT_JPEG_QUALITY = 88


def resolve_private_dir(arg_dir: Path | None) -> Path:
    if arg_dir is not None:
        return arg_dir.expanduser().resolve()
    env_dir = os.environ.get("GAUNTLET_PRIVATE_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    raise SystemExit(
        "Error: --private-dir is required (or set GAUNTLET_PRIVATE_DIR)."
    )


def load_game_branding(private_dir: Path, title_override: str | None, subtitle_override: str | None) -> tuple[str, str]:
    game_name = private_dir.name
    renderer_label = "Matched"
    cfg_path = private_dir / "gauntlet.json"
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            game_name = cfg.get("gameName") or cfg.get("slug") or game_name
            renderer = cfg.get("primaryRenderer") or ""
            if renderer:
                renderer_label = f"Matched {renderer}"
        except Exception:
            pass
    title = title_override or f"{game_name} Gauntlet — Visual Cycle Archive"
    subtitle = subtitle_override or f"Every cycle's {renderer_label} Before / After frames (PASS, MERGED, POLISH & FAIL)"
    return title, subtitle


def ensure_robots_txt(cycles_dir: Path) -> None:
    cycles_dir.mkdir(parents=True, exist_ok=True)
    robots = cycles_dir / "robots.txt"
    if not robots.exists():
        robots.write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")


def save_compressed_jpeg(src: Path, dst: Path, *, max_width: int = DEFAULT_MAX_WIDTH, quality: int = DEFAULT_JPEG_QUALITY) -> tuple[int, int]:
    if not src.is_file():
        raise FileNotFoundError(f"Source frame not found: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as img:
        if img.mode in ("RGBA", "P", "LA"):
            bg = Image.new("RGB", img.size, (0, 0, 0))
            if img.mode == "P":
                img = img.convert("RGBA")
            bg.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
            img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")
        if img.width > max_width:
            new_h = max(1, round(img.height * (max_width / img.width)))
            img = img.resize((max_width, new_h), Image.Resampling.LANCZOS)
        img.save(dst, format="JPEG", quality=quality, optimize=True)
        return img.width, img.height


def load_all_cycles(cycles_dir: Path) -> list[dict]:
    cycles: list[dict] = []
    if not cycles_dir.exists():
        return cycles
    for d in sorted(cycles_dir.glob("cycle-*")):
        meta_path = d / "meta.json"
        if not meta_path.is_file():
            continue
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            data["_dir"] = d.name
            cycles.append(data)
        except Exception as exc:
            print(f"Warning: skipping corrupt {meta_path}: {exc}", file=sys.stderr)
    cycles.sort(key=lambda c: int(c.get("cycle", 0)), reverse=True)
    return cycles


def build_gallery_html(
    cycles_dir: Path,
    cycles: list[dict],
    *,
    embed_base64: bool = False,
    title: str = "Game Gauntlet — Visual Cycle Archive",
    subtitle: str = "Every cycle's matched Before / After frames (PASS, MERGED, POLISH & FAIL)",
) -> str:
    payload = []
    for c in cycles:
        c_dir = cycles_dir / c["_dir"]
        views_out = []
        for v in c.get("views", []):
            b_rel = f"{c['_dir']}/{v['beforeFile']}"
            a_rel = f"{c['_dir']}/{v['afterFile']}"
            if embed_base64:
                b_src = "data:image/jpeg;base64," + base64.b64encode((c_dir / v["beforeFile"]).read_bytes()).decode("ascii")
                a_src = "data:image/jpeg;base64," + base64.b64encode((c_dir / v["afterFile"]).read_bytes()).decode("ascii")
            else:
                b_src = b_rel
                a_src = a_rel
            views_out.append({
                "label": v.get("label", "View"),
                "before": b_src,
                "after": a_src,
                "win": v.get("win", ""),
                "caveat": v.get("caveat", ""),
            })
        media_out = []
        for md in c.get("media", []):
            b_rel = f"{c['_dir']}/{md['beforeFile']}"
            a_rel = f"{c['_dir']}/{md['afterFile']}"
            mtype = (md.get("type") or "video").lower()
            if embed_base64:
                b_path = c_dir / md["beforeFile"]
                a_path = c_dir / md["afterFile"]
                b_mime = mimetypes.guess_type(b_path.name)[0] or ("audio/wav" if mtype == "audio" else "video/webm")
                a_mime = mimetypes.guess_type(a_path.name)[0] or ("audio/wav" if mtype == "audio" else "video/webm")
                b_src = f"data:{b_mime};base64," + base64.b64encode(b_path.read_bytes()).decode("ascii")
                a_src = f"data:{a_mime};base64," + base64.b64encode(a_path.read_bytes()).decode("ascii")
            else:
                b_src = b_rel
                a_src = a_rel
            media_out.append({
                "type": mtype,
                "label": md.get("label", "Clip"),
                "before": b_src,
                "after": a_src,
                "win": md.get("win", ""),
                "caveat": md.get("caveat", ""),
            })
        payload.append({
            "cycle": c.get("cycle"),
            "title": c.get("title", f"Cycle #{c.get('cycle')}"),
            "gateMode": c.get("gateMode") or "still-views",
            "verdict": c.get("verdict", "FAIL"),
            "score": c.get("score", "?/10"),
            "winner": c.get("winner", "?"),
            "defects": c.get("defects", "NONE"),
            "releaseTag": c.get("releaseTag") or "",
            "branch": c.get("branch") or "",
            "timestamp": c.get("timestamp") or "",
            "summary": c.get("summary") or "",
            "views": views_out,
            "media": media_out,
        })

    data_json = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<meta name="robots" content="noindex, nofollow" />
<title>{safe_title}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #12101a;
    color: #e8e6f2;
    padding: 14px;
    user-select: none;
  }}
  .wrap {{ max-width: 1200px; margin: 0 auto; }}
  .header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }}
  .h-title {{ font-size: 16px; font-weight: 700; letter-spacing: -0.01em; }}
  .h-sub {{ font-size: 12px; color: #9c95b8; margin-top: 2px; }}

  .cycle-strip {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 12px;
  }}
  .cycle-pill {{
    display: flex;
    align-items: center;
    gap: 7px;
    background: #1b1827;
    border: 1px solid #2e2943;
    border-radius: 8px;
    padding: 7px 11px;
    color: #c2bcd9;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.12s ease;
  }}
  .cycle-pill:hover {{ border-color: #5b5185; color: #fff; }}
  .cycle-pill.active {{
    background: #27213e;
    border-color: #8b74ff;
    color: #fff;
  }}
  .badge {{
    font-size: 10px;
    font-weight: 700;
    padding: 2px 6px;
    border-radius: 99px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  .badge.pass_released {{ background: rgba(45, 212, 166, 0.18); color: #3ee6b8; border: 1px solid rgba(62, 230, 184, 0.4); }}
  .badge.pass_merged {{ background: rgba(96, 165, 250, 0.18); color: #7cc0ff; border: 1px solid rgba(124, 192, 255, 0.4); }}
  .badge.polish_pass {{ background: rgba(167, 139, 250, 0.2); color: #c4b5fd; border: 1px solid rgba(196, 181, 253, 0.4); }}
  .badge.fail {{ background: rgba(245, 158, 11, 0.16); color: #f6b95c; border: 1px solid rgba(246, 185, 92, 0.38); }}
  .badge.hard_fail {{ background: rgba(244, 63, 94, 0.18); color: #fb7185; border: 1px solid rgba(251, 113, 133, 0.4); }}

  .meta-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px 16px;
    align-items: center;
    background: #181523;
    border: 1px solid #2b2640;
    border-radius: 9px;
    padding: 9px 12px;
    margin-bottom: 10px;
    font-size: 12px;
  }}
  .meta-kv {{ color: #9c95b8; }}
  .meta-kv strong {{ color: #f0eef8; font-weight: 600; }}
  .meta-summary {{ flex-basis: 100%; color: #ccc7df; line-height: 1.45; margin-top: 2px; }}

  .toolbar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }}
  .tabs {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .tab {{
    background: #1d1a29;
    border: 1px solid #302b44;
    color: #b4aec9;
    font-size: 12px;
    font-weight: 600;
    padding: 6px 10px;
    border-radius: 7px;
    cursor: pointer;
  }}
  .tab:hover {{ border-color: #5b5282; color: #fff; }}
  .tab.active {{ background: #2b2442; border-color: #8b74ff; color: #fff; }}

  .modes {{
    display: flex;
    gap: 4px;
    background: #1d1a29;
    border: 1px solid #302b44;
    border-radius: 7px;
    padding: 2px;
  }}
  .mode-btn {{
    background: transparent;
    border: none;
    color: #a49eba;
    font-size: 11px;
    font-weight: 600;
    padding: 5px 9px;
    border-radius: 5px;
    cursor: pointer;
  }}
  .mode-btn.active {{ background: #352d52; color: #fff; }}

  .stage-wrap {{
    position: relative;
    width: 100%;
    border-radius: 10px;
    overflow: hidden;
    border: 1px solid #2e2942;
    background: #0b0a10;
  }}
  .compare-box {{
    position: relative;
    width: 100%;
    aspect-ratio: 16 / 9;
    overflow: hidden;
    cursor: ew-resize;
    touch-action: none;
  }}
  .compare-box img {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    pointer-events: none;
  }}
  .after-clip {{
    position: absolute;
    inset: 0;
    overflow: hidden;
    clip-path: inset(0 0 0 50%);
  }}
  .divider {{
    position: absolute;
    top: 0;
    bottom: 0;
    left: 50%;
    width: 2px;
    background: #ffffff;
    box-shadow: 0 0 10px rgba(0,0,0,0.9);
    pointer-events: none;
    transform: translateX(-1px);
  }}
  .handle {{
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    width: 34px;
    height: 34px;
    border-radius: 50%;
    background: rgba(19, 17, 28, 0.88);
    border: 2px solid #ffffff;
    color: #ffffff;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 13px;
    font-weight: 700;
    box-shadow: 0 2px 10px rgba(0,0,0,0.7);
    pointer-events: none;
  }}
  .pill {{
    position: absolute;
    top: 10px;
    padding: 4px 9px;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.03em;
    background: rgba(15, 13, 22, 0.82);
    border: 1px solid rgba(255,255,255,0.18);
    backdrop-filter: blur(4px);
    pointer-events: none;
  }}
  .pill.left {{ left: 10px; color: #f5c26b; }}
  .pill.right {{ right: 10px; color: #4de3c1; }}
  .toggle-hint {{
    position: absolute;
    bottom: 10px;
    left: 50%;
    transform: translateX(-50%);
    background: rgba(15, 13, 22, 0.84);
    border: 1px solid rgba(255,255,255,0.16);
    color: #d8d4eb;
    font-size: 11px;
    padding: 4px 10px;
    border-radius: 99px;
    pointer-events: none;
  }}
  .sbs-grid {{
    display: none;
    grid-template-columns: 1fr 1fr;
    gap: 2px;
    background: #2e2942;
  }}
  .sbs-cell {{
    position: relative;
    aspect-ratio: 16 / 9;
    overflow: hidden;
  }}
  .sbs-cell img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}

  .notes {{
    margin-top: 10px;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }}
  .note-card {{
    background: #1a1726;
    border: 1px solid #2b2640;
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 12px;
    line-height: 1.42;
  }}
  .note-title {{
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 3px;
  }}
  .note-title.win {{ color: #4de3c1; }}
  .note-title.caveat {{ color: #f5a962; }}
  .note-body {{ color: #ccc8de; }}
  .empty {{ padding: 48px 16px; text-align: center; color: #9c95b8; font-size: 13px; }}
  .media-section {{ margin-top: 12px; display: none; flex-direction: column; gap: 10px; }}
  .media-card {{ background: #181523; border: 1px solid #2b2640; border-radius: 10px; padding: 10px 12px; }}
  .media-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }}
  .media-title {{ font-size: 12.5px; font-weight: 700; color: #f0eef8; }}
  .media-sync-btn {{ background: #2b2442; border: 1px solid #8b74ff; color: #fff; font-size: 11px; font-weight: 600; padding: 4px 9px; border-radius: 6px; cursor: pointer; }}
  .media-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
  .media-col {{ background: #12101a; border: 1px solid #2e2942; border-radius: 8px; padding: 8px; }}
  .media-col-lbl {{ font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 6px; }}
  .media-col-lbl.before {{ color: #f5c26b; }}
  .media-col-lbl.after {{ color: #4de3c1; }}
  .media-col video {{ width: 100%; border-radius: 6px; display: block; background: #000; }}
  .media-col audio {{ width: 100%; display: block; }}
  .media-notes {{ margin-top: 8px; font-size: 11.5px; color: #ccc8de; line-height: 1.4; }}

  @media (max-width: 600px) {{
    body {{ padding: 10px; }}
    .notes, .sbs-grid, .media-grid {{ grid-template-columns: 1fr; }}
    .handle {{ width: 42px; height: 42px; font-size: 16px; }}
    .cycle-pill {{ font-size: 11px; padding: 6px 9px; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div>
      <div class="h-title">{safe_title}</div>
      <div class="h-sub">{safe_sub}</div>
    </div>
  </div>

  <div class="cycle-strip" id="cycleStrip"></div>
  <div class="meta-bar" id="metaBar"></div>

  <div class="toolbar">
    <div class="tabs" id="viewTabs"></div>
    <div class="modes">
      <button class="mode-btn active" data-mode="slider">Slider</button>
      <button class="mode-btn" data-mode="flip">Click Flip</button>
      <button class="mode-btn" data-mode="sbs">Side-by-Side</button>
    </div>
  </div>

  <div class="stage-wrap" id="stageWrap">
    <div class="compare-box" id="compareBox">
      <img id="imgBefore" alt="Before" />
      <div class="after-clip" id="afterClip">
        <img id="imgAfter" alt="After" />
      </div>
      <div class="divider" id="divider"></div>
      <div class="handle" id="handle">&#8644;</div>
      <div class="pill left" id="pillLeft">BEFORE</div>
      <div class="pill right" id="pillRight">AFTER</div>
      <div class="toggle-hint" id="hint">Drag horizontally to compare</div>
    </div>

    <div class="sbs-grid" id="sbsGrid">
      <div class="sbs-cell">
        <img id="sbsBefore" alt="Before" />
        <div class="pill left">BEFORE</div>
      </div>
      <div class="sbs-cell">
        <img id="sbsAfter" alt="After" />
        <div class="pill right">AFTER</div>
      </div>
    </div>
  </div>

  <div class="notes" id="notesBox">
    <div class="note-card">
      <div class="note-title win">What Improved</div>
      <div class="note-body" id="noteWin"></div>
    </div>
    <div class="note-card">
      <div class="note-title caveat">Trade-Offs &amp; Gate Notes</div>
      <div class="note-body" id="noteCaveat"></div>
    </div>
  </div>

  <div class="media-section" id="mediaSection"></div>
</div>

<script>
  const CYCLES = {data_json};
  let curCycleIdx = 0;
  let curViewIdx = 0;
  let mode = "slider";
  let pct = 50;
  let showingAfter = true;
  let dragging = false;

  const cycleStrip = document.getElementById("cycleStrip");
  const metaBar = document.getElementById("metaBar");
  const viewTabs = document.getElementById("viewTabs");
  const stageWrap = document.getElementById("stageWrap");
  const compareBox = document.getElementById("compareBox");
  const sbsGrid = document.getElementById("sbsGrid");
  const imgBefore = document.getElementById("imgBefore");
  const imgAfter = document.getElementById("imgAfter");
  const sbsBefore = document.getElementById("sbsBefore");
  const sbsAfter = document.getElementById("sbsAfter");
  const afterClip = document.getElementById("afterClip");
  const divider = document.getElementById("divider");
  const handle = document.getElementById("handle");
  const pillLeft = document.getElementById("pillLeft");
  const pillRight = document.getElementById("pillRight");
  const hint = document.getElementById("hint");
  const noteWin = document.getElementById("noteWin");
  const noteCaveat = document.getElementById("noteCaveat");
  const toolbarEl = document.querySelector(".toolbar");
  const notesBox = document.getElementById("notesBox");
  const mediaSection = document.getElementById("mediaSection");

  function esc(s) {{
    return String(s ?? "").replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;","'":"&#39;"}}[m]));
  }}

  function badgeClass(v) {{
    const k = (v || "fail").toLowerCase();
    if (k.includes("release")) return "pass_released";
    if (k.includes("merge")) return "pass_merged";
    if (k.includes("polish")) return "polish_pass";
    if (k.includes("hard")) return "hard_fail";
    return "fail";
  }}

  function badgeLabel(c) {{
    if (c.releaseTag) return `${{c.score}} · ${{c.releaseTag}}`;
    return `${{c.score}} · ${{c.verdict.replace(/_/g, " ")}}`;
  }}

  function renderCycles() {{
    cycleStrip.innerHTML = "";
    CYCLES.forEach((c, i) => {{
      const btn = document.createElement("button");
      btn.className = "cycle-pill" + (i === curCycleIdx ? " active" : "");
      btn.innerHTML = `<span>#${{esc(c.cycle)}} · ${{esc(c.title)}}</span><span class="badge ${{badgeClass(c.verdict)}}">${{esc(badgeLabel(c))}}</span>`;
      btn.onclick = () => {{ curCycleIdx = i; curViewIdx = 0; syncAll(); }};
      cycleStrip.appendChild(btn);
    }});
  }}

  function renderMeta(c) {{
    const parts = [
      `<span class="meta-kv">Verdict: <strong>${{esc(c.verdict.replace(/_/g, " "))}}</strong></span>`,
      `<span class="meta-kv">Score: <strong>${{esc(c.score)}}</strong></span>`,
      `<span class="meta-kv">Winner: <strong>${{esc(c.winner)}}</strong></span>`,
      `<span class="meta-kv">Defects: <strong>${{esc(c.defects)}}</strong></span>`,
    ];
    if (c.gateMode && c.gateMode !== "still-views") parts.push(`<span class="meta-kv">Gate: <strong>${{esc(c.gateMode)}}</strong></span>`);
    if (c.releaseTag) parts.push(`<span class="meta-kv">Release: <strong>${{esc(c.releaseTag)}}</strong></span>`);
    if (c.branch) parts.push(`<span class="meta-kv">Branch/Commit: <strong>${{esc(c.branch)}}</strong></span>`);
    if (c.summary) parts.push(`<div class="meta-summary">${{esc(c.summary)}}</div>`);
    metaBar.innerHTML = parts.join("");
  }}

  function renderViewTabs(c) {{
    viewTabs.innerHTML = "";
    c.views.forEach((v, i) => {{
      const btn = document.createElement("button");
      btn.className = "tab" + (i === curViewIdx ? " active" : "");
      btn.textContent = v.label;
      btn.onclick = () => {{ curViewIdx = i; syncView(); }};
      viewTabs.appendChild(btn);
    }});
  }}

  function setSlider(p) {{
    pct = Math.max(0, Math.min(100, p));
    afterClip.style.clipPath = `inset(0 0 0 ${{pct}}%)`;
    divider.style.left = pct + "%";
    handle.style.left = pct + "%";
  }}

  function updateFlip() {{
    const c = CYCLES[curCycleIdx];
    if (showingAfter) {{
      afterClip.style.clipPath = "inset(0 0 0 0)";
      pillLeft.style.display = "none";
      pillRight.style.display = "block";
      pillRight.textContent = `SHOWING: AFTER · Cycle #${{c.cycle}}`;
      hint.textContent = "Click image (or Space) to flip to BEFORE";
    }} else {{
      afterClip.style.clipPath = "inset(0 0 0 100%)";
      pillLeft.style.display = "block";
      pillRight.style.display = "none";
      pillLeft.textContent = `SHOWING: BEFORE · Cycle #${{c.cycle}}`;
      hint.textContent = "Click image (or Space) to flip to AFTER";
    }}
  }}

  function syncMode() {{
    const c = CYCLES[curCycleIdx];
    document.querySelectorAll(".mode-btn").forEach(b => b.classList.toggle("active", b.dataset.mode === mode));
    if (mode === "sbs") {{
      compareBox.style.display = "none";
      sbsGrid.style.display = "grid";
      return;
    }}
    compareBox.style.display = "block";
    sbsGrid.style.display = "none";
    if (mode === "slider") {{
      compareBox.style.cursor = "ew-resize";
      divider.style.display = "block";
      handle.style.display = "flex";
      pillLeft.style.display = "block";
      pillRight.style.display = "block";
      pillLeft.textContent = "BEFORE";
      pillRight.textContent = `AFTER · Cycle #${{c.cycle}}`;
      hint.textContent = "Drag horizontally to compare (Left/Right arrows switch views)";
      setSlider(pct);
    }} else {{
      compareBox.style.cursor = "pointer";
      divider.style.display = "none";
      handle.style.display = "none";
      updateFlip();
    }}
  }}

  function renderMedia(c) {{
    mediaSection.innerHTML = "";
    const items = c.media || [];
    if (!items.length) {{
      mediaSection.style.display = "none";
      return;
    }}
    mediaSection.style.display = "flex";
    items.forEach((m, idx) => {{
      const card = document.createElement("div");
      card.className = "media-card";
      const isAudio = m.type === "audio";
      const tag = isAudio ? "audio" : "video";
      const extra = isAudio ? 'controls preload="metadata"' : 'controls playsinline loop muted preload="metadata"';
      const idB = `m_b_${{c.cycle}}_${{idx}}`;
      const idA = `m_a_${{c.cycle}}_${{idx}}`;
      const noteBits = [];
      if (m.win) noteBits.push(`<strong style="color:#4de3c1">Improved:</strong> ${{esc(m.win)}}`);
      if (m.caveat) noteBits.push(`<strong style="color:#f5a962">Notes:</strong> ${{esc(m.caveat)}}`);
      card.innerHTML = `
        <div class="media-head">
          <div class="media-title">${{esc(m.label)}} (${{isAudio ? "Audio A/B" : "Motion Clip A/B"}})</div>
          ${{isAudio ? "" : `<button class="media-sync-btn" data-b="${{idB}}" data-a="${{idA}}">Play Both Synced</button>`}}
        </div>
        <div class="media-grid">
          <div class="media-col">
            <div class="media-col-lbl before">BEFORE</div>
            <${{tag}} id="${{idB}}" src="${{m.before}}" ${{extra}}></${{tag}}>
          </div>
          <div class="media-col">
            <div class="media-col-lbl after">AFTER · Cycle #${{esc(c.cycle)}}</div>
            <${{tag}} id="${{idA}}" src="${{m.after}}" ${{extra}}></${{tag}}>
          </div>
        </div>
        ${{noteBits.length ? `<div class="media-notes">${{noteBits.join(" &nbsp;&middot;&nbsp; ")}}</div>` : ""}}
      `;
      mediaSection.appendChild(card);
    }});
    mediaSection.querySelectorAll(".media-sync-btn").forEach(btn => {{
      btn.onclick = () => {{
        const vb = document.getElementById(btn.dataset.b);
        const va = document.getElementById(btn.dataset.a);
        if (!vb || !va) return;
        vb.currentTime = 0; va.currentTime = 0;
        vb.play().catch(() => {{}}); va.play().catch(() => {{}});
      }};
    }});
  }}

  function syncView() {{
    const c = CYCLES[curCycleIdx];
    const hasViews = (c.views || []).length > 0;
    toolbarEl.style.display = hasViews ? "flex" : "none";
    stageWrap.style.display = hasViews ? "block" : "none";
    notesBox.style.display = hasViews ? "grid" : "none";
    if (!hasViews) return;
    const v = c.views[curViewIdx];
    if (!v) return;
    imgBefore.src = v.before;
    imgAfter.src = v.after;
    sbsBefore.src = v.before;
    sbsAfter.src = v.after;
    noteWin.textContent = v.win || "—";
    noteCaveat.textContent = v.caveat || "—";
    renderViewTabs(c);
    syncMode();
  }}

  function syncAll() {{
    if (!CYCLES.length) {{
      stageWrap.innerHTML = '<div class="empty">No cycles recorded yet.</div>';
      return;
    }}
    const c = CYCLES[curCycleIdx];
    renderCycles();
    renderMeta(c);
    syncView();
    renderMedia(c);
  }}

  document.querySelectorAll(".mode-btn").forEach(btn => {{
    btn.onclick = () => {{ mode = btn.dataset.mode; syncMode(); }};
  }});

  function pointerToPct(clientX) {{
    const rect = compareBox.getBoundingClientRect();
    return ((clientX - rect.left) / rect.width) * 100;
  }}

  compareBox.addEventListener("pointerdown", (e) => {{
    if (mode === "flip") {{ showingAfter = !showingAfter; updateFlip(); return; }}
    dragging = true;
    compareBox.setPointerCapture(e.pointerId);
    setSlider(pointerToPct(e.clientX));
  }});
  compareBox.addEventListener("pointermove", (e) => {{
    if (!dragging || mode !== "slider") return;
    setSlider(pointerToPct(e.clientX));
  }});
  compareBox.addEventListener("pointerup", () => {{ dragging = false; }});

  window.addEventListener("keydown", (e) => {{
    const c = CYCLES[curCycleIdx];
    if (!c) return;
    if (e.key === "ArrowRight") {{ curViewIdx = (curViewIdx + 1) % c.views.length; syncView(); }}
    else if (e.key === "ArrowLeft") {{ curViewIdx = (curViewIdx - 1 + c.views.length) % c.views.length; syncView(); }}
    else if (e.key === " " && mode === "flip") {{ e.preventDefault(); showingAfter = !showingAfter; updateFlip(); }}
  }});

  syncAll();
</script>
</body>
</html>
"""


def build_cycle(
    cycles_dir: Path,
    m: dict,
    original: dict,
    *,
    max_width: int = DEFAULT_MAX_WIDTH,
    quality: int = DEFAULT_JPEG_QUALITY,
) -> None:
    cycle_num = int(m["cycle"])
    c_dir = cycles_dir / f"cycle-{cycle_num}"
    c_dir.mkdir(parents=True, exist_ok=True)
    ensure_robots_txt(cycles_dir)

    saved_views = []
    for idx, v in enumerate(m.get("views") or [], start=1):
        before_dst = c_dir / f"before_{idx}.jpg"
        after_dst = c_dir / f"after_{idx}.jpg"
        save_compressed_jpeg(Path(v["before"]), before_dst, max_width=max_width, quality=quality)
        save_compressed_jpeg(Path(v["after"]), after_dst, max_width=max_width, quality=quality)
        saved_views.append({
            "label": v.get("label", f"View {idx}"),
            "beforeFile": before_dst.name,
            "afterFile": after_dst.name,
            "win": v.get("win", ""),
            "caveat": v.get("caveat", ""),
        })

    saved_media = []
    for idx, md in enumerate(m.get("media") or [], start=1):
        mtype = (md.get("type") or "video").lower()
        b_src = Path(md["before"])
        a_src = Path(md["after"])
        if not b_src.is_file():
            raise FileNotFoundError(f"Before media file not found: {b_src}")
        if not a_src.is_file():
            raise FileNotFoundError(f"After media file not found: {a_src}")
        b_ext = b_src.suffix or (".wav" if mtype == "audio" else ".webm")
        a_ext = a_src.suffix or (".wav" if mtype == "audio" else ".webm")
        if mtype not in ("audio","video") or any(ext.lower() not in (".mp4",".webm",".wav",".mp3",".ogg",".m4a") for ext in (b_ext,a_ext)):
            raise ValueError("Unsupported media kind or extension")
        b_ext,a_ext=b_ext.lower(),a_ext.lower()
        before_dst = c_dir / f"before_{mtype}_{idx}{b_ext}"
        after_dst = c_dir / f"after_{mtype}_{idx}{a_ext}"
        shutil.copy2(b_src, before_dst)
        shutil.copy2(a_src, after_dst)
        saved_media.append({
            "type": mtype,
            "label": md.get("label", f"{mtype.title()} {idx}"),
            "beforeFile": before_dst.name,
            "afterFile": after_dst.name,
            "win": md.get("win", ""),
            "caveat": md.get("caveat", ""),
        })

    meta = {
        "cycle": cycle_num,
        "title": m["title"],
        "gateMode": m.get("gateMode") or ("audio-tap" if any(v["type"]=="audio" for v in saved_media) else "motion-clip" if saved_media else "still-views"),
        "originalVerdict": original.get("originalVerdict",original["verdict"]),
        "originalScore": original.get("originalScore",original["score"]),
        "rescuedInCycle": m.get("rescuedInCycle"),
        "verdict": m["verdict"],
        "score": m["score"],
        "winner": m.get("winner", "AFTER"),
        "defects": m.get("defects", "NONE"),
        "releaseTag": m.get("releaseTag", ""),
        "branch": m.get("branch", ""),
        "timestamp": m.get("timestamp") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": m.get("summary", ""),
        "views": saved_views,
        "media": saved_media,
    }
    (c_dir / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    single_cycle = dict(meta)
    single_cycle["_dir"] = c_dir.name
    c_html = build_gallery_html(
        cycles_dir,
        [single_cycle],
        embed_base64=False,
        title=f"Cycle #{cycle_num} — {meta['title']}",
        subtitle=f"Verdict: {meta['verdict']} · Score: {meta['score']}",
    )
    c_html = c_html.replace(f"{c_dir.name}/", "")
    (c_dir / "compare.html").write_text(c_html, encoding="utf-8")
    print(f"Recorded {c_dir} ({len(saved_views)} matched views)")


def record_manifest(cycles_dir,manifest_path,*,max_width=DEFAULT_MAX_WIDTH,quality=DEFAULT_JPEG_QUALITY,receipt_only=False):
    m=json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    n=int(m["cycle"])
    if n<1:
        raise ValueError("Cycle must be positive")
    private=cycles_dir.parent
    dest=cycles_dir/f"cycle-{n}"
    if dest.is_symlink() or dest.resolve().parent!=cycles_dir.resolve():
        raise ValueError("Unexpected cycle directory link")
    if receipt_only and "round" not in m:
        raise ValueError("--receipt-only requires round")
    if m.get("event")=="release":
        previous=json.loads((dest/"meta.json").read_text("utf-8"))
        if not m.get("releaseTag"):
            raise ValueError("Release needs releaseTag")
        preserve_original(private,dest,m)
        write_round(private,m)
        previous["releaseTag"]=m["releaseTag"]
        updated=json.dumps(previous,indent=2,ensure_ascii=False)+"\n"
        page=build_gallery_html(cycles_dir,[dict(previous,_dir=dest.name)],
            title=f"Cycle #{n} — {previous['title']}",subtitle=previous['verdict'])
        atomic_write(dest/"meta.json",updated)
        atomic_write(dest/"compare.html",page.replace(dest.name+"/",""))
        return
    if receipt_only:
        preserve_original(private,dest,m)
        print("Saved",write_round(private,m))
        return
    if not (m.get("media") or m.get("views")):
        raise ValueError("Refusing to overwrite gallery with empty evidence")
    if m.get("verdict")=="POLISH":
        raise ValueError("Use --receipt-only before retry")
    ensure_robots_txt(cycles_dir)
    with tempfile.TemporaryDirectory(prefix=".archive-",dir=private) as tmp:
        stage=Path(tmp)
        original=preserve_original(private,dest,m)
        build_cycle(stage,m,original,max_width=max_width,quality=quality)
        print("Saved",write_round(private,m))
        old=stage/"previous"
        if dest.exists():
            dest.rename(old)
        try:
            (stage/dest.name).rename(dest)
        except Exception:
            if old.exists():
                old.rename(dest)
            raise
    print("Published local cycle",dest)


def rebuild_master_index(cycles_dir: Path, *, title: str, subtitle: str) -> Path:
    ensure_robots_txt(cycles_dir)
    cycles = load_all_cycles(cycles_dir)
    index_path = cycles_dir / "index.html"
    atomic_write(index_path, build_gallery_html(cycles_dir, cycles, embed_base64=False, title=title, subtitle=subtitle))
    print(f"Rebuilt master visual gallery: {index_path} ({len(cycles)} cycles)")
    return index_path


def bundle_for_inline(cycles_dir: Path, cycle_num: int | None, out_path: Path, *, title: str, subtitle: str) -> None:
    cycles = load_all_cycles(cycles_dir)
    if cycle_num is not None:
        cycles = [c for c in cycles if int(c.get("cycle", -1)) == cycle_num]
    if not cycles:
        raise ValueError("No matching cycles")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        build_gallery_html(cycles_dir, cycles, embed_base64=True, title=title, subtitle=subtitle),
        encoding="utf-8",
    )
    print(f"Wrote embedded bundle: {out_path} ({out_path.stat().st_size:,} bytes, {len(cycles)} cycles)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Archive Game Gauntlet cycle frames and rebuild interactive Before/After gallery.")
    ap.add_argument("--private-dir", type=Path, help="Game's private ops directory (or set GAUNTLET_PRIVATE_DIR)")
    ap.add_argument("--manifest", type=Path, help="Path to cycle manifest JSON")
    ap.add_argument("--receipt-only", action="store_true", help="Save a judging round without publishing or rotating state")
    ap.add_argument("--dry-run-deploy", action="store_true", help="Verify a temporary gallery payload offline")
    ap.add_argument("--rebuild-only", action="store_true", help="Only rebuild cycles/index.html")
    ap.add_argument("--no-deploy", action="store_true", help="Skip automatic Vercel deploy")
    ap.add_argument("--deploy-only", action="store_true", help="Only deploy cycles/ to Vercel")
    ap.add_argument("--bundle-all", type=Path, help="Write self-contained base64 HTML of all cycles")
    ap.add_argument("--bundle-cycle", type=int, help="Cycle number to bundle (with --out)")
    ap.add_argument("--out", type=Path, help="Output path for --bundle-cycle")
    ap.add_argument("--title", type=str, help="Override gallery title")
    ap.add_argument("--subtitle", type=str, help="Override gallery subtitle")
    ap.add_argument("--max-width", type=int, default=DEFAULT_MAX_WIDTH, help="Max compressed JPEG width (default 1600)")
    ap.add_argument("--quality", type=int, default=DEFAULT_JPEG_QUALITY, help="JPEG quality 1-95 (default 88)")
    args = ap.parse_args()

    private_dir = resolve_private_dir(args.private_dir)
    cycles_dir = private_dir / "cycles"
    title, subtitle = load_game_branding(private_dir, args.title, args.subtitle)

    config = private_dir / "gauntlet.json"
    if config.exists() and json.loads(config.read_text("utf-8-sig")).get("releaseMode") == "merge-only":
        args.no_deploy = True
    should_deploy = False
    if args.receipt_only and not args.manifest:
        ap.error("--receipt-only requires --manifest")
    if args.dry_run_deploy and (args.manifest or args.rebuild_only):
        ap.error("Dry-run operates on the existing gallery only")
    if args.manifest:
        record_manifest(cycles_dir, args.manifest, max_width=args.max_width, quality=args.quality, receipt_only=args.receipt_only)
        if args.receipt_only:
            return
        rebuild_master_index(cycles_dir, title=title, subtitle=subtitle)
        # Auto-rotate hot STATE.md / LESSONS.md into archive/ so Turn-0 context never bloats
        brief_script = Path(__file__).resolve().parent / "cycle_brief.py"
        if brief_script.is_file():
            try:
                from cycle_brief import rotate_memory
                for act in rotate_memory(private_dir):
                    print(f"[auto-rotate] {act}")
            except Exception as exc:
                print(f"Warning: auto-rotate skipped ({exc})", file=sys.stderr)
        should_deploy = not args.no_deploy
    elif args.rebuild_only:
        rebuild_master_index(cycles_dir, title=title, subtitle=subtitle)
        should_deploy = not args.no_deploy
    elif args.deploy_only:
        should_deploy = True

    if args.dry_run_deploy or (should_deploy and not args.no_deploy):
        deploy(cycles_dir, build_gallery_html, title, subtitle, args.dry_run_deploy)

    if args.bundle_all:
        bundle_for_inline(cycles_dir, None, args.bundle_all, title=title, subtitle=subtitle)
    if args.bundle_cycle is not None and args.out:
        bundle_for_inline(cycles_dir, args.bundle_cycle, args.out, title=title, subtitle=subtitle)


if __name__ == "__main__":
    main()
