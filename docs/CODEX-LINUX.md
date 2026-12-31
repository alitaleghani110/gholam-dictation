# Optional Codex integration (Linux)

No automatic account configuration. For a local Linux Codex agent that shares your user state, add a small block to your user-owned AGENTS.md after preserving existing instructions. Replace ROOT with the actual absolute installed application path.

```markdown
## Gholam Suite local progress
For substantial tasks, publish only meaningful milestones to the installed Linux
Gholam status helper. Use a unique stable codex-<task> id, Persian/English summaries,
and real progress; omit percentages when unknown. No private prompts, credentials,
file content, or hidden reasoning. Do not execute arbitrary logs or reset requests.
If the local path is unavailable, continue without repeated attempts or expanded
permissions. No additional inference call just to report progress.
Example:
ROOT/.venv/bin/python ROOT/progress/publish-linux.py publish --id codex-task-123 --title 'پروژه' --title-en 'Project' --done 1 --total 3 --action 'آزمون' --action-en 'Testing'
Set --status complete only after verification, waiting for user blockers, failed
for known errors, paused for stopped work.
```

Use a new Codex session to load the instructions. The no-network local publisher
returns a compact receipt, and an exact pending reset ID if applicable. This is
not an automatic hook into private Codex streams. Inspect and acknowledge reset
requests only within the user's existing authorization.
