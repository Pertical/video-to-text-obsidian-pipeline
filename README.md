# video-to-text-obsidian-pipeline

A [Claude Code](https://claude.com/claude-code) skill that turns a local recording's audio and key frames into a well-structured, searchable Obsidian note plus a companion transcript/attachments folder — using local speech-to-text, with no cloud upload of the source file.

The point is to make a recording actually useful afterward: a call, lecture, study session, interview, or screencast turns into a note you'll actually search and reuse, instead of an hour of footage nobody re-watches.

## What it does

1. Extracts audio from the recording and checks for dead air (recorders often get left running past the real content).
2. Transcribes locally (Apple Silicon via `mlx-whisper`, NVIDIA GPU via `faster-whisper`, or CPU fallback).
3. Extracts and visually reviews key frames (screen shares, slides, whiteboards) — keeping only the informative ones.
4. Writes an Obsidian note that mirrors your vault's existing note conventions (or falls back to a bundled default template if there's no precedent).
5. Screens out incidental sensitive content (passwords, private messages, financial/legal/health screens) before anything gets embedded.

See [`SKILL.md`](./SKILL.md) for the full pipeline and [`references/`](./references) for the concrete commands and default note template.

## Install

Copy this folder into your Claude Code skills directory:

```bash
cp -r video-to-text-obsidian-pipeline ~/.claude/skills/
```

(Or into a project's `.claude/skills/` directory for a project-scoped install.)

## Status

Early / personal-use quality — built from one real workflow, not yet broadly tested. Feedback and PRs welcome.
