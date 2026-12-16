#!/usr/bin/env python3
"""Deterministic Stage 4b Release Showcase Builder.

Replaces the Stage 4b LLM delegate with a zero-token, ~2-second script that:
  1. Converts BEFORE/AFTER PNGs to WebP (`view<k>-before.webp` / `view<k>-after.webp`)
     and creates `hero.jpg` in `<repo>/public/releases/<tag>/`.
  2. Generates the interactive drag-slider `<repo>/public/releases/<tag>/compare.html`.
  3. Generates `<repo>/docs/releases/<tag>/README.md` from Director-provided JSON.
  4. Runs a strict private-ops leak sanitizer over every generated file.
  5. Optionally bumps `package.json` & `package-lock.json` cleanly to `<tag>`.

Usage:
  python build_release_showcase.py --repo C:/Users/OG/.t3/projects/cdlm-driver --spec qa/tmp/gauntlet/release_spec.json
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

LEAK_PATTERNS = [
    re.compile(r"\.t3[/\\]private", re.I),
    re.compile(r"\b(?:STEER|STATE|LESSONS|AGENTS)\.md\b"),
    re.compile(r"gauntlet-prompt\.md", re.I),
    re.compile(r"craft-roadmap\.md", re.I),
    re.compile(r"STOP_GAUNTLET"),
    re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+", re.I),
    re.compile(r"/(?:Users|home)/[^/\s]+/"),
    re.compile(r"record_cycle_archive\.py|prepare_blind_judge\.py|build_release_showcase\.py|perf_soak\.mjs|monkey_fuzz\.mjs", re.I),
]


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def esc_md_cell(s: str) -> str:
    return str(s).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def check_leaks(text: str, label: str, extra_slugs: list[str] | None = None) -> list[str]:
    patterns = list(LEAK_PATTERNS)
    for slug in (extra_slugs or []):
        if slug:
            patterns.append(re.compile(re.escape(f"{slug}-private"), re.I))
    hits = []
    for pat in patterns:
        m = pat.search(text)
        if m:
            hits.append(f"{label}: matched forbidden pattern `{m.group(0)}`")
    return hits


def convert_webp(src: Path, dst: Path, quality: int = 86) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as img:
        img.convert("RGB").save(dst, format="WEBP", quality=quality, method=6)


def make_hero_jpg(src: Path, dst: Path, quality: int = 88) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as img:
        rgb = img.convert("RGB")
        if rgb.width > 1600:
            ratio = 1600 / rgb.width
            rgb = rgb.resize((1600, round(rgb.height * ratio)), Image.Resampling.LANCZOS)
        rgb.save(dst, format="JPEG", quality=quality, optimize=True, progressive=True)


def render_compare_html(spec: dict) -> str:
    tag = spec["tag"]
    prev_tag = spec["prevTag"]
    title = spec["title"]
    project_name = spec["projectName"]
    badge = spec.get("renderBadge", "WebGPU High · Native 1080p")
    gh_repo = spec["githubRepo"]
    views = spec["views"]
    hero_idx = int(spec.get("heroIndex", 0))
    if not (0 <= hero_idx < len(views)):
        hero_idx = 0

    nav_btns = []
    img_tags = []
    drive_links = []
    for i, v in enumerate(views):
        active = i == hero_idx
        pressed = "true" if active else "false"
        hidden_attr = "" if active else " hidden"
        cap = v.get("caption", "")
        lbl = v.get("label", f"{i + 1} · View {i + 1}")
        nav_btns.append(f'<button aria-pressed="{pressed}" data-caption="{esc(cap)}">{esc(lbl)}</button>')
        alt_b = v.get("altBefore", f"{lbl} · {prev_tag}")
        alt_a = v.get("altAfter", f"{lbl} · {tag}")
        img_tags.append(f'<img src="view{i + 1}-before.webp" alt="{esc(alt_b)}" class="left" draggable="false"{hidden_attr}>')
        img_tags.append(f'<img src="view{i + 1}-after.webp" alt="{esc(alt_a)}" class="right" draggable="false"{hidden_attr}>')
        d_url = v.get("drivePath")
        d_lbl = v.get("driveLabel", f"Open {lbl}")
        if not d_url:
            drive_links.append('<span class="drive" hidden></span>')
            continue
        drive_links.append(f'<a class="drive" href="{esc(d_url)}"{hidden_attr}>{esc(d_lbl)}</a>')

    init_caption = views[hero_idx].get("caption", "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(project_name)} · {esc(tag)} · {esc(title)}</title><style>
:root{{--font-sans:system-ui,sans-serif;--foreground:#f8f2e7;--primary:#f4dbae;--primary-foreground:#16232a;--muted-foreground:#afc3c4;--border:#526269;--ring:#fac874;--radius:8px}}html{{background:#101d23;padding:clamp(12px,3vw,48px) 2vw}}body{{max-width:min(1500px,139vh);margin-inline:auto!important}}h1{{font-size:clamp(22px,3vw,32px);font-weight:550;margin:0 0 .45em;letter-spacing:-.03em}}p{{color:#afc3c4;line-height:1.55}}a{{color:#f4dbae}}

*{{box-sizing:border-box}}body{{margin:0;font:14px var(--font-sans);color:var(--foreground)}}nav,footer{{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:0 0 9px}}button{{background:transparent;color:inherit;padding:7px 10px;border:1px solid var(--border);border-radius:8px;cursor:pointer;font:550 13px var(--font-sans)}}button[aria-pressed=true]{{color:var(--primary-foreground);background:var(--primary);border-color:var(--primary)}}button:hover{{border-color:var(--primary)}}:focus-visible{{outline:2px solid var(--ring)}}
figure{{margin:0;position:relative;overflow:hidden;border-radius:var(--radius);aspect-ratio:16/9;--p:50%}}img{{position:absolute;inset:0;width:100%;height:auto}}img.right{{clip-path:inset(0 0 0 var(--p))}}figure b{{position:absolute;bottom:10px;left:10px;font-size:12px;letter-spacing:.04em;border-radius:6px;color:white;background:#091822cb;padding:5px 10px}}figure b:last-of-type{{left:auto;right:10px}}
#line{{position:absolute;left:var(--p);inset-block:0;width:2px;background:#fff;box-shadow:0 0 5px #0008;transform:translateX(-1px)}}#line i{{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font-style:normal;color:#162227;background:#fff;border-radius:30px;box-shadow:0 1px 5px #0003;padding:4px 7px;font-size:17px}}
input{{width:100%;margin:11px 0;accent-color:var(--primary);cursor:ew-resize}}
footer{{justify-content:space-between;font-size:12px;color:var(--muted-foreground)}}small{{font-size:12px;margin-left:auto;color:var(--muted-foreground)}}@media(max-width:500px){{small{{display:none}}button{{font-size:12px;padding:5px 8px}}figure b{{font-size:11px}}}}
</style></head><body><h1>{esc(project_name)} &nbsp;·&nbsp; {esc(tag)} &nbsp;·&nbsp; {esc(title)}</h1>
<p>Drag across the frame or use the arrow keys on the slider. Both builds use the same camera and light. Check the fine details as the divider passes over them.</p>
<nav aria-label="View">
{chr(10).join(nav_btns)}
<small>{esc(badge)}</small></nav>
<figure>
{chr(10).join(img_tags)}
<b>{esc(prev_tag)}</b><b>{esc(tag)}</b><span id="line"><i>↔</i></span></figure>
<input type="range" min="0" max="100" value="50" step="0.1" aria-label="Percentage of the frame showing {esc(prev_tag)} on the left">
<footer><button id="a">Before · {esc(prev_tag)}</button><button id="split">Split view</button><button id="b">After · {esc(tag)}</button></footer>
<p id="caption" aria-live="polite">{esc(init_caption)}</p>
<p>{chr(10).join(drive_links)}
 &nbsp; · &nbsp; <a href="https://github.com/{esc(gh_repo)}/releases/tag/{esc(tag)}">Release notes</a></p>
<script>
const q=s=>document.querySelector(s),buttons=[...document.querySelectorAll('nav button')],images=[...document.images],bar=q('input'),pane=q('figure')
const drives=document.querySelectorAll('.drive')
buttons.forEach((b,j)=>b.onclick=()=>{{
  drives.forEach((link,i)=>link.hidden=i!==j)
  q('#caption').textContent=b.dataset.caption
  buttons.forEach((x,i)=>x.setAttribute('aria-pressed',j===i))
  images.forEach((x,i)=>x.hidden=Math.floor(i/2)!==j)
}})
function move(p){{bar.value=p;p=+bar.value;pane.style.setProperty('--p',p+'%');q('#line').hidden=p<1||p>99;q('figure b').hidden=p<22;q('figure b:last-of-type').hidden=p>78}}
move(+bar.value)
bar.oninput=()=>move(+bar.value)
q('#a').onclick=()=>move(100);q('#b').onclick=()=>move(0);q('#split').onclick=()=>move(50)
pane.style.touchAction='pan-y';pane.style.cursor='ew-resize'
function slide(e){{const r=pane.getBoundingClientRect();move(Math.min(100,Math.max(0,100*(e.clientX-r.left)/r.width)))}}
pane.onpointerdown=e=>{{e.preventDefault();pane.setPointerCapture(e.pointerId);slide(e)}};pane.onpointermove=e=>{{if(pane.hasPointerCapture(e.pointerId))slide(e)}}
</script></body></html>
"""


def render_readme_md(spec: dict, diff_shortstat: str) -> str:
    tag = spec["tag"]
    prev_tag = spec["prevTag"]
    title = spec["title"]
    base_url = spec["baseUrl"].rstrip("/")
    gh_repo = spec["githubRepo"]
    views = spec["views"]
    compare_url = f"{base_url}/releases/{tag}/compare.html"
    hero_url = f"{base_url}/releases/{tag}/hero.jpg"
    if not base_url:
        compare_url = f"https://github.com/{gh_repo}/tree/{tag}/public/releases/{tag}"
        hero_url = f"https://raw.githubusercontent.com/{gh_repo}/{tag}/public/releases/{tag}/hero.jpg"

    action_links = []
    for v in views[:2]:
        d_path = v.get("drivePath")
        if not d_path or not base_url:
            continue
        d_lbl = v.get("driveLabel", f"Open {v.get('label', 'View')}")
        action_links.append(f"[{d_lbl}]({base_url}{d_path})")
    action_links.append(f"[Matched views]({compare_url})")

    hero_alt = spec.get("heroAlt", f"{title} ({tag})")
    guide = spec.get("guide", "")
    table_title = spec.get("tableTitle", "### What changed")
    table_cols = spec.get("tableColumns", ["What looked artificial", "Technique", "Visible & FPS impact"])
    rows = spec.get("tableRows", [])

    lines = [
        f"# {tag} · {title}",
        "",
        " · ".join(action_links),
        "",
        f"[![{hero_alt}]({hero_url})]({compare_url})",
        "",
    ]
    if guide:
        lines.extend([guide, ""])

    if rows:
        lines.extend([
            table_title,
            "",
            "| " + " | ".join(esc_md_cell(c) for c in table_cols) + " |",
            "|" + "|".join(["---"] * len(table_cols)) + "|",
        ])
        for row in rows:
            lines.append("| " + " | ".join(esc_md_cell(c) for c in row) + " |")
        lines.append("")

    for extra in spec.get("extraSections", []):
        heading = extra.get("heading", "").strip()
        body = extra.get("body", "").strip()
        if heading:
            lines.extend([heading, ""])
        if body:
            lines.extend([body, ""])

    verdict_note = spec.get("verificationSummary", "").strip()
    if verdict_note:
        lines.extend([verdict_note, ""])

    tradeoffs = spec.get("tradeoffs", [])
    if tradeoffs:
        lines.extend(["### Trade-offs and next steps", ""])
        for t in tradeoffs:
            lines.append(f"* {t}")
        lines.append("")

    diff_line = f"[Source changes · {prev_tag}...{tag}](https://github.com/{gh_repo}/compare/{prev_tag}...{tag})"
    if diff_shortstat:
        diff_line += f" · {diff_shortstat}"
    lines.append(diff_line)
    return "\n".join(lines).rstrip() + "\n"


def bump_package_version(repo: Path, tag: str) -> None:
    ver = tag.lstrip("v")
    for fn in ["package.json", "package-lock.json"]:
        p = repo / fn
        if not p.is_file():
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        data["version"] = ver
        if fn == "package-lock.json" and isinstance(data.get("packages"), dict) and "" in data["packages"]:
            data["packages"][""]["version"] = ver
        p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="Deterministic Stage 4b Release Showcase Builder")
    ap.add_argument("--repo", required=True, help="Path to public game repo")
    ap.add_argument("--spec", required=True, help="Path to release_spec.json")
    ap.add_argument("--config", default="", help="Optional gauntlet.json supplying projectName/githubRepo/baseUrl/slug defaults")
    ap.add_argument("--bump-version", action="store_true", help="Bump package.json and package-lock.json to spec.tag")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    cfg = {}
    if args.config and Path(args.config).is_file():
        cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    # Fill project metadata from --config if omitted from spec, then enforce required fields
    if not spec.get("projectName") and cfg.get("gameName"):
        spec["projectName"] = cfg["gameName"]
    if not spec.get("githubRepo") and cfg.get("githubRepo"):
        spec["githubRepo"] = cfg["githubRepo"]
    spec["baseUrl"] = (spec.get("baseUrl") or spec.get("liveUrl") or cfg.get("liveUrl") or cfg.get("baseUrl") or "")
    if cfg.get("primaryRenderer"):
        spec.setdefault("renderBadge", cfg["primaryRenderer"])
    required = ["projectName", "githubRepo"]
    if cfg.get("releaseMode") != "github-only":
        required.append("baseUrl")
    missing = [k for k in required if not spec.get(k)]
    if missing:
        print(f"ERROR: missing required release metadata {missing} (supply in release_spec.json or --config gauntlet.json)", file=sys.stderr)
        return 2
    slugs = [cfg.get("slug", ""), repo.name]
    tag = spec["tag"]
    prev_tag = spec["prevTag"]
    views = spec.get("views") or []
    if not views:
        print("ERROR: spec.views must contain at least 1 view", file=sys.stderr)
        return 2

    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", tag):
        print("ERROR: invalid tag", file=sys.stderr)
        return 2
    rel_pub = repo / "public" / "releases" / tag
    rel_doc = repo / "docs" / "releases" / tag
    # Compute git shortstat from prevTag..HEAD if prevTag exists
    diff_shortstat = spec.get("diffShortstat", "")
    if not diff_shortstat:
        res = subprocess.run(
            ["git", "-C", str(repo), "diff", "--shortstat", f"{prev_tag}..HEAD"],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0 and res.stdout.strip():
            diff_shortstat = res.stdout.strip()

    cmp_html = render_compare_html(spec)
    readme_md = render_readme_md(spec, diff_shortstat)

    leaks = check_leaks(cmp_html, "compare.html", slugs) + check_leaks(readme_md, "README.md", slugs)
    if leaks:
        print("ERROR: Private-ops path leak detected in release showcase:", file=sys.stderr)
        for h in leaks:
            print("  -", h, file=sys.stderr)
        return 4

    rel_pub.mkdir(parents=True, exist_ok=True)
    rel_doc.mkdir(parents=True, exist_ok=True)

    hero_idx = int(spec.get("heroIndex", 0))
    if not (0 <= hero_idx < len(views)):
        hero_idx = 0

    for i, v in enumerate(views):
        b_src, a_src = Path(v["before"]).resolve(), Path(v["after"]).resolve()
        if not b_src.is_file() or not a_src.is_file():
            print(f"ERROR: missing view image {b_src} / {a_src}", file=sys.stderr)
            return 2
        convert_webp(b_src, rel_pub / f"view{i + 1}-before.webp")
        convert_webp(a_src, rel_pub / f"view{i + 1}-after.webp")
        if i == hero_idx:
            make_hero_jpg(a_src, rel_pub / "hero.jpg")

    (rel_pub / "compare.html").write_text(cmp_html, encoding="utf-8")
    (rel_doc / "README.md").write_text(readme_md, encoding="utf-8")

    if args.bump_version or spec.get("bumpPackageJson"):
        bump_package_version(repo, tag)

    print(json.dumps({
        "status": "OK",
        "tag": tag,
        "compareHtml": str(rel_pub / "compare.html"),
        "heroJpg": str(rel_pub / "hero.jpg"),
        "readmeMd": str(rel_doc / "README.md"),
        "viewsConverted": len(views),
        "privateLeakCheck": "PASS",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
