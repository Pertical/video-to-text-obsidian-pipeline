# video-to-text-obsidian-pipeline

A [Claude Code](https://claude.com/claude-code) skill that turns a local recording's audio and key frames into a well-structured, searchable Obsidian note plus a companion transcript/attachments folder — using local speech-to-text, with no cloud upload of the source file.

The point is to make a recording actually useful afterward: a call, lecture, study session, interview, or screencast turns into a note you'll actually search and reuse, instead of an hour of footage nobody re-watches.

## What it does

1. Extracts audio from the recording and checks for dead air (recorders often get left running past the real content).
2. Transcribes locally (Apple Silicon via `mlx-whisper`, NVIDIA GPU via `faster-whisper`, or CPU fallback), with settings that stop Whisper from inventing text over silence, then flags anything that slips through: repeat loops, and text placed where the audio is silent.
3. Writes raw, `[HH:MM:SS]` timestamped, and JSON transcripts, with optional speaker labels from a local diarization model.
4. Picks a reviewable set of candidate frames (the biggest visual changes plus periodic samples, with contact sheets for quick triage), keeping only the informative ones and naming each by its timestamp so it lines up with the transcript.
5. Writes an Obsidian note that mirrors your vault's existing note conventions (or falls back to a bundled default template if there's no precedent), with key points, decisions, and action items cited by `[HH:MM:SS]` so you can check them against the transcript.
6. Screens out incidental sensitive content (passwords, private messages, financial/legal/health screens) before anything gets embedded.

**See [`examples/`](./examples) for a complete sample note** produced from a demo recording, with its transcripts and kept frames.

See [`SKILL.md`](./SKILL.md) for the full pipeline, [`references/`](./references) for the concrete commands and default note template, and [`scripts/`](./scripts) for the transcription helpers.

## Requirements

- `ffmpeg` 5.1 or newer
- Python 3.9+ with one of: `mlx-whisper` (Apple Silicon) or `faster-whisper` (NVIDIA GPU / CPU). The skill checks for an existing install before setting one up. On NVIDIA without a system CUDA toolkit, faster-whisper also needs the pip CUDA 12 libraries (see [`references/transcription-commands.md`](./references/transcription-commands.md)).
- An agent that can read images, so it can review the extracted frames

## Install

Copy this folder into your Claude Code skills directory:

```bash
cp -r video-to-text-obsidian-pipeline ~/.claude/skills/
```

(Or into a project's `.claude/skills/` directory for a project-scoped install.)

## Limitations

- Speaker labels are optional and need a free Hugging Face token for the local pyannote model (see [`references/diarization.md`](./references/diarization.md)). Without them, who said what is inferred from context and can be wrong.
- Local files only; for a web video, download it first.
- Long recordings on CPU-only machines are slow, sometimes slower than real time.

## Status

Early, but tested end to end: on Apple Silicon (mlx-whisper) with a synthetic demo recording, and on an NVIDIA RTX 4070 Ti (faster-whisper) with real meeting recordings of 39 minutes and 3 hours, including mixed-language audio, an hour of dead air, and a recording that was never finalized. Speaker labels (pyannote) are checked against the current API but haven't been run end to end yet. Feedback and PRs welcome.

## License

[MIT](./LICENSE)
