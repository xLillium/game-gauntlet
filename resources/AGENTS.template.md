# {{GAME_NAME}} — Gauntlet Ops Rules
- Target **`{{PRIMARY_RENDERER}}` only** for all visual evolution, shaders, and QA captures. Performance budget: `{{PERFORMANCE_BUDGET}}`.
- Use the rotating compact briefing, hot guardrails and relevant roadmap sections at startup. Keep private files and paths out of `{{REPO_PATH}}`, commits and release notes.
- Work on isolated git worktrees for every build slice; merge only Blind-Judge-verified wins to `{{DEFAULT_BRANCH}}`.
- Bind dev and preview servers strictly to `127.0.0.1` on dedicated ports and shut them down before finishing. Never kill pre-existing host processes.
- Forbidden paths for Builder: {{FORBIDDEN_PATHS}}. Delete all temporary captures before finishing.
- Mandatory verification before merge: `{{TEST_CMD}}` and `{{BUILD_CMD}}` green plus matched 1:1 `{{PRIMARY_RENDERER}}` Before/After frames.
- Release mode is `{{RELEASE_MODE}}`. Local merge-only projects skip pushes, deployments and packaging. For publishing projects cut a release on a 7/10 or higher pass or after {{RELEASE_EVERY_N_MERGES}} compounding 6/10 merges.
