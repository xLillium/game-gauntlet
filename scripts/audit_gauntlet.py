#!/usr/bin/env python3
"""
Forensic morning audit for any Game Gauntlet project.

Reads:
  1. <private-dir>/cycles/cycle-*/meta.json (ground-truth cycle outcomes & timestamps)
  2. Codex sessions in BOTH ~/.codex/archived_sessions/ AND ~/.codex/sessions/**/*.jsonl
     (tokens, compactions, API-equivalent cost, and exact rate_limits quota rhythm)
  3. Antigravity usage cache (~/.t3/userdata/usage-antigravity-cache-v1.json)
     using min(ts)/max(ts) per conversation
  4. Optional target git repo hygiene (git status, worktrees, salvage/* branches)

Outputs a concise terminal summary plus optional --out-json and standalone dark-mode --out-html report.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Default API-equivalent pricing ($ per 1M tokens: uncached_in, cached_in, out)
DEFAULT_PRICING = {
    "builder": (8.0, 0.40, 40.0),   # GPT-6.3 Astra estimate
    "director": (3.0, 0.15, 15.0),  # Gemini 4 Neon estimate
}


def parse_ts(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def calc_cost(u: int, c: int, o: int, rates: tuple[float, float, float]) -> float:
    return (u * rates[0] + c * rates[1] + o * rates[2]) / 1e6


def load_cycles(private_dir: Path) -> list[dict]:
    cycles_dir = private_dir / "cycles"
    rows = []
    if not cycles_dir.exists():
        return rows
    for d in sorted(cycles_dir.glob("cycle-*")):
        mp = d / "meta.json"
        if not mp.is_file():
            continue
        try:
            m = json.loads(mp.read_text(encoding="utf-8"))
            m["_dir"] = d.name
            m["_mtime"] = datetime.fromtimestamp(mp.stat().st_mtime, tz=timezone.utc)
            m["_ts"] = parse_ts(m.get("timestamp")) or m["_mtime"]
            rows.append(m)
        except Exception as exc:
            print(f"Warning: skipping {mp}: {exc}", file=sys.stderr)
    rows.sort(key=lambda r: int(r.get("cycle", 0)))
    return rows


def scan_codex_sessions(
    codex_home: Path,
    start_utc: datetime,
    match_tokens: list[str],
    rates: tuple[float, float, float],
) -> tuple[list[dict], list[dict]]:
    files: set[Path] = set()
    arch = codex_home / "archived_sessions"
    if arch.is_dir():
        files.update(arch.glob("*.jsonl"))
    sess = codex_home / "sessions"
    if sess.is_dir():
        files.update(sess.rglob("*.jsonl"))

    sessions_out: list[dict] = []
    quota_points: list[dict] = []

    tokens_lower = [t.lower() for t in match_tokens if t]

    for fp in sorted(files):
        try:
            mtime = datetime.fromtimestamp(fp.stat().st_mtime, tz=timezone.utc)
            if mtime < start_utc - timedelta(hours=2):
                continue
        except OSError:
            continue

        first_ts: datetime | None = None
        last_ts: datetime | None = None
        cwd = ""
        prompt = ""
        calls = uncached = cached = out_tok = reas_tok = peak = cmp_n = 0
        prev_tot = None
        ctx_seq: list[int] = []
        file_quota: list[dict] = []

        try:
            with fp.open("r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        ev = json.loads(line)
                    except Exception:
                        continue
                    ts = parse_ts(ev.get("timestamp"))
                    if ts:
                        if first_ts is None or ts < first_ts:
                            first_ts = ts
                        if last_ts is None or ts > last_ts:
                            last_ts = ts
                    et = ev.get("type")
                    pl = ev.get("payload") or {}
                    if et == "session_meta":
                        cwd = pl.get("cwd", cwd) or cwd
                    elif et == "turn_context" and not cwd and pl.get("cwd"):
                        cwd = pl["cwd"]
                    elif et == "response_item" and not prompt and pl.get("role") == "user":
                        for c in pl.get("content", []):
                            t = c.get("text", "") if isinstance(c, dict) else ""
                            if t and "AGENTS.md" not in t[:100] and "<environment_context>" not in t[:60] and "<permissions" not in t[:60]:
                                prompt = t[:200]
                                break
                    elif et == "event_msg":
                        ptype = pl.get("type")
                        if ptype == "context_compacted":
                            cmp_n += 1
                        elif ptype == "token_count":
                            rl = pl.get("rate_limits")
                            if rl and ts and ts >= start_utc:
                                prim = rl.get("primary") or {}
                                sec = rl.get("secondary") or {}
                                file_quota.append({
                                    "ts": ts.isoformat(),
                                    "primary_pct": prim.get("used_percent"),
                                    "primary_win_min": prim.get("window_minutes"),
                                    "secondary_pct": sec.get("used_percent"),
                                    "secondary_win_min": sec.get("window_minutes"),
                                })
                            info = pl.get("info")
                            if not info:
                                continue
                            tot = info.get("total_token_usage")
                            lu = info.get("last_token_usage")
                            if not tot or not lu:
                                continue
                            sig = (
                                tot.get("input_tokens", 0),
                                tot.get("cached_input_tokens", 0),
                                tot.get("output_tokens", 0),
                            )
                            if sig == prev_tot:
                                continue
                            prev_tot = sig
                            calls += 1
                            inp = int(lu.get("input_tokens", 0))
                            cin = int(lu.get("cached_input_tokens", 0))
                            uncached += max(0, inp - cin)
                            cached += cin
                            out_tok += int(lu.get("output_tokens", 0))
                            reas_tok += int(lu.get("reasoning_output_tokens", 0))
                            ctx_seq.append(inp)
                            peak = max(peak, inp)
        except OSError:
            continue

        if not first_ts or not last_ts or last_ts < start_utc or calls == 0:
            continue

        hay = f"{cwd} {prompt}".lower()
        if tokens_lower and not any(tok in hay for tok in tokens_lower):
            continue
        # Only attribute T3-delegated Gauntlet sessions (exclude unrelated manual threads in same repo)
        is_delegated = "[t3 code: the agent in t3 thread" in prompt.lower() or "gauntlet" in prompt.lower() or "stage 4b" in prompt.lower()
        if not is_delegated:
            continue

        cmp_n = max(cmp_n, sum(1 for i in range(1, len(ctx_seq)) if ctx_seq[i] < ctx_seq[i - 1] * 0.6))
        dur_m = max(0.0, (last_ts - first_ts).total_seconds() / 60.0)
        role = "Stage4b" if (calls <= 20 and dur_m < 6.0) else "Builder"
        sessions_out.append({
            "file": fp.name,
            "start": first_ts,
            "end": last_ts,
            "dur_m": dur_m,
            "role": role,
            "calls": calls,
            "u": uncached,
            "c": cached,
            "o": out_tok,
            "r": reas_tok,
            "peak": peak,
            "cmp": cmp_n,
            "cost": calc_cost(uncached, cached, out_tok, rates),
        })
        quota_points.extend(file_quota)

    quota_points.sort(key=lambda q: q["ts"])
    return sessions_out, quota_points


def scan_antigravity_cache(
    cache_path: Path,
    start_utc: datetime,
    exclude_ids: set[str],
    rates: tuple[float, float, float],
    match_tokens: list[str] | None = None,
) -> list[dict]:
    if not cache_path.is_file():
        return []
    try:
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        return []
    start_ms = int(start_utc.timestamp() * 1000)
    tokens_lower = [t.lower() for t in (match_tokens or []) if t]
    out: list[dict] = []
    for dbp, entry in (raw.get("databases") or {}).items():
        cid = Path(dbp).stem
        if cid in exclude_ids:
            continue
        rows = entry.get("c") or []
        if not rows:
            continue
        ts_vals = [r[0] for r in rows if isinstance(r, list) and len(r) >= 7]
        if not ts_vals:
            continue
        ts0_ms, ts1_ms = min(ts_vals), max(ts_vals)
        if ts0_ms < start_ms:
            continue
        # Filter by project slug in transcript when available so unrelated projects are never overcounted
        if tokens_lower:
            tp = Path(dbp).parent.parent / "brain" / cid / ".system_generated" / "logs" / "transcript.jsonl"
            if tp.is_file():
                try:
                    head = tp.read_text(encoding="utf-8", errors="replace")[:12000].lower()
                    if not any(tok in head for tok in tokens_lower) and "gauntlet" not in head and "blind judge" not in head:
                        continue
                except OSError:
                    pass
        ts0 = datetime.fromtimestamp(ts0_ms / 1000.0, tz=timezone.utc)
        ts1 = datetime.fromtimestamp(ts1_ms / 1000.0, tz=timezone.utc)
        u = sum(int(r[3]) for r in rows if len(r) >= 7)
        c = sum(int(r[4]) for r in rows if len(r) >= 7)
        o = sum(int(r[6]) for r in rows if len(r) >= 7)
        peak = max((int(r[3]) + int(r[4]) for r in rows if len(r) >= 7), default=0)
        dur_m = max(0.0, (ts1 - ts0).total_seconds() / 60.0)
        role = "Judge" if (len(rows) <= 30 and dur_m < 8.0) else "Director"
        out.append({
            "id": cid[:8],
            "start": ts0,
            "end": ts1,
            "dur_m": dur_m,
            "role": role,
            "calls": len(rows),
            "u": u,
            "c": c,
            "o": o,
            "peak": peak,
            "cost": calc_cost(u, c, o, rates),
        })
    out.sort(key=lambda x: x["start"])
    return out


def check_repo_hygiene(repo_path: Path | None) -> dict:
    info = {"checked": False, "dirtyFiles": [], "worktrees": [], "salvageBranches": []}
    if not repo_path or not (repo_path / ".git").exists():
        return info
    info["checked"] = True
    st = subprocess.run(["git", "-C", str(repo_path), "status", "--short"], capture_output=True, text=True)
    if st.returncode == 0:
        info["dirtyFiles"] = [ln for ln in st.stdout.splitlines() if ln.strip()]
    wt = subprocess.run(["git", "-C", str(repo_path), "worktree", "list"], capture_output=True, text=True)
    if wt.returncode == 0:
        info["worktrees"] = [ln.strip() for ln in wt.stdout.splitlines() if ln.strip()]
    sb = subprocess.run(
        ["git", "-C", str(repo_path), "branch", "--list", "salvage/*"],
        capture_output=True,
        text=True,
    )
    if sb.returncode == 0:
        info["salvageBranches"] = [ln.strip().lstrip("* ") for ln in sb.stdout.splitlines() if ln.strip()]
    return info


def build_html_report(summary: dict) -> str:
    cycles = summary["cycles"]
    agg = summary["aggregate"]
    hyg = summary["hygiene"]
    max_cost = max((c["total_cost"] for c in cycles), default=1.0) or 1.0

    rows_html = []
    for c in cycles:
        w_cx = (c["cx_b_cost"] / max_cost) * 100
        w_4b = (c["cx_4b_cost"] / max_cost) * 100
        w_ng = (c["ag_dir_cost"] / max_cost) * 100
        w_jd = (c["ag_j_cost"] / max_cost) * 100
        v_low = (c["verdict"] or "").lower()
        if "release" in v_low:
            bcls = "b-pass"
        elif "merge" in v_low:
            bcls = "b-merge"
        elif "polish" in v_low:
            bcls = "b-pol"
        else:
            bcls = "b-fail"
        btxt = f"{c['releaseTag']} · {c['score']}" if c.get("releaseTag") else f"{c['verdict']} · {c['score']}"
        rows_html.append(
            f"""<div class="c-row">
              <div class="c-lbl"><strong>#{c['cycle']}</strong> <span>{html.escape(c['title'][:34])}</span></div>
              <div class="c-bar-wrap"><div class="c-bar">
                <div class="seg s-astra" style="width:{w_cx:.1f}%"></div>
                <div class="seg s-4b" style="width:{w_4b:.1f}%"></div>
                <div class="seg s-neon" style="width:{w_ng:.1f}%"></div>
                <div class="seg s-judge" style="width:{w_jd:.1f}%"></div>
              </div></div>
              <div class="c-meta">
                <span class="c-cost">${c['total_cost']:.2f}</span>
                <span class="c-dur">{c['build_m']:.0f}m</span>
                <span class="badge {bcls}">{html.escape(btxt)}</span>
              </div>
            </div>"""
        )

    q_sub = "No rate_limits telemetry in window"
    if agg.get("quotaDeltaPct") is not None and agg.get("quotaEndPct") is not None:
        win_lbl = f"{round(agg['quotaWindowMin'] / 1440)}d" if agg.get("quotaWindowMin") else "window"
        reset_note = " (incl. window reset)" if (agg.get("quotaStartPct") is not None and agg["quotaEndPct"] < agg["quotaStartPct"]) else ""
        q_sub = f"+{agg['quotaDeltaPct']:.1f}% consumed · now {agg['quotaEndPct']:.1f}% of {win_lbl}{reset_note}"

    hyg_lines = []
    if hyg["checked"]:
        dirty_cnt = len(hyg["dirtyFiles"])
        wt_state = "clean" if dirty_cnt == 0 else f"{dirty_cnt} dirty file(s)"
        hyg_lines.append(f"Working tree: {wt_state}")
        hyg_lines.append(f"Worktrees: {len(hyg['worktrees'])}")
        hyg_lines.append(f"Salvage branches: {len(hyg['salvageBranches'])}")
    else:
        hyg_lines.append("Repo hygiene not checked (pass --repo-dir)")

    title = html.escape(f"{summary['gameName']} — Gauntlet Forensic Audit")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #12101a; color: #e8e6f2; padding: 16px; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; }}
  h1 {{ font-size: 18px; margin-bottom: 4px; }}
  .sub {{ font-size: 12px; color: #9c95b8; margin-bottom: 14px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 12px; }}
  .kpi {{ background: #1a1726; border: 1px solid #2e2944; border-radius: 10px; padding: 10px 12px; }}
  .kpi-lbl {{ font-size: 10px; text-transform: uppercase; letter-spacing: 0.06em; color: #9c95b8; margin-bottom: 4px; }}
  .kpi-val {{ font-size: 20px; font-weight: 800; color: #fff; }}
  .kpi-sub {{ font-size: 11px; color: #4de3c1; margin-top: 4px; }}
  .card {{ background: #181524; border: 1px solid #2c2742; border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; }}
  .card-title {{ font-size: 13px; font-weight: 700; margin-bottom: 8px; }}
  .c-row {{ display: grid; grid-template-columns: 210px 1fr 195px; align-items: center; gap: 8px; padding: 5px 0; border-bottom: 1px solid rgba(255,255,255,0.05); }}
  .c-row:last-child {{ border-bottom: none; }}
  .c-lbl {{ font-size: 11.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .c-bar-wrap {{ background: #262138; height: 11px; border-radius: 5px; overflow: hidden; }}
  .c-bar {{ display: flex; height: 100%; width: 100%; }}
  .seg {{ height: 100%; }}
  .s-astra {{ background: #36d7b7; }}
  .s-4b {{ background: #60a5fa; }}
  .s-neon {{ background: #9b7dff; }}
  .s-judge {{ background: #f472b6; }}
  .c-meta {{ display: flex; align-items: center; justify-content: flex-end; gap: 6px; font-size: 11px; }}
  .c-cost {{ font-weight: 700; width: 48px; text-align: right; }}
  .c-dur {{ color: #9c95b8; width: 32px; text-align: right; }}
  .badge {{ font-size: 9.5px; font-weight: 700; padding: 2px 6px; border-radius: 4px; min-width: 96px; text-align: center; }}
  .b-pass {{ background: rgba(54,215,183,0.16); color: #4de3c1; border: 1px solid rgba(77,227,193,0.35); }}
  .b-pol {{ background: rgba(155,125,255,0.18); color: #c4b5fd; border: 1px solid rgba(196,181,253,0.38); }}
  .b-merge {{ background: rgba(96,165,250,0.18); color: #7cc0ff; border: 1px solid rgba(124,192,255,0.38); }}
  .b-fail {{ background: rgba(245,158,11,0.18); color: #f6b95c; border: 1px solid rgba(246,185,92,0.38); }}
  .legend {{ display: flex; gap: 12px; flex-wrap: wrap; margin-top: 8px; font-size: 10.5px; color: #a9a2c4; }}
  .dot {{ width: 9px; height: 9px; border-radius: 2px; display: inline-block; margin-right: 4px; }}
  .hyg {{ font-size: 12px; color: #ccc8de; display: flex; gap: 18px; flex-wrap: wrap; }}
  @media (max-width: 700px) {{ .kpis {{ grid-template-columns: repeat(2, 1fr); }} .c-row {{ grid-template-columns: 140px 1fr 150px; }} }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{title}</h1>
  <div class="sub">Generated {html.escape(summary['generatedAt'])} · Window since {html.escape(summary['sinceUtc'])}</div>
  <div class="kpis">
    <div class="kpi">
      <div class="kpi-lbl">Cycles / Passes</div>
      <div class="kpi-val">{agg['passedCycles']} / {agg['totalCycles']}</div>
      <div class="kpi-sub">{agg['releasedCycles']} releases · {agg['failedCycles']} rejected</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">Builder API-Equiv Spend</div>
      <div class="kpi-val">${agg['codexCost']:.2f}</div>
      <div class="kpi-sub">{agg['codexCalls']} calls · {agg['codexCachedM']:.1f}M cached · {agg['codexCompactions']} cmp</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">Director + Judge Spend</div>
      <div class="kpi-val">${agg['agyCost']:.2f}</div>
      <div class="kpi-sub">Combined: ${agg['totalCost']:.2f} (${agg['avgCycleCost']:.2f}/cycle)</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">Codex Quota Rhythm</div>
      <div class="kpi-val">{agg['quotaDeltaPct'] if agg['quotaDeltaPct'] is not None else 'N/A'}{'%' if agg['quotaDeltaPct'] is not None else ''}</div>
      <div class="kpi-sub">{html.escape(q_sub)}</div>
    </div>
  </div>
  <div class="card">
    <div class="card-title">Per-Cycle Breakdown</div>
    {''.join(rows_html) if rows_html else '<div style="color:#9c95b8;font-size:12px;">No archived cycles found.</div>'}
    <div class="legend">
      <span><i class="dot s-astra"></i>Builder</span>
      <span><i class="dot s-4b"></i>Stage 4b Packager</span>
      <span><i class="dot s-neon"></i>Director</span>
      <span><i class="dot s-judge"></i>Blind Judge</span>
    </div>
  </div>
  <div class="card">
    <div class="card-title">Repository &amp; Worktree Hygiene</div>
    <div class="hyg">{''.join(f'<span>{html.escape(x)}</span>' for x in hyg_lines)}</div>
  </div>
</div>
</body>
</html>
"""


def main() -> None:
    ap = argparse.ArgumentParser(description="Forensic telemetry and hygiene audit for a Game Gauntlet project.")
    ap.add_argument("--private-dir", type=Path, help="Game's private ops directory (or set GAUNTLET_PRIVATE_DIR)")
    ap.add_argument("--repo-dir", type=Path, help="Optional game repo path (auto-detected from gauntlet.json)")
    ap.add_argument("--repo-slug", type=str, help="Substring filter for Codex sessions (auto-detected from gauntlet.json or dir name)")
    ap.add_argument("--since", type=str, help="ISO UTC start timestamp (default: earliest archived cycle - 1h)")
    ap.add_argument("--codex-home", type=Path, default=Path.home() / ".codex")
    ap.add_argument("--agy-cache", type=Path, default=Path.home() / ".t3" / "userdata" / "usage-antigravity-cache-v1.json")
    ap.add_argument("--exclude-conv-id", action="append", default=[], help="Antigravity conversation UUID to exclude")
    ap.add_argument("--out-json", type=Path, help="Write structured audit JSON")
    ap.add_argument("--out-html", type=Path, help="Write standalone dark-mode HTML dashboard")
    args = ap.parse_args()

    raw_dir = args.private_dir or (Path(os.environ["GAUNTLET_PRIVATE_DIR"]) if os.environ.get("GAUNTLET_PRIVATE_DIR") else None)
    if not raw_dir:
        raise SystemExit("Error: --private-dir is required (or set GAUNTLET_PRIVATE_DIR).")
    private_dir = raw_dir.expanduser().resolve()

    cfg = {}
    cfg_path = private_dir / "gauntlet.json"
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    slug = args.repo_slug or cfg.get("slug") or private_dir.name
    game_name = cfg.get("gameName") or slug
    repo_dir = args.repo_dir or (Path(cfg["repoPath"]) if cfg.get("repoPath") else None)

    cycles = load_cycles(private_dir)
    if args.since:
        start_utc = parse_ts(args.since)
        if not start_utc:
            raise SystemExit(f"Invalid --since timestamp: {args.since}")
    elif cycles:
        start_utc = min(c["_ts"] for c in cycles) - timedelta(hours=1)
    else:
        start_utc = datetime.now(timezone.utc) - timedelta(hours=24)

    match_tokens = [slug]
    if game_name and game_name.lower() != slug.lower():
        match_tokens.append(game_name)

    cx_sessions, quota_points = scan_codex_sessions(
        args.codex_home.expanduser(), start_utc, match_tokens, DEFAULT_PRICING["builder"]
    )
    ag_sessions = scan_antigravity_cache(
        args.agy_cache.expanduser(), start_utc, set(args.exclude_conv_id), DEFAULT_PRICING["director"], match_tokens
    )

    # Attribute sessions to cycles with strict non-overlapping deduplication
    cycle_rows = []
    used_cx: set[str] = set()
    used_ag: set[str] = set()
    prev_end = start_utc.timestamp()
    for idx, c in enumerate(cycles):
        end_ts = c["_ts"].timestamp() + 10
        win_start = prev_end
        prev_end = end_ts
        cxb = [x for x in cx_sessions if x["file"] not in used_cx and win_start <= x["start"].timestamp() < end_ts and x["role"] == "Builder"]
        cx4 = [x for x in cx_sessions if x["file"] not in used_cx and win_start <= x["start"].timestamp() < end_ts + 240 and x["role"] == "Stage4b"]
        agd = [x for x in ag_sessions if x["id"] not in used_ag and win_start <= x["start"].timestamp() < end_ts and x["role"] == "Director"]
        agj = [x for x in ag_sessions if x["id"] not in used_ag and win_start <= x["start"].timestamp() < end_ts and x["role"] == "Judge"]
        for x in cxb + cx4:
            used_cx.add(x["file"])
        for x in agd + agj:
            used_ag.add(x["id"])
        cx_b_cost = sum(x["cost"] for x in cxb)
        cx_4b_cost = sum(x["cost"] for x in cx4)
        ag_dir_cost = sum(x["cost"] for x in agd)
        ag_j_cost = sum(x["cost"] for x in agj)
        cycle_rows.append({
            "cycle": int(c.get("cycle", idx + 1)),
            "title": c.get("title", f"Cycle #{idx + 1}"),
            "verdict": c.get("verdict", "UNKNOWN"),
            "score": c.get("score", "?/10"),
            "releaseTag": c.get("releaseTag") or "",
            "timestamp": c["_ts"].isoformat(),
            "build_m": round(sum(x["dur_m"] for x in cxb), 1),
            "cx_calls": sum(x["calls"] for x in cxb + cx4),
            "cx_cached_m": round(sum(x["c"] for x in cxb + cx4) / 1e6, 2),
            "cx_cmp": sum(x["cmp"] for x in cxb),
            "cx_b_cost": round(cx_b_cost, 2),
            "cx_4b_cost": round(cx_4b_cost, 2),
            "ag_dir_cost": round(ag_dir_cost, 2),
            "ag_j_cost": round(ag_j_cost, 2),
            "total_cost": round(cx_b_cost + cx_4b_cost + ag_dir_cost + ag_j_cost, 2),
        })

    # Reconciled totals strictly over attributed, deduplicated sessions
    attr_cx = [x for x in cx_sessions if x["file"] in used_cx]
    attr_ag = [x for x in ag_sessions if x["id"] in used_ag]
    tot_cx_cost = round(sum(x["cost"] for x in attr_cx), 2)
    tot_ag_cost = round(sum(x["cost"] for x in attr_ag), 2)
    tot_cost = round(tot_cx_cost + tot_ag_cost, 2)
    passed = sum(1 for r in cycle_rows if "pass" in r["verdict"].lower())
    released = sum(1 for r in cycle_rows if r["releaseTag"] or "release" in r["verdict"].lower())
    failed = len(cycle_rows) - passed

    prim_pts = [q for q in quota_points if q.get("primary_pct") is not None]
    q_start = prim_pts[0]["primary_pct"] if prim_pts else None
    q_end = prim_pts[-1]["primary_pct"] if prim_pts else None
    q_win = prim_pts[-1]["primary_win_min"] if prim_pts else None
    q_delta = None
    if prim_pts:
        # Accumulate positive increments so weekly/rolling window resets never yield negative deltas
        consumed = 0.0
        for i in range(1, len(prim_pts)):
            diff = float(prim_pts[i]["primary_pct"]) - float(prim_pts[i - 1]["primary_pct"])
            if diff > 0:
                consumed += diff
        q_delta = round(consumed, 2)

    hygiene = check_repo_hygiene(repo_dir)
    summary = {
        "gameName": game_name,
        "slug": slug,
        "privateDir": str(private_dir),
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sinceUtc": start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "aggregate": {
            "totalCycles": len(cycle_rows),
            "passedCycles": passed,
            "releasedCycles": released,
            "failedCycles": failed,
            "codexSessions": len(cx_sessions),
            "codexCalls": sum(x["calls"] for x in cx_sessions),
            "codexCachedM": round(sum(x["c"] for x in cx_sessions) / 1e6, 2),
            "codexCompactions": sum(x["cmp"] for x in cx_sessions),
            "codexCost": tot_cx_cost,
            "agySessions": len(ag_sessions),
            "agyCost": tot_ag_cost,
            "totalCost": tot_cost,
            "avgCycleCost": round(tot_cost / len(cycle_rows), 2) if cycle_rows else 0.0,
            "quotaStartPct": q_start,
            "quotaEndPct": q_end,
            "quotaDeltaPct": q_delta,
            "quotaWindowMin": q_win,
        },
        "hygiene": hygiene,
        "cycles": cycle_rows,
    }

    print(f"\n=== {game_name} — Game Gauntlet Forensic Audit ===")
    print(f"Window since: {summary['sinceUtc']} | Cycles: {len(cycle_rows)} ({passed} pass, {released} released, {failed} failed)")
    print(
        f"Codex: {summary['aggregate']['codexSessions']} sessions, {summary['aggregate']['codexCalls']} calls, "
        f"{summary['aggregate']['codexCachedM']:.2f}M cached, {summary['aggregate']['codexCompactions']} compactions, "
        f"${tot_cx_cost:.2f} API-equiv"
    )
    print(f"Antigravity: {summary['aggregate']['agySessions']} sessions, ${tot_ag_cost:.2f} API-equiv | Combined: ${tot_cost:.2f}")
    if q_delta is not None:
        print(f"Codex Quota Rhythm: {q_start:.1f}% -> {q_end:.1f}% (+{q_delta:.1f}% over {q_win} min window)")
    if hygiene["checked"]:
        print(
            f"Repo Hygiene: {len(hygiene['dirtyFiles'])} dirty files | "
            f"{len(hygiene['worktrees'])} worktrees | {len(hygiene['salvageBranches'])} salvage branches"
        )
    if cycle_rows:
        print("\nPer-Cycle Summary:")
        for r in cycle_rows:
            tag = f" ({r['releaseTag']})" if r["releaseTag"] else ""
            print(
                f"  C#{r['cycle']:>2} | {r['verdict']:<13} {r['score']:<5}{tag:<10} | "
                f"Build {r['build_m']:4.1f}m | Codex ${r['cx_b_cost'] + r['cx_4b_cost']:5.2f} "
                f"({r['cx_cmp']} cmp) | Agy ${r['ag_dir_cost'] + r['ag_j_cost']:5.2f} | "
                f"Tot ${r['total_cost']:5.2f} | {r['title'][:42]}"
            )

    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nWrote JSON audit: {args.out_json}")
    if args.out_html:
        args.out_html.parent.mkdir(parents=True, exist_ok=True)
        args.out_html.write_text(build_html_report(summary), encoding="utf-8")
        print(f"Wrote HTML dashboard: {args.out_html}")


if __name__ == "__main__":
    main()
