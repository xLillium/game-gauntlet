#!/usr/bin/env python3
"""Stage 0 Turn-0 Cycle Brief & Automatic Hot/Cold Memory Rotator.

Replaces reading 200+ KB of historical Markdown on Turn 0 with a deterministic
~35-line digest covering:
  - Kill switch (`STOP_GAUNTLET`) & git cleanliness
  - Counters (`release`, `mergesSinceRelease`, `cyclesSincePolishSweep`, `consecutiveFailures`)
  - Active `salvage/*` branches
  - Active `STEER.md` theme / bespoke requests / freeze guardrails
  - Open Polish Debt count & bullets
  - Unchecked `craft-roadmap.md` counts (and matching section items when steered)
  - Optional `--rotate`: automatically archives older `STATE.md` entries (keeping last 3)
    and older `LESSONS.md` ledger rows (keeping last 5) into `archive/` so hot state
    never bloats again.

Usage:
  python cycle_brief.py --private-dir C:/Users/OG/.t3/private/cdlm-driver --repo C:/Users/OG/.t3/projects/cdlm-driver
  python cycle_brief.py --private-dir C:/Users/OG/.t3/private/cdlm-driver --rotate
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


def parse_counters(state_text: str) -> dict[str, str]:
    out = {}
    m_rel = re.search(r"Current release:?\s+`([^`]+)`", state_text)
    if m_rel:
        out["release"] = m_rel.group(1)
    for key in ["mergesSinceRelease", "cyclesSincePolishSweep", "consecutiveFailures"]:
        m = re.search(rf"`{key}:\s*(\d+)`", state_text)
        if m:
            out[key] = m.group(1)
    return out


def extract_section(md: str, heading_prefix: str) -> str:
    lines = md.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith(heading_prefix):
            start = i + 1
            break
    if start is None:
        return ""
    body = []
    for ln in lines[start:]:
        if ln.startswith("## ") or ln.strip() == "---":
            break
        body.append(ln)
    # Strip HTML comments and standalone italicized template hint lines `*(...)*`
    joined = "\n".join(body)
    joined = re.sub(r"<!--.*?-->", "", joined, flags=re.S)
    clean_lines = [
        ln for ln in joined.splitlines()
        if not re.match(r"^\s*\*\([^)]*\)\*\s*$", ln) and not re.match(r"^\s*\*\(.*\)\*\s*$", ln)
    ]
    return "\n".join(clean_lines).strip()


def _cycle_num(line: str) -> int:
    m = re.search(r"^(?:- Cycle #|\|\s*#?)(\d+)", line)
    return int(m.group(1)) if m else -1


def rotate_memory(private_dir: Path, keep_state: int = 3, keep_ledger: int = 5) -> list[str]:
    actions = []
    arch_dir = private_dir / "archive"
    arch_dir.mkdir(exist_ok=True)

    # 1. Rotate STATE.md cycle bullets beyond keep_state (sort descending by cycle # so newest are ALWAYS kept)
    state_p = private_dir / "STATE.md"
    if state_p.is_file():
        lines = state_p.read_text(encoding="utf-8").splitlines()
        header, bullets, footer = [], [], []
        seen_bullet = False
        for ln in lines:
            if ln.startswith("- Cycle #"):
                seen_bullet = True
                bullets.append(ln)
            elif not seen_bullet:
                header.append(ln)
            else:
                footer.append(ln)
        if len(bullets) > keep_state:
            bullets_sorted = sorted(bullets, key=_cycle_num, reverse=True)
            keep = bullets_sorted[:keep_state]
            old = bullets_sorted[keep_state:]
            hist_p = arch_dir / "STATE-history.md"
            existing = hist_p.read_text(encoding="utf-8") if hist_p.is_file() else "# STATE History Archive\n\n"
            new_old = [b for b in old if b not in existing]
            if new_old:
                hist_p.write_text(existing.rstrip() + "\n" + "\n".join(new_old) + "\n", encoding="utf-8")
            note = "*(Full history archived in `archive/STATE-history.md`.)*"
            new_footer = [f for f in footer if "archive/STATE-history.md" not in f and f.strip()]
            rebuilt = header + keep + ["", note] + new_footer
            state_p.write_text("\n".join(rebuilt).rstrip() + "\n", encoding="utf-8")
            actions.append(f"Rotated {len(old)} old STATE.md bullet(s) -> archive/STATE-history.md")

    # 2. Rotate LESSONS.md Attempt Ledger rows beyond keep_ledger (sort ascending by cycle # so latest rows are kept)
    lessons_p = private_dir / "LESSONS.md"
    if lessons_p.is_file():
        lines = lessons_p.read_text(encoding="utf-8").splitlines()
        ledger_idx = next((i for i, ln in enumerate(lines) if ln.startswith("## ") and "Ledger" in ln), None)
        if ledger_idx is not None:
            pre = lines[: ledger_idx + 1]
            rest = lines[ledger_idx + 1 :]
            table_hdr, rows, post = [], [], []
            in_rows = False
            for ln in rest:
                if not post and re.match(r"^\|\s*#?\d+\s*\|", ln):
                    in_rows = True
                    rows.append(ln)
                elif not in_rows and ln.startswith("|"):
                    table_hdr.append(ln)
                elif in_rows:
                    post.append(ln)
                else:
                    table_hdr.append(ln)
            if len(rows) > keep_ledger:
                rows_sorted = sorted(rows, key=_cycle_num)
                old_rows = rows_sorted[:-keep_ledger]
                keep_rows = rows_sorted[-keep_ledger:]
                hist_p = arch_dir / "LESSONS-history.md"
                existing = hist_p.read_text(encoding="utf-8") if hist_p.is_file() else "# LESSONS History Archive\n\n"
                add_rows = [r for r in old_rows if r not in existing]
                if add_rows:
                    hist_p.write_text(existing.rstrip() + "\n" + "\n".join(add_rows) + "\n", encoding="utf-8")
                rebuilt = pre + table_hdr + keep_rows + post
                lessons_p.write_text("\n".join(rebuilt).rstrip() + "\n", encoding="utf-8")
                actions.append(f"Rotated {len(old_rows)} old LESSONS.md ledger row(s) -> archive/LESSONS-history.md")

    return actions


def roadmap_summary(roadmap_path: Path, steer_text: str) -> tuple[dict[str, list[str]], list[str]]:
    if not roadmap_path.is_file():
        return {}, []
    sections: dict[str, list[str]] = {}
    cur = "General"
    for ln in roadmap_path.read_text(encoding="utf-8").splitlines():
        if ln.startswith("## "):
            cur = ln[3:].strip()
            sections.setdefault(cur, [])
        elif ln.startswith("- [ ] "):
            sections.setdefault(cur, []).append(ln[6:].strip())
    # Detect sections referenced in active STEER theme
    matched = []
    for sec in sections:
        if sec.lower() in steer_text.lower():
            matched.append(sec)
    return sections, matched


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage 0 compact cycle brief and memory rotator")
    ap.add_argument("--private-dir", required=True, help="Path to private ops directory")
    ap.add_argument("--repo", default="", help="Path to game repo (for git status / salvage check)")
    ap.add_argument("--cycle", type=int, help="Suggest a rotating set of live views for this cycle")
    ap.add_argument("--check-scout", type=Path, help="Validate a preselection views/reads log")
    ap.add_argument("--rotate", action="store_true", help="Rotate old STATE.md / LESSONS.md entries to archive/")
    args = ap.parse_args()

    priv = Path(args.private_dir).resolve()
    if (priv/"STOP_GAUNTLET").exists():
        print("STOP_GAUNTLET present. Stopping before memory rotation.")
        return 1
    if args.check_scout:
        import json
        from scouting import check_scout
        check_scout(json.loads(args.check_scout.read_text("utf-8-sig")),priv)
        print("Scout log OK")
        return 0
    if args.rotate:
        acts = rotate_memory(priv)
        for a in acts:
            print(f"[rotate] {a}")

    stop_exists = (priv / "STOP_GAUNTLET").exists()
    state_p = priv / "STATE.md"
    lessons_p = priv / "LESSONS.md"
    steer_p = priv / "STEER.md"
    roadmap_p = priv / "craft-roadmap.md"

    state_txt = state_p.read_text(encoding="utf-8") if state_p.is_file() else ""
    lessons_txt = lessons_p.read_text(encoding="utf-8") if lessons_p.is_file() else ""
    steer_txt = steer_p.read_text(encoding="utf-8") if steer_p.is_file() else ""

    counters = parse_counters(state_txt)
    latest_cycle = next((ln for ln in state_txt.splitlines() if ln.startswith("- Cycle #")), "(none)")

    # Git status & salvage branches
    head_str = dirty_str = salvage_str = "n/a"
    if args.repo:
        repo = Path(args.repo).resolve()
        h = subprocess.run(["git", "-C", str(repo), "log", "-1", "--oneline"], capture_output=True, text=True)
        head_str = h.stdout.strip() or "?"
        st = subprocess.run(["git", "-C", str(repo), "status", "--short"], capture_output=True, text=True)
        dirty_n = len([x for x in st.stdout.splitlines() if x.strip()])
        dirty_str = "CLEAN" if dirty_n == 0 else f"DIRTY ({dirty_n} files)"
        sb = subprocess.run(["git", "-C", str(repo), "branch", "-v", "--list", "salvage/*"], capture_output=True, text=True)
        salvages = [x.strip() for x in sb.stdout.splitlines() if x.strip()]
        salvage_str = "; ".join(salvages) if salvages else "none"

    active_theme = extract_section(steer_txt, "## Active Focus")
    bespoke = extract_section(steer_txt, "## Bespoke Requests")
    freeze = extract_section(steer_txt, "## Freeze / Taste")
    debt_lines = [ln for ln in extract_section(lessons_txt, "## Open Polish Debt").splitlines() if ln.startswith("- [ ]")]

    sections, matched_secs = roadmap_summary(roadmap_p, active_theme)

    print("=== GAUNTLET STAGE 0 BRIEF ===")
    print(f"STOP_GAUNTLET : {'PRESENT (STOP IMMEDIATELY!)' if stop_exists else 'absent (clear to run)'}")
    print(f"Repo HEAD     : {head_str} | Tree: {dirty_str}")
    print(f"Salvage branch: {salvage_str}")
    print(
        f"Counters      : release={counters.get('release','?')} | "
        f"mergesSinceRelease={counters.get('mergesSinceRelease','?')} | "
        f"cyclesSincePolishSweep={counters.get('cyclesSincePolishSweep','?')} | "
        f"consecutiveFailures={counters.get('consecutiveFailures','0')}"
    )
    print(f"Hot file sizes: STATE={state_p.stat().st_size if state_p.is_file() else 0}B | LESSONS={lessons_p.stat().st_size if lessons_p.is_file() else 0}B")
    print(f"Last cycle    : {latest_cycle[:220]}{'...' if len(latest_cycle) > 220 else ''}")
    print("\n--- Active STEER.md ---")
    if args.cycle:
        from scouting import rotation
        rotation(priv,args.cycle)
    if active_theme:
        for ln in active_theme.splitlines()[:14]:
            print(ln)
    else:
        print("(none — autonomous Director scouting)")
    if bespoke:
        print("\n--- Bespoke Requests ---")
        print(bespoke[:400])
    if freeze:
        print("\n--- Freeze Guardrails ---")
        print(freeze[:400])

    print(f"\n--- Open Polish Debt ({len(debt_lines)} unchecked) ---")
    for d in debt_lines[:7]:
        print(" ", d[:160])

    print("\n--- Craft Roadmap Unchecked ---")
    if matched_secs:
        for sec in matched_secs:
            items = sections.get(sec, [])
            print(f"  [{sec}] ({len(items)} open): {', '.join(items[:10])}")
    else:
        summary = [f"{k}:{len(v)}" for k, v in sections.items() if v]
        print(" ", " | ".join(summary))

    return 1 if stop_exists else 0


if __name__ == "__main__":
    raise SystemExit(main())
