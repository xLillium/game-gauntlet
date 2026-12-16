#!/usr/bin/env python3
"""Deterministic blind-judge candidate randomizer, sanitizer, and revealer.

Eliminates LLM coin-flip bias (where prose randomization repeatedly assigns
AFTER to Candidate A) by using cryptographic randomness (`secrets.randbelow(2)`),
stripping image metadata/mtime hints, writing the mapping outside the judge's
directory, and providing a deterministic `--reveal` step.

Usage:
  # Prepare blinded files for a Blind Judge:
  python prepare_blind_judge.py prepare \
    --before before_1.png before_2.png \
    --after after_1.png after_2.png \
    --out-dir qa/tmp/gauntlet/judge_r1 \
    --key-file C:/Users/OG/.t3/private/cdlm-driver/tmp/cycle-1-round-1.key.json

  # Optional: include matched media (mp4/wav) and/or telemetry JSONs:
  python prepare_blind_judge.py prepare \
    --before b1.png b2.png --after a1.png a2.png \
    --media-before b.wav --media-after a.wav \
    --telemetry-before b.json --telemetry-after a.json \
    --out-dir qa/tmp/gauntlet/judge_r1 \
    --key-file C:/Users/OG/.t3/private/cdlm-driver/tmp/cycle-1-round-1.key.json

  # Deterministically reveal judge verdict:
  python prepare_blind_judge.py reveal \
    --key-file C:/Users/OG/.t3/private/cdlm-driver/tmp/cycle-1-round-1.key.json \
    --judge-winner "Candidate A"
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageStat
except ImportError:
    Image = None  # type: ignore[assignment]
    ImageChops = None  # type: ignore[assignment]
    ImageStat = None  # type: ignore[assignment]

FIXED_MTIME = 1700000000.0
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
DEANON_KEYS = {
    "timestamp", "createdat", "updatedat", "generatedat", "date",
    "url", "baseurl", "port", "host",
    "version", "tag", "releasetag", "branch", "sha", "commit", "head",
    "stillpaths", "stills", "out", "outdir", "path", "filepath", "workdir", "worktree",
    "label", "candidate", "role", "buildid", "basecommit", "candidatecommit", "evidence",
    "directorthreadid", "builderthreadid", "threadid", "runid", "judges", "keyfile", "winner",
}


def sanitize_telemetry(obj):
    """Recursively strip identifying metadata from JSON telemetry before blind judging."""
    if isinstance(obj, dict):
        return {
            k: sanitize_telemetry(v)
            for k, v in obj.items()
            if k.lower() not in DEANON_KEYS
        }
    if isinstance(obj, list):
        return [sanitize_telemetry(x) for x in obj]
    return obj


def copy_sanitized_telemetry(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() == ".json":
        data = json.loads(src.read_text(encoding="utf-8"))
        clean = sanitize_telemetry(data)
        dst.write_text(json.dumps(clean, indent=2) + "\n", encoding="utf-8")
        os.utime(dst, (FIXED_MTIME, FIXED_MTIME))
    else:
        strip_and_copy(src, dst)


def strip_and_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower()
    if ext in IMAGE_EXTS and Image is not None:
        with Image.open(src) as img:
            clean = img.convert("RGBA" if "A" in img.getbands() else "RGB")
            if ext == ".png":
                clean.save(dst, format="PNG", optimize=True)
            elif ext in {".jpg", ".jpeg"}:
                clean.convert("RGB").save(dst, format="JPEG", quality=92)
            elif ext == ".webp":
                clean.save(dst, format="WEBP", quality=92)
    else:
        shutil.copyfile(src, dst)
    os.utime(dst, (FIXED_MTIME, FIXED_MTIME))


def sanity_check_pair(before_path: Path, after_path: Path) -> dict:
    """Catch catastrophic render failures without falsely flagging speculars."""
    result = {"pair": before_path.name, "ok": True, "warnings": []}
    if Image is None or before_path.suffix.lower() not in IMAGE_EXTS or after_path.suffix.lower() not in IMAGE_EXTS:
        return result
    with Image.open(before_path) as ib, Image.open(after_path) as ia:
        b = ib.convert("RGB")
        a = ia.convert("RGB")
        if b.size != a.size:
            result["ok"] = False
            result["warnings"].append(f"size_mismatch: {b.size} vs {a.size}")
            return result
        stat_a = ImageStat.Stat(a)
        mean_luma = sum(stat_a.mean) / 3.0
        max_chan = max(hi for _, hi in stat_a.extrema)
        if mean_luma < 1.5 and max_chan < 8:
            result["ok"] = False
            result["warnings"].append(f"all_black_after (mean={mean_luma:.2f})")
        elif mean_luma > 253.5:
            result["ok"] = False
            result["warnings"].append(f"all_white_after (mean={mean_luma:.2f})")
        diff = ImageChops.difference(b, a)
        diff_mean = sum(ImageStat.Stat(diff).mean) / 3.0
        result["meanRgbDiff"] = round(diff_mean, 4)
        if diff_mean == 0.0:
            result["warnings"].append("zero_pixel_diff")
    return result


def key_location(raw: str) -> tuple[Path, bool]:
    """Accept the old flag spelling, without writing into an upload directory."""
    original = Path(raw).resolve()
    if original.name == "_active_judge_key.json" and original.parent.name.lower() == "cycles":
        return (original.parent.parent / "tmp" / "legacy-active.key.json").resolve(), True
    return original, False


def cmd_prepare(args: argparse.Namespace) -> int:
    if len(args.before) != len(args.after):
        print(f"ERROR: --before ({len(args.before)}) and --after ({len(args.after)}) counts differ", file=sys.stderr)
        return 2
    if len(args.media_before) != len(args.media_after):
        print("ERROR: --media-before and --media-after counts differ", file=sys.stderr)
        return 2
    if bool(args.telemetry_before) != bool(args.telemetry_after):
        print("ERROR: supply both --telemetry-before and --telemetry-after or neither", file=sys.stderr)
        return 2
    if not args.before and not args.media_before and not args.telemetry_before:
        print("ERROR: supply at least one pair (--before/--after, --media-*, or --telemetry-*)", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir).resolve()
    key_file, _ = key_location(args.key_file)
    if "cycles" in {part.lower() for part in key_file.parts}:
        print("ERROR: keys must stay outside the gallery in private tmp/", file=sys.stderr)
        return 2
    if args.sweep and len(args.before)>4:
        print("ERROR: split this sweep into groups of at most 4 matched views", file=sys.stderr)
        return 2
    try:
        key_file.relative_to(out_dir)
        print(
            f"ERROR: --key-file ({key_file}) must NOT reside inside --out-dir ({out_dir}) so the Blind Judge cannot read it.",
            file=sys.stderr,
        )
        return 2
    except ValueError:
        pass

    if out_dir.exists() and any(out_dir.iterdir()):
        print("ERROR: use an empty per-round judge directory", file=sys.stderr)
        return 2
    if key_file.exists():
        print("ERROR: use a new per-round key file", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True, exist_ok=True)

    # Cryptographic 50/50 assignment: 0 => A=BEFORE, B=AFTER; 1 => A=AFTER, B=BEFORE
    flip = secrets.randbelow(2)
    a_role = "AFTER" if flip == 1 else "BEFORE"
    b_role = "BEFORE" if flip == 1 else "AFTER"

    blinded_views = []
    sanity_reports = []
    for idx, (bp_s, ap_s) in enumerate(zip(args.before, args.after), start=1):
        bp, ap = Path(bp_s).resolve(), Path(ap_s).resolve()
        if not bp.is_file() or not ap.is_file():
            print(f"ERROR: missing image pair {bp} / {ap}", file=sys.stderr)
            return 2
        sanity = sanity_check_pair(bp, ap)
        sanity_reports.append(sanity)
        src_a, src_b = (ap, bp) if flip == 1 else (bp, ap)
        dst_a = out_dir / f"cand_a_view_{idx}{src_a.suffix.lower()}"
        dst_b = out_dir / f"cand_b_view_{idx}{src_b.suffix.lower()}"
        strip_and_copy(src_a, dst_a)
        strip_and_copy(src_b, dst_b)
        blinded_views.append({"index": idx, "candidateA": str(dst_a), "candidateB": str(dst_b)})

    blinded_media = []
    for idx, (bp_s, ap_s) in enumerate(zip(args.media_before, args.media_after), start=1):
        bp, ap = Path(bp_s).resolve(), Path(ap_s).resolve()
        if not bp.is_file() or not ap.is_file():
            print(f"ERROR: missing media pair {bp} / {ap}", file=sys.stderr)
            return 2
        src_a, src_b = (ap, bp) if flip == 1 else (bp, ap)
        dst_a = out_dir / f"cand_a_media_{idx}{src_a.suffix.lower()}"
        dst_b = out_dir / f"cand_b_media_{idx}{src_b.suffix.lower()}"
        strip_and_copy(src_a, dst_a)
        strip_and_copy(src_b, dst_b)
        blinded_media.append({"index": idx, "candidateA": str(dst_a), "candidateB": str(dst_b)})

    blinded_telemetry = None
    if args.telemetry_before and args.telemetry_after:
        bp, ap = Path(args.telemetry_before).resolve(), Path(args.telemetry_after).resolve()
        if not bp.is_file() or not ap.is_file():
            print(f"ERROR: missing telemetry pair {bp} / {ap}", file=sys.stderr)
            return 2
        src_a, src_b = (ap, bp) if flip == 1 else (bp, ap)
        dst_a = out_dir / f"cand_a_telemetry{src_a.suffix.lower()}"
        dst_b = out_dir / f"cand_b_telemetry{src_b.suffix.lower()}"
        copy_sanitized_telemetry(src_a, dst_a)
        copy_sanitized_telemetry(src_b, dst_b)
        blinded_telemetry = {"candidateA": str(dst_a), "candidateB": str(dst_b)}

    key_file.parent.mkdir(parents=True, exist_ok=True)
    key_payload = {
        "candidateA": a_role,
        "candidateB": b_role,
        "rng": "secrets.randbelow(2)",
        "outDir": str(out_dir),
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "sanity": sanity_reports,
    }
    with key_file.open("x", encoding="utf-8") as sealed:
        json.dump(key_payload, sealed, indent=2)

    # Print ONLY blinded output for the Director to hand to the Blind Judge (key stays sealed!)
    zero_diff_fail = bool(
        args.expect_visual_diff
        and sanity_reports
        and all(s.get("meanRgbDiff", 1.0) == 0.0 for s in sanity_reports)
    )
    public_out = {
        "status": "OK" if (all(s["ok"] for s in sanity_reports) and not zero_diff_fail) else "SANITY_FAILED",
        "outDir": str(out_dir),
        "views": blinded_views,
        "media": blinded_media,
        "telemetry": blinded_telemetry,
    }
    print(json.dumps(public_out, indent=2))
    if not all(s["ok"] for s in sanity_reports):
        return 3
    if zero_diff_fail:
        print("ERROR: all pairs had 0.0 RGB diff despite --expect-visual-diff", file=sys.stderr)
        return 3
    return 0


def cmd_reveal(args: argparse.Namespace) -> int:
    key_file, legacy = key_location(args.key_file)
    if legacy and not key_file.exists():
        # A pre-upgrade reveal may still reference its original key.
        key_file, legacy = Path(args.key_file).resolve(), False
    if not key_file.is_file():
        print(f"ERROR: key file not found: {key_file}", file=sys.stderr)
        return 2
    key = json.loads(key_file.read_text(encoding="utf-8"))
    raw = args.judge_winner.strip().upper()
    if raw in {"CANDIDATE A", "A"}:
        actual = key["candidateA"]
    elif raw in {"CANDIDATE B", "B"}:
        actual = key["candidateB"]
    elif raw == "TIE":
        actual = "TIE"
    else:
        print(f"ERROR: unrecognized --judge-winner '{args.judge_winner}' (expected 'Candidate A', 'Candidate B', or 'TIE')", file=sys.stderr)
        return 2
    out = {
        "judgeWinner": args.judge_winner,
        "actualWinner": actual,
        "candidateA": key["candidateA"],
        "candidateB": key["candidateB"],
    }
    print(json.dumps(out, indent=2))
    if legacy:
        # A v1.4 caller can request the same alias again for the repair.
        key_file.unlink()
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Deterministic blind-judge randomizer and revealer")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_prep = sub.add_parser("prepare", help="Copy & anonymize BEFORE/AFTER pairs with cryptographic 50/50 flip")
    p_prep.add_argument("--before", nargs="*", default=[], help="Ordered BEFORE image paths")
    p_prep.add_argument("--after", nargs="*", default=[], help="Ordered AFTER image paths")
    p_prep.add_argument("--media-before", nargs="*", default=[], help="Ordered BEFORE video/audio paths")
    p_prep.add_argument("--media-after", nargs="*", default=[], help="Ordered AFTER video/audio paths")
    p_prep.add_argument("--telemetry-before", default="", help="Optional BEFORE telemetry JSON path")
    p_prep.add_argument("--telemetry-after", default="", help="Optional AFTER telemetry JSON path")
    p_prep.add_argument("--out-dir", required=True, help="Output folder for blinded cand_a_* / cand_b_* files")
    p_prep.add_argument("--sweep", action="store_true", help="Limit a polish review to four matched views")
    p_prep.add_argument("--key-file", required=True, help="Sealed key.json path (must be OUTSIDE --out-dir)")
    p_prep.add_argument("--expect-visual-diff", action="store_true", help="Warn if all image pairs have zero pixel diff")
    p_prep.set_defaults(func=cmd_prepare)

    p_rev = sub.add_parser("reveal", help="Deterministically map Blind Judge winner back to AFTER/BEFORE/TIE")
    p_rev.add_argument("--key-file", required=True, help="Path to sealed key.json")
    p_rev.add_argument("--judge-winner", required=True, help="'Candidate A', 'Candidate B', or 'TIE'")
    p_rev.set_defaults(func=cmd_reveal)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
