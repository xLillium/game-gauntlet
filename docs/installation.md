# Installation & Setup Guide

## 1. Prerequisites

| Requirement | Minimum Version | Why |
|---|---|---|
| **T3 Code** | Latest | Multi-provider orchestration (`delegate_task`, `t3_thread_launch`, `t3_thread_send`) |
| **Python** | 3.10+ | Shared automation scripts (`init_gauntlet.py`, `record_cycle_archive.py`, `audit_gauntlet.py`) |
| **Pillow** | 10+ | JPEG compression for the visual cycle archive (`pip install Pillow`) |
| **Git** | 2.30+ | Isolated builder worktrees and `salvage/*` branch preservation |
| **GitHub CLI (`gh`)** | Optional | Automated GitHub Releases and private ops repo creation |
| **Vercel CLI (`vercel`)** | Optional | Production web builds and mobile-ready cycle gallery hosting |

Verify your environment:
```powershell
python --version
python -c "import PIL; print('Pillow', PIL.__version__)"
git --version
gh auth status
```

---

## 2. Installing the Skill

### Windows (PowerShell)
1. Clone the repository into your canonical Antigravity skills folder:
   ```powershell
   $canonical = "$env:USERPROFILE\.gemini\config\skills\game-gauntlet"
   git clone git@github.com:xLillium/game-gauntlet.git $canonical
   ```
2. Install Pillow:
   ```powershell
   pip install Pillow
   ```
3. Create directory junctions into your active T3 Code Antigravity skills folder AND your shared `~/.agents/skills` folder (no admin privileges required):
   ```powershell
   $t3Provider = Get-ChildItem "$env:USERPROFILE\.t3\userdata\providers\antigravity" -Directory | Select-Object -First 1
   New-Item -ItemType Directory -Force -Path "$($t3Provider.FullName)\config\skills" | Out-Null
   cmd /c mklink /J "$($t3Provider.FullName)\config\skills\game-gauntlet" $canonical

   New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.agents\skills" | Out-Null
   cmd /c mklink /J "$env:USERPROFILE\.agents\skills\game-gauntlet" $canonical
   ```
4. Start a new T3 Code thread — `$game-gauntlet` is now registered (manual-only).

### macOS / Linux
```bash
CANONICAL="$HOME/.gemini/config/skills/game-gauntlet"
git clone git@github.com:xLillium/game-gauntlet.git "$CANONICAL"
pip install Pillow
mkdir -p "$HOME/.agents/skills"
ln -s "$CANONICAL" "$HOME/.agents/skills/game-gauntlet"
```
If your T3 Code installation uses a hashed Antigravity profile directory under `~/.t3/userdata/providers/antigravity/<hash>/config/skills`, symlink `$CANONICAL` there as well.

---

## 3. Bootstrapping Your First Game

Open a T3 Code thread in your game repository and type:
```text
$game-gauntlet bootstrap
```

Or run the CLI bootstrapper directly:
```powershell
python "$env:USERPROFILE\.gemini\config\skills\game-gauntlet\scripts\init_gauntlet.py" `
  --repo "C:\path\to\my-game" `
  --slug "my-game" `
  --name "My Game" `
  --project-id "<T3_PROJECT_UUID>" `
  --roadmap-preset "3d-aaa-graphics" `
  --release-mode "github-only" `
  --capture-mode "still-views" `
  --renderer "WebGPU" `
  --test-cmd "npm test" `
  --build-cmd "npm run build"
```

### Optional: Private Ops GitHub Repo
Pass `--create-private-repo` to `init_gauntlet.py` to automatically `git init` `~/.t3/private/<slug>` and push a private `<owner>/<slug>-private` repository so your prompts, roadmaps, `LESSONS.md`, and `cycles/` stay versioned privately without ever touching your public game repo.

### Optional: Mobile-Ready Vercel Cycle Gallery
Pass `--vercel-gallery` (requires `vercel login`) to link ONLY `~/.t3/private/<slug>/cycles/` to `<slug>-cycles-gallery.vercel.app`.
- Only `cycles/` is ever deployed — never `gauntlet-prompt.md`, `LESSONS.md`, or `craft-roadmap.md`.
- `cycles/robots.txt` (`Disallow: /`) and `<meta name="robots" content="noindex, nofollow">` are written automatically.
- Any `.env.local` created by `vercel link` is removed automatically.
- Every future run of `record_cycle_archive.py` automatically deploys updated Before/After frames so you can inspect every cycle from your phone.

---

## 4. Stopping, Resuming & Auditing

- **Graceful stop:** Create `~/.t3/private/<slug>/STOP_GAUNTLET` (or ask `$game-gauntlet stop`). The currently running cycle finishes cleanly and halts before Stage 5 baton handoff.
- **Resume:** Delete `STOP_GAUNTLET` and invoke `$game-gauntlet run`.
- **Morning audit:** Run `$game-gauntlet audit` (or `python scripts/audit_gauntlet.py --private-dir <dir> --out-html audit.html`).
