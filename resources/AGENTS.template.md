# {{GAME_NAME}} — Gauntlet Ops Rules
- Target **`{{PRIMARY_RENDERER}}` only** for all visual evolution, shaders, and QA captures. Performance budget: `{{PERFORMANCE_BUDGET}}`.
- Read `{{PRIVATE_DIR}}\STATE.md`, `LESSONS.md`, and `craft-roadmap.md` at the start of every cycle. **NEVER** commit private ops files or mention their paths in public commits or release notes inside `{{REPO_PATH}}`.
- Work on isolated git worktrees for every build slice; merge only Blind-Judge-verified wins to `{{DEFAULT_BRANCH}}`.
- Bind dev and preview servers strictly to `127.0.0.1` on dedicated ports and shut them down before finishing. Never kill pre-existing host processes.
- Forbidden paths for Builder: {{FORBIDDEN_PATHS}}. Delete all temporary captures before finishing.
- Mandatory verification before merge: `{{TEST_CMD}}` and `{{BUILD_CMD}}` green plus matched 1:1 `{{PRIMARY_RENDERER}}` Before/After frames.
- Release mode: `{{RELEASE_MODE}}` (cut a public release on every `>=7/10` pass or after `{{RELEASE_EVERY_N_MERGES}}` compounding `6/10` merges).
