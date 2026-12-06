# video-to-text-obsidian-pipeline

A [Claude Code](https://claude.com/claude-code) skill that turns a recording (a call, lecture, study session, interview, or screencast) into a searchable Obsidian note. Transcription runs on your own machine, and the recording is never uploaded.

You get two things in your vault:

- **A note** with a summary, key points, decisions, action items, and open questions. Each point is cited with a `[HH:MM:SS]` timestamp, so you can check it against the transcript.
- **An attachments folder** with the raw and timestamped transcripts, plus a few screenshots of the key moments (slides, documents, shared screens).

See [`examples/`](./examples) for a complete note made from a short demo recording.

## Install

Clone the repo into your Claude Code skills folder:

```bash
git clone https://github.com/Pertical/video-to-text-obsidian-pipeline.git ~/.claude/skills/video-to-text-obsidian-pipeline
```

For a single project, clone it into that project's `.claude/skills/` folder instead.

## Use

Ask Claude Code in plain language, for example:

> Turn `~/Movies/2026-03-14 standup.mov` into a note in my Obsidian vault at `~/Notes`.

> Transcribe this lecture recording and file it with my other course notes.

The skill does the rest:

1. **Learns your vault's style.** It reads a few of your existing notes and copies their format, folders, and file names. If there's nothing similar yet, it uses a default template and tells you.
2. **Checks with you first.** It confirms the speed vs. accuracy trade-off and how long the job will take before starting anything slow.
3. **Transcribes locally.** It extracts the audio, skips dead air (for example, a recorder left running after the meeting ended), and transcribes with Whisper.
4. **Reviews the video.** It picks screenshots worth keeping and leaves out private screens.
5. **Writes and files the note,** then reports anything you should double-check, such as uncertain names or content it left out.

If a note for that recording already exists, it asks before writing instead of creating a duplicate.

## Requirements

| Your machine | Speech-to-text engine it uses |
|---|---|
| Apple Silicon Mac | `mlx-whisper` |
| NVIDIA GPU (Linux or Windows) | `faster-whisper` on the GPU. On an RTX 4070 Ti, a 40-minute meeting takes about 25 seconds. |
| Anything else | `faster-whisper` on the CPU. This works, but long recordings can take longer than the recording itself. |

All setups also need:

- `ffmpeg` and `ffprobe`
- Python 3.9 or newer
- a Claude model that can read images (to review screenshots)

The skill checks for an existing install before setting anything up. On NVIDIA machines without a system CUDA toolkit, faster-whisper needs two extra pip packages; the fix is in [`references/transcription-commands.md`](./references/transcription-commands.md).

## Privacy

- **The recording stays on your machine.** Transcription and screenshot review are local. Only the note and its attachments end up in your vault, and they're shared only as far as your vault already is.
- **Sensitive screens are kept out.** Passwords, API keys, private messages, and financial, health, or legal screens are excluded from the note, as are unrelated windows (your desktop, file browser, other apps). The note says what was left out.
- **Optional speaker labels are local too.** They use pyannote's local model, never its cloud service.

## Known limitations

- **No speaker labels by default.** Who said what is inferred from context and can be wrong. Optional labels need a free Hugging Face account ([`references/diarization.md`](./references/diarization.md)). This part is checked against the current pyannote API but hasn't been run end to end.
- **Casual conversation often comes out lowercase with little punctuation.** The words are right, and the note itself is written in normal prose.
- **Local files only.** For a YouTube or Zoom cloud link, download the file first.
- **Unfinished recordings can't be read.** If a recorder crashed before it finished saving, the file is unreadable (the error says `moov atom not found`). The skill tells you and points to a recovery tool.

## How it holds up

Tested end to end on:

- **Apple Silicon** with a synthetic demo.
- **An NVIDIA RTX 4070 Ti** with real meetings of 39 minutes and 3 hours, including:
  - mixed Chinese and English speech;
  - an hour of dead air at the end of a recording;
  - a recording that was never finalized.

Whisper has three well-known failure modes:

- it invents text during silence;
- it gets stuck repeating a phrase;
- it silently translates speech when it guesses the language wrong.

The skill uses settings that prevent these, and the transcript step flags anything that slips through. [`references/transcription-commands.md`](./references/transcription-commands.md) explains each setting and the test results behind it.

## What's in this repo

| Path | What it is |
|---|---|
| [`SKILL.md`](./SKILL.md) | The instructions Claude follows |
| [`references/`](./references) | Exact commands for each platform, the default note template, and optional speaker labels |
| [`scripts/`](./scripts) | Helpers for transcription, transcript files and hallucination checks, picking screenshots, and merging speaker labels |
| [`examples/`](./examples) | A sample note with its attachments, and the script that builds the demo recording |

## Contributing

This is an early-stage project, built from real use. Issues and PRs are welcome, especially reports from setups not listed above.

## License

[MIT](./LICENSE)
