"""Offline test of the actual CLI chain. No credentials, remote or model needed."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class Bootstrap(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "game project"
        self.ops = self.root / "private ops"
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True)
        self.config = self.ops / "gauntlet.json"
        self.init_args = ["--repo", self.repo, "--private-dir", self.ops, "--name", "Harvest",
                          "--renderer", "Godot 2D", "--roadmap-preset", "2d-stylized-craft",
                          "--github-repo", "studio/harvest"]

    def cli(self, name, *args, status=0):
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPTS / (name + ".py")), *map(str, args)],
                              cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, status, proc.stdout + proc.stderr)
        return proc.stdout

    def test_complete_cycle(self):
        self.cli("init_gauntlet", *self.init_args, "--live-url", "https://game.example",
                 "--verify-fast-cmd", "verify", "--perf-quick-cmd", "quick-test",
                 "--perf-full-cmd", "full-test", "--fuzz-cmd", "replay-test",
                 "--feature-map-path", "zones.json", "--max-cycles-per-run", 3)
        cfg = json.loads(self.config.read_text("utf-8"))
        self.assertEqual(cfg["baseUrl"], cfg["liveUrl"])
        prompt = (self.ops / "gauntlet-prompt.md").read_text("utf-8")
        for file in self.ops.glob("*.md"):
            self.assertNotIn("{{", file.read_text("utf-8"))
        for token in ("perf-verify", "verify", "quick-test", "full-test", "replay-test",
                      "maxCyclesPerRun=3", "build_release_showcase.py", "--receipt-only", "--rotate"):
            self.assertIn(token, prompt)
        self.assertIn("tmp/", (self.ops / ".gitignore").read_text())
        self.assertIn("*.json", (self.ops / "cycles/.vercelignore").read_text())
        (self.ops / "zones.json").write_text(json.dumps({"places": {str(i): {"url": "zone"+str(i)} for i in range(9)}}))
        brief = ["cycle_brief", "--private-dir", self.ops, "--repo", self.repo]
        self.assertIn("zone0", self.cli(*brief, "--cycle", 1, "--rotate"))
        self.assertIn("zone7", self.cli(*brief, "--cycle", 2))
        scout = dict(views=list("abcd"), reads=["file-a", "file-b"])
        scout_log = self.ops / "tmp/scout-1.json"
        scout_log.write_text(json.dumps(scout))
        self.cli(*brief, "--check-scout", scout_log)
        images = [self.ops / "tmp" / f"demo{i}.png" for i in range(2)]
        for i, path in enumerate(images):
            Image.new("RGB", (96, 64), (10, 90 + 60*i, 150)).save(path)
        key = Path(cfg["judgeKeyPath"].replace("<N>", "1").replace("<G>", "1").replace("<R>", "1"))
        self.assertEqual(key.parent, self.ops / "tmp")
        prep = ["prepare_blind_judge", "prepare", "--out-dir", self.ops / "blinded", "--sweep"]
        self.cli(*prep, "--before", images[0], "--after", images[1], "--key-file",
                 self.ops / "cycles/leak.json", status=2)
        self.cli(*prep, "--before", *[images[0]]*5, "--after", *[images[1]]*5, "--key-file", key, status=2)
        output = self.cli(*prep, "--before", images[0], "--after", images[1],
                          "--key-file", key, "--expect-visual-diff")
        self.assertNotIn(key.name, output)
        self.assertNotIn("demo0", output)
        self.assertEqual(len(list((self.ops / "blinded").glob("cand_*"))), 2)
        pick = "Candidate A" if json.loads(key.read_text())["candidateA"] == "AFTER" else "Candidate B"
        revealed = self.cli("prepare_blind_judge", "reveal", "--key-file", key, "--judge-winner", pick)
        self.assertEqual(json.loads(revealed)["actualWinner"], "AFTER")
        views = [dict(before=str(images[0]), after=str(images[1]), label="Orchard",
                      win="Clearer trees", caveat="Softer highlights")]
        perf = self.ops / "tmp/perf.json"
        perf.write_text('{"fps": 61}')
        manifest = self.ops / "tmp/manifest.json"
        manifest.write_text(json.dumps(dict(cycle=1, round=1, title="Orchard", gateMode="still-views",
            verdict="PASS_RELEASED", score="7/10", winner="AFTER", scout=scout, sweep=True, views=views,
            evidence={"afterPerf": str(perf)},
            baseCommit="abcdef1", candidateCommit="abcdef2", directorThreadId="private-director",
            builderThreadId="private-builder", models=dict(director="D", builder="B"),
            judges=[dict(threadId="private-review", model="J", score=7, verdict="PASS_RELEASED",
                         feedback="Clearer trees", views=[1])])))
        archive = ["record_cycle_archive", "--private-dir", self.ops]
        self.cli(*archive, "--manifest", manifest, "--no-deploy")
        self.cli(*archive, "--dry-run-deploy")
        receipt = self.ops / "runs/cycle-1/round-1/receipt.json"
        self.assertEqual(len(json.loads(receipt.read_text("utf-8"))["sha256"]), 3)
        self.assertNotIn("private-review", (self.ops / "cycles/index.html").read_text("utf-8"))
        spec = self.ops / "tmp/spec.json"
        data = dict(tag="v1", prevTag="v0", title="Orchard", views=views, guide="Explore the orchard")
        spec.write_text(json.dumps(data))
        release = ["build_release_showcase", "--repo", self.repo, "--config", self.config, "--spec", spec]
        self.cli(*release)
        public = self.repo / "public/releases/v1"
        html = (public / "compare.html").read_text("utf-8")
        notes = (self.repo / "docs/releases/v1/README.md").read_text("utf-8")
        self.assertIn("https://game.example/releases/v1/compare.html", notes)
        self.assertIn("Godot 2D", html)
        self.assertNotIn("WebGPU", html)
        self.assertNotIn("?drive", html + notes)
        self.assertNotIn(str(self.ops), html + notes)
        self.assertEqual(len(list(public.glob("*.webp"))), 2)
        self.assertTrue((public / "hero.jpg").is_file())
        spec.write_text(json.dumps(dict(data, tag="v2", guide="Read LESSONS.md")))
        self.cli(*release, status=4)
        self.assertFalse((public.parent / "v2").exists())

    def test_local_and_stop(self):
        self.cli("init_gauntlet", *self.init_args, "--release-mode", "merge-only")
        prompt = (self.ops / "gauntlet-prompt.md").read_text("utf-8")
        for token in ("--no-deploy", "disabled", "Keep all changes local"):
            self.assertIn(token, prompt)
        for token in ("build_release_showcase.py", "gh release", "push " + chr(96) + "origin"):
            self.assertNotIn(token, prompt)
        link = self.ops / "cycles/.vercel"
        link.mkdir()
        (link / "project.json").write_text("{}")
        self.cli("record_cycle_archive", "--private-dir", self.ops, "--deploy-only")
        (self.ops / "STOP_GAUNTLET").touch()
        state = self.ops / "STATE.md"
        before = state.read_bytes()
        self.cli("cycle_brief", "--private-dir", self.ops, "--rotate", status=1)
        self.assertEqual(state.read_bytes(), before)
        self.assertFalse((self.ops / "archive").exists())

    def test_config_compatibility_and_limits(self):
        self.cli("init_gauntlet", *self.init_args, "--sweep-views", 5, status=2)
        self.cli("init_gauntlet", "--repo", self.repo, "--private-dir", self.repo / "ops", status=2)
        starter = self.root / "legacy.json"
        starter.write_text('{"baseUrl":"https://demo.example","fuzzCmd":"replay"}')
        self.cli("init_gauntlet", *self.init_args, "--config", starter)
        cfg = json.loads(self.config.read_text("utf-8"))
        self.assertEqual(cfg["liveUrl"], "https://demo.example")
        self.assertEqual(cfg["fuzzerCmd"], "replay")
        self.assertEqual(cfg["maxCyclesPerRun"], 0)

    def test_scout_and_memory_rotation(self):
        self.cli("init_gauntlet", *self.init_args, "--scout-views", 5, "--scout-reads", 3)
        brief = ["cycle_brief", "--private-dir", self.ops]
        scout = self.ops / "tmp/scout.json"
        data = {"views": list("abcdef"), "reads": ["src/a"]*4}
        scout.write_text(json.dumps(data))
        self.cli(*brief, "--check-scout", scout, status=1)
        data["exception"] = "One extra view and read to trace a shared shadow pass"
        scout.write_text(json.dumps(data))
        self.cli(*brief, "--check-scout", scout)
        state = self.ops / "STATE.md"
        lessons = self.ops / "LESSONS.md"
        with state.open("a", encoding="utf-8") as f:
            for n in range(1,8):
                f.write(f"- Cycle #{n} finished\n")
        with lessons.open("a", encoding="utf-8") as f:
            for n in range(7,0,-1):
                f.write(f"| {n} | test | pass | lesson | next |\n")
        self.cli(*brief, "--rotate")
        self.assertIn("Cycle #7", state.read_text("utf-8"))
        self.assertNotIn("Cycle #4", state.read_text("utf-8"))
        self.assertIn("| 7 |", lessons.read_text("utf-8"))
        self.assertNotIn("| 2 |", lessons.read_text("utf-8"))
        history = self.ops / "archive/LESSONS-history.md"
        self.assertIn("| 2 |", history.read_text("utf-8"))
        first = history.read_bytes()
        self.cli(*brief, "--rotate")
        self.assertEqual(first, history.read_bytes())

    def test_legacy_key_alias_never_writes_to_gallery(self):
        old = self.ops / "cycles/_active_judge_key.json"
        for i in [1, 2]:
            src = self.root / "sample.json"
            src.write_text('{"buildId":"private","value":12}')
            out = self.root / f"judge{i}"
            self.cli("prepare_blind_judge", "prepare", "--key-file", old, "--out-dir", out,
                     "--telemetry-before", src, "--telemetry-after", src)
            self.assertFalse(old.exists())
            self.assertNotIn("private", (out / "cand_a_telemetry.json").read_text())
            self.cli("prepare_blind_judge", "reveal", "--key-file", old, "--judge-winner", "A")
            self.assertFalse(old.exists())
