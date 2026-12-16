#!/usr/bin/env python3
"""
Bootstrap a reusable Game Gauntlet private ops workspace for any game repository.

Creates <private-dir> with:
  - gauntlet.json
  - gauntlet-prompt.md
  - AGENTS.md
  - STATE.md
  - LESSONS.md
  - craft-roadmap.md (from selected preset, all checkboxes unchecked)
  - cycles/robots.txt
  - .gitignore

Also appends private-file exclusions to <repo>/.git/info/exclude (when <repo> is a git repo)
and verifies zero unresolved {{...}} template placeholders remain.
"""

from __future__ import annotations

import argparse
from gallery_payload import IGNORE
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
RESOURCES_DIR = SKILL_ROOT / "resources"
ROADMAPS_DIR = RESOURCES_DIR / "roadmaps"

EXCLUDE_START = "# >>> game-gauntlet private exclusions >>>"
EXCLUDE_END = "# <<< game-gauntlet private exclusions <<<"
EXCLUDE_LINES = [
    "qa/tmp/gauntlet/",
    "qa/tmp/scout/",
    "STOP_GAUNTLET",
    "gauntlet-prompt.md",
    "craft-roadmap.md",
    "LESSONS.md",
    "STEER.md",
]

PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")


def slugify(value: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return s or "game"


def render_template(template_path: Path, variables: dict[str, str]) -> str:
    text = template_path.read_text(encoding="utf-8")
    for k, v in variables.items():
        text = text.replace("{{" + k + "}}", str(v))
    leftovers = sorted(set(PLACEHOLDER_RE.findall(text)))
    if leftovers:
        raise ValueError(f"Unresolved template placeholders in {template_path.name}: {leftovers}")
    return text


def build_release_instructions(cfg: dict) -> str:
    mode = cfg["releaseMode"]
    branch = cfg["defaultBranch"]
    merge = (f"1. Merge the reviewed SHA cleanly into `{branch}`. Verify `{cfg['testCmd']}` and "
             f"`{cfg['buildCmd']}`. Record the result in private state and roadmap.")
    if mode == "merge-only":
        return merge + "\n2. Keep the merge local. Skip packaging, publishing, remote pushes and gallery deployment."
    showcase = SKILL_ROOT / "scripts" / "build_release_showcase.py"
    config = Path(cfg["privateDir"]) / "gauntlet.json"
    lines = [merge,
        f'2. Prepare a private release spec with `tag`, `prevTag`, `title`, matched `views`, guide, verification and trade-offs. Run `python "{showcase}" --repo "{cfg["repoPath"]}" --config "{config}" --spec "<private-spec.json>"`. Add `--bump-version` only for npm projects. Inspect the output for private data.',
        f'3. Commit only reviewed public files, rebuild, complete release verification, then push `origin {branch}`.']
    if mode == "vercel+github":
        lines.append('4. Run `vercel build --prod --yes` and `vercel deploy --prebuilt --prod --yes`. Verify the home and comparison URLs.')
    lines.append('Publish `gh release create <tag> --title "<tag> · <title>" --notes-file docs/releases/<tag>/README.md`. Verify the release, then append the private release event and reset the merge counter.')
    return "\n".join(lines)


def update_git_exclude(repo_path: Path) -> bool:
    git_dir = repo_path / ".git"
    if git_dir.is_file():
        # Worktree or submodule .git pointer
        raw = git_dir.read_text(encoding="utf-8").strip()
        if raw.startswith("gitdir:"):
            git_dir = (repo_path / raw.split(":", 1)[1].strip()).resolve()
    if not git_dir.is_dir():
        return False
    info_dir = git_dir / "info"
    info_dir.mkdir(parents=True, exist_ok=True)
    exclude_path = info_dir / "exclude"
    existing = exclude_path.read_text(encoding="utf-8") if exclude_path.exists() else ""
    block = "\n".join([EXCLUDE_START, *EXCLUDE_LINES, EXCLUDE_END]) + "\n"
    if EXCLUDE_START in existing and EXCLUDE_END in existing:
        pattern = re.compile(re.escape(EXCLUDE_START) + r".*?" + re.escape(EXCLUDE_END) + r"\n?", re.DOTALL)
        updated = pattern.sub(block, existing)
    else:
        sep = "" if (not existing or existing.endswith("\n")) else "\n"
        updated = existing + sep + "\n" + block
    exclude_path.write_text(updated, encoding="utf-8")
    return True


def load_roadmap_text(preset_or_path: str, game_name: str, slug: str) -> str:
    candidate = Path(preset_or_path)
    if candidate.is_file():
        raw = candidate.read_text(encoding="utf-8")
    else:
        name = preset_or_path if preset_or_path.endswith(".md") else f"{preset_or_path}.md"
        preset_file = ROADMAPS_DIR / name
        if not preset_file.is_file():
            avail = [p.stem for p in sorted(ROADMAPS_DIR.glob("*.md"))]
            raise SystemExit(f"Unknown roadmap preset '{preset_or_path}'. Available: {', '.join(avail)}")
        raw = preset_file.read_text(encoding="utf-8")
    # Guarantee every checkbox starts unchecked
    raw = re.sub(r"(?m)^(\s*-\s*)\[[xX~]\]", r"\1[ ]", raw)
    raw = raw.replace("{{GAME_NAME}}", game_name).replace("{{SLUG}}", slug)
    return raw


def build_config(args: argparse.Namespace) -> dict:
    cfg: dict = {}
    if args.config:
        cfg = json.loads(args.config.read_text(encoding="utf-8"))

    def pick(key: str, cli_val, default):
        if cli_val is not None:
            return cli_val
        if key in cfg and cfg[key] is not None:
            return cfg[key]
        return default

    repo_path = Path(pick("repoPath", args.repo, ".")).expanduser().resolve()
    default_slug = slugify(repo_path.name)
    slug = slugify(pick("slug", args.slug, default_slug))
    game_name = pick("gameName", args.name, slug.replace("-", " ").title())
    private_dir = Path(
        pick("privateDir", args.private_dir, str(Path.home() / ".t3" / "private" / slug))
    ).expanduser().resolve()

    capture_cmd = pick(
        "captureCmd",
        args.capture_cmd,
        "# Replace with deterministic 1:1 shot capture command writing before_1..3.png / after_1..3.png",
    )

    forbidden = pick("forbiddenPaths", args.forbidden_paths, ["qa/**"])
    if isinstance(forbidden, str):
        forbidden = [p.strip() for p in forbidden.split(",") if p.strip()]
    else:
        forbidden = list(forbidden)

    # Auto-protect any explicit capture script referenced in captureCmd (e.g. scripts/capture-gauntlet.mjs)
    if isinstance(capture_cmd, str) and not capture_cmd.lstrip().startswith("#"):
        m_script = re.search(r"(?:^|\s)([A-Za-z0-9_./-]+\.(?:mjs|cjs|js|ts|py|gd|ps1|sh))(?:\s|$)", capture_cmd)
        if m_script:
            script_rel = m_script.group(1).replace("\\", "/")
            if script_rel not in forbidden and not any(
                f.endswith("/**") and script_rel.startswith(f[:-2]) for f in forbidden
            ):
                forbidden.append(script_rel)

    hard_bans = pick(
        "hardBans",
        args.hard_bans,
        [
            "NO new ad-hoc QA scripts inside forbiddenPaths",
            "NO invisible sub-millisecond micro-tweaks that cannot be verified in live frames",
            "NO edits to frozen/fallback render backends outside primaryRenderer",
        ],
    )
    if isinstance(hard_bans, str):
        hard_bans = [b.strip() for b in hard_bans.split(";") if b.strip()]

    url = pick("liveUrl", args.live_url, "") or cfg.get("baseUrl", "")
    return {
        "schemaVersion": 2,
        "baseUrl": url,
        "verifyFastCmd": pick("verifyFastCmd", args.verify_fast_cmd, ""),
        "perfQuickCmd": pick("perfQuickCmd", args.perf_quick_cmd, ""),
        "perfFullCmd": pick("perfFullCmd", args.perf_full_cmd, ""),
        "fuzzerCmd": pick("fuzzerCmd", args.fuzzer_cmd, cfg.get("fuzzCmd", "")),
        "featureMapPath": pick("featureMapPath", args.feature_map_path, "feature-map.json"),
        "scoutViews": int(pick("scoutViews", args.scout_views, 6)),
        "scoutReads": int(pick("scoutReads", args.scout_reads, 10)),
        "sweepViews": int(pick("sweepViews", args.sweep_views, 4)),
        "maxCyclesPerRun": int(pick("maxCyclesPerRun", args.max_cycles_per_run, 0)),
        "judgeKeyPath": str(private_dir / "tmp" / "cycle-<N>-round-<R>-group-<G>.key.json"),
        "slug": slug,
        "gameName": game_name,
        "repoPath": str(repo_path),
        "privateDir": str(private_dir),
        "defaultBranch": pick("defaultBranch", args.default_branch, "main"),
        "t3ProjectId": pick("t3ProjectId", args.project_id, "<SET_T3_PROJECT_ID>"),
        "githubRepo": pick("githubRepo", args.github_repo, ""),
        "liveUrl": url,
        "roadmapPreset": pick("roadmapPreset", args.roadmap_preset, "3d-aaa-graphics"),
        "releaseMode": pick("releaseMode", args.release_mode, "github-only"),
        "releaseEveryNMerges": int(pick("releaseEveryNMerges", args.release_every, 2)),
        "polishSweepEveryNCycles": int(pick("polishSweepEveryNCycles", args.polish_sweep_every, 5)),
        "captureMode": pick("captureMode", args.capture_mode, "still-views"),
        "primaryRenderer": pick("primaryRenderer", args.renderer, "WebGPU"),
        "performanceBudget": pick("performanceBudget", args.perf_budget, "1920x1080 @ 60 fps (< 16.67 ms/frame)"),
        "theBar": pick(
            "theBar",
            args.bar,
            f"Build {game_name} to unapologetic modern AAA studio visual, lighting, material, and game-feel craft — never settle for flat prototype placeholders or half-measures. Every cycle must produce an unmistakable player-visible leap.",
        ),
        "scopeMission": pick(
            "scopeMission",
            args.scope_mission,
            f"Deliver ONE immediately player-visible visual, world, or game-feel upgrade to {game_name} per cycle, backed by exact craft techniques from craft-roadmap.md.",
        ),
        "testCmd": pick("testCmd", args.test_cmd, "npm test"),
        "buildCmd": pick("buildCmd", args.build_cmd, "npm run build"),
        "devUrl": pick("devUrl", args.dev_url, "http://127.0.0.1:5189/"),
        "previewUrl": pick("previewUrl", args.preview_url, "http://127.0.0.1:4191/"),
        "captureCmd": capture_cmd,
        "captureTmpDir": pick("captureTmpDir", args.capture_tmp_dir, "qa/tmp/gauntlet"),
        "forbiddenPaths": forbidden,
        "hardBans": hard_bans,
        "directorProvider": pick("directorProvider", args.director_provider, "antigravity"),
        "directorModel": pick("directorModel", args.director_model, "gemini-4-neon"),
        "directorThoughtLevel": pick("directorThoughtLevel", args.director_thought, "high"),
        "builderProvider": pick("builderProvider", args.builder_provider, "codex"),
        "builderModel": pick("builderModel", args.builder_model, "gpt-6.3-astra"),
        "builderEffort": pick("builderEffort", args.builder_effort, "high"),
        "builderTier": pick("builderTier", args.builder_tier, "default"),
        "builderCapMinutes": int(pick("builderCapMinutes", args.builder_cap, 45)),
        "polishCapMinutes": int(pick("polishCapMinutes", args.polish_cap, 8)),
        "maxConsecutiveFailures": int(pick("maxConsecutiveFailures", args.max_failures, 3)),
        "skillRoot": str(SKILL_ROOT),
        "createdAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Bootstrap a Game Gauntlet private ops directory for any game repo.")
    ap.add_argument("--config", type=Path, help="Optional starter JSON config file")
    ap.add_argument("--slug", type=str)
    ap.add_argument("--name", type=str)
    ap.add_argument("--repo", type=str, help="Absolute path to target game git repo")
    ap.add_argument("--private-dir", type=str, help="Target private ops dir (default ~/.t3/private/<slug>)")
    ap.add_argument("--default-branch", type=str)
    ap.add_argument("--project-id", type=str, help="T3 Code project UUID for Stage 5 baton handoff")
    ap.add_argument("--github-repo", type=str, help="e.g. owner/game-repo")
    ap.add_argument("--live-url", type=str, help="e.g. https://my-game.vercel.app")
    ap.add_argument("--roadmap-preset", type=str, help="3d-aaa-graphics | 2d-stylized-craft | gameplay-feel-world | path/to/file.md")
    ap.add_argument("--release-mode", choices=["vercel+github", "github-only", "merge-only"])
    ap.add_argument("--release-every", type=int)
    ap.add_argument("--polish-sweep-every", type=int)
    ap.add_argument("--capture-mode", choices=["still-views", "action-strip"])
    ap.add_argument("--renderer", type=str)
    ap.add_argument("--perf-budget", type=str)
    ap.add_argument("--bar", type=str)
    ap.add_argument("--scope-mission", type=str)
    ap.add_argument("--test-cmd", type=str)
    ap.add_argument("--build-cmd", type=str)
    ap.add_argument("--verify-fast-cmd")
    ap.add_argument("--perf-quick-cmd")
    ap.add_argument("--perf-full-cmd")
    ap.add_argument("--fuzzer-cmd", "--fuzz-cmd")
    ap.add_argument("--feature-map-path")
    ap.add_argument("--scout-views", type=int)
    ap.add_argument("--scout-reads", type=int)
    ap.add_argument("--sweep-views", type=int)
    ap.add_argument("--max-cycles-per-run", type=int)
    ap.add_argument("--dev-url", type=str)
    ap.add_argument("--preview-url", type=str)
    ap.add_argument("--capture-cmd", type=str)
    ap.add_argument("--capture-tmp-dir", type=str)
    ap.add_argument("--forbidden-paths", type=str, help="Comma-separated glob paths builder must not touch")
    ap.add_argument("--hard-bans", type=str, help="Semicolon-separated hard bans")
    ap.add_argument("--director-provider", type=str)
    ap.add_argument("--director-model", type=str)
    ap.add_argument("--director-thought", type=str)
    ap.add_argument("--builder-provider", type=str)
    ap.add_argument("--builder-model", type=str)
    ap.add_argument("--builder-effort", type=str)
    ap.add_argument("--builder-tier", type=str)
    ap.add_argument("--builder-cap", type=int)
    ap.add_argument("--polish-cap", type=int)
    ap.add_argument("--packager-provider", help=argparse.SUPPRESS)
    ap.add_argument("--packager-model", help=argparse.SUPPRESS)
    ap.add_argument("--packager-effort", help=argparse.SUPPRESS)
    ap.add_argument("--max-failures", type=int)
    ap.add_argument("--force", action="store_true", help="Overwrite existing private ops files")
    ap.add_argument("--create-private-repo", action="store_true", help="Git init private dir and push private GitHub repo <owner>/<slug>-private")
    ap.add_argument("--github-owner", type=str, help="GitHub owner for --create-private-repo (auto-detected via gh if omitted)")
    ap.add_argument("--vercel-gallery", action="store_true", help="Link cycles/ to a Vercel project <slug>-cycles-gallery")
    args = ap.parse_args()

    cfg = build_config(args)
    private_dir = Path(cfg["privateDir"])
    repo_path = Path(cfg["repoPath"])
    cycles_dir = private_dir / "cycles"
    if private_dir.is_relative_to(repo_path) or repo_path.is_relative_to(private_dir):
        ap.error("Public and private directories must be separate")
    if not (4 <= cfg["scoutViews"] <= 6 and 1 <= cfg["scoutReads"] <= 10
            and 1 <= cfg["sweepViews"] <= 4 and cfg["maxCyclesPerRun"] >= 0):
        ap.error("Invalid scouting, sweep or run budget")
    if cfg["releaseMode"] not in ("github-only", "vercel+github", "merge-only"):
        ap.error("Unknown release mode")
    if cfg["releaseMode"] == "merge-only" and (args.vercel_gallery or args.create_private_repo):
        ap.error("Local merge-only mode cannot publish")

    if private_dir.exists() and (private_dir / "gauntlet.json").exists() and not args.force:
        raise SystemExit(f"Error: {private_dir / 'gauntlet.json'} already exists. Pass --force to overwrite.")

    private_dir.mkdir(parents=True, exist_ok=True)
    cycles_dir.mkdir(parents=True, exist_ok=True)

    archive_script = str((SKILL_ROOT / "scripts" / "record_cycle_archive.py").resolve())
    audit_script = str((SKILL_ROOT / "scripts" / "audit_gauntlet.py").resolve())

    variables = {
        "SCRIPTS_DIR": str(SKILL_ROOT / "scripts"),
        "HOOKS": "\n".join(f"- {k} = `{cfg[k] or 'disabled'}`" for k in
                           ("verifyFastCmd","perfQuickCmd","perfFullCmd","fuzzerCmd","featureMapPath")),
        "SCOUT_VIEWS": str(cfg["scoutViews"]),
        "SCOUT_READS": str(cfg["scoutReads"]),
        "SWEEP_VIEWS": str(cfg["sweepViews"]),
        "DEPLOY_FLAG": " --no-deploy" if cfg["releaseMode"] == "merge-only" else "",
        "MERGE_PUSH": "Keep all changes local." if cfg["releaseMode"] == "merge-only" else "Push the verified branch to origin.",
        "RUN_CAP": str(cfg["maxCyclesPerRun"]),
        "JUDGE_KEY": cfg["judgeKeyPath"],
        "SLUG": cfg["slug"],
        "GAME_NAME": cfg["gameName"],
        "REPO_PATH": cfg["repoPath"],
        "PRIVATE_DIR": cfg["privateDir"],
        "PRIVATE_DIR_ESCAPED": cfg["privateDir"].replace("\\", "\\\\"),
        "DEFAULT_BRANCH": cfg["defaultBranch"],
        "T3_PROJECT_ID": cfg["t3ProjectId"],
        "GITHUB_REPO": cfg["githubRepo"] or "(local)",
        "LIVE_URL": cfg["liveUrl"] or "(not configured)",
        "RELEASE_MODE": cfg["releaseMode"],
        "RELEASE_EVERY_N_MERGES": str(cfg["releaseEveryNMerges"]),
        "POLISH_SWEEP_EVERY_N": str(cfg["polishSweepEveryNCycles"]),
        "CAPTURE_MODE": cfg["captureMode"],
        "PRIMARY_RENDERER": cfg["primaryRenderer"],
        "PERFORMANCE_BUDGET": cfg["performanceBudget"],
        "THE_BAR": cfg["theBar"],
        "SCOPE_MISSION": cfg["scopeMission"],
        "TEST_CMD": cfg["testCmd"],
        "BUILD_CMD": cfg["buildCmd"],
        "DEV_URL": cfg["devUrl"],
        "PREVIEW_URL": cfg["previewUrl"],
        "CAPTURE_CMD": cfg["captureCmd"],
        "CAPTURE_TMP_DIR": cfg["captureTmpDir"],
        "FORBIDDEN_PATHS": ", ".join(f"`{p}`" for p in cfg["forbiddenPaths"]),
        "HARD_BANS_BULLETS": "\n".join(f"     - {b}" for b in cfg["hardBans"]),
        "DIRECTOR_PROVIDER": cfg["directorProvider"],
        "DIRECTOR_MODEL": cfg["directorModel"],
        "DIRECTOR_THOUGHT_LEVEL": cfg["directorThoughtLevel"],
        "BUILDER_PROVIDER": cfg["builderProvider"],
        "BUILDER_MODEL": cfg["builderModel"],
        "BUILDER_EFFORT": cfg["builderEffort"],
        "BUILDER_TIER": cfg["builderTier"],
        "BUILDER_CAP_MIN": str(cfg["builderCapMinutes"]),
        "POLISH_CAP_MIN": str(cfg["polishCapMinutes"]),
        "MAX_CONSECUTIVE_FAILURES": str(cfg["maxConsecutiveFailures"]),
        "ARCHIVE_SCRIPT": archive_script,
        "AUDIT_SCRIPT": audit_script,
        "RELEASE_BRANCH_A_STEPS": build_release_instructions(cfg),
        "CREATED_AT": cfg["createdAt"],
    }

    (private_dir / "gauntlet.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    outputs = {
        "gauntlet-prompt.md": render_template(RESOURCES_DIR / "gauntlet-prompt.template.md", variables),
        "AGENTS.md": render_template(RESOURCES_DIR / "AGENTS.template.md", variables),
        "STATE.md": render_template(RESOURCES_DIR / "STATE.template.md", variables),
        "LESSONS.md": render_template(RESOURCES_DIR / "LESSONS.template.md", variables),
        "STEER.md": render_template(RESOURCES_DIR / "STEER.template.md", variables),
        "craft-roadmap.md": load_roadmap_text(cfg["roadmapPreset"], cfg["gameName"], cfg["slug"]),
    }

    for rel_name, content in outputs.items():
        leftovers = sorted(set(PLACEHOLDER_RE.findall(content)))
        if leftovers:
            raise SystemExit(f"Validation failed: unresolved placeholders in {rel_name}: {leftovers}")
        (private_dir / rel_name).write_text(content, encoding="utf-8")

    (cycles_dir / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (cycles_dir / ".vercelignore").write_text(IGNORE, encoding="utf-8")
    (private_dir / "tmp").mkdir(exist_ok=True)
    (private_dir / ".gitignore").write_text(
        ".vercel/\n.env.local\ntmp/\n*.key.json\n_active_judge_key.json\n__pycache__/\n*.tmp\nSTOP_GAUNTLET\n",
        encoding="utf-8",
    )

    excluded = update_git_exclude(repo_path)

    print(f"Bootstrapped Game Gauntlet for '{cfg['gameName']}' ({cfg['slug']})")
    print(f"  Private ops dir:  {private_dir}")
    print(f"  Target game repo: {repo_path} (git exclude updated: {excluded})")
    print(f"  Roadmap preset:   {cfg['roadmapPreset']}")
    print(f"  Release mode:     {cfg['releaseMode']} (every {cfg['releaseEveryNMerges']} merges)")
    print(f"  Capture mode:     {cfg['captureMode']} ({cfg['primaryRenderer']})")

    if args.vercel_gallery:
        proj_name = f"{cfg['slug']}-cycles-gallery"
        print(f"Linking {cycles_dir} to Vercel project '{proj_name}'...")
        res = subprocess.run(
            f"vercel link --yes --project {proj_name}",
            cwd=str(cycles_dir),
            shell=True,
            capture_output=True,
            text=True,
        )
        env_local = cycles_dir / ".env.local"
        if env_local.exists():
            env_local.unlink()
        if res.returncode != 0:
            print(f"Warning: vercel link failed: {res.stderr.strip()}", file=sys.stderr)
        else:
            print(f"Linked Vercel gallery: {proj_name}")

    if args.create_private_repo:
        if not (private_dir / ".git").exists():
            subprocess.run(["git", "-C", str(private_dir), "init", "-b", "main"], check=True)
        subprocess.run(["git", "-C", str(private_dir), "add", "-A"], check=True)
        subprocess.run(
            ["git", "-C", str(private_dir), "commit", "-m", f"Bootstrap {cfg['slug']} Game Gauntlet private ops"],
            check=True,
        )
        owner = args.github_owner
        if not owner:
            who = subprocess.run(["gh", "api", "user", "-q", ".login"], capture_output=True, text=True)
            owner = who.stdout.strip() if who.returncode == 0 else ""
        repo_spec = f"{owner}/{cfg['slug']}-private" if owner else f"{cfg['slug']}-private"
        subprocess.run(
            ["gh", "repo", "create", repo_spec, "--private", "--source", str(private_dir), "--remote", "origin", "--push"],
            check=True,
        )
        print(f"Published private ops repo: {repo_spec}")


if __name__ == "__main__":
    main()
