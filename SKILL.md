---
name: video-to-text-obsidian-pipeline
description: Turn a local recording (screen capture, call, lecture, study session, interview, screencast, voice memo — anything with a spoken track) into a structured, searchable Obsidian note plus a companion folder of transcripts and key frames, using local speech-to-text so the source file is never uploaded. Use whenever someone wants a video or audio file transcribed and filed into their Obsidian vault as a note — e.g. "transcribe this recording", "turn this video into a note", "make an Obsidian note from this call", "summarize this lecture recording", "turn my study session into notes", or a .mov/.mp4/.mkv/.m4a/.wav file mentioned alongside a vault or notes folder. Also use for OBS/Zoom/Loom/QuickTime/phone-recorder output when an existing vault is in play, even if "Obsidian" isn't named. Skip for a bare "transcribe this audio" with no note-taking or filing intent.
---

# Video/Recording → Obsidian Note Pipeline

The core idea: a recording's audio and key visual frames are raw material, not knowledge — nobody re-watches an hour of footage to find the one decision that mattered. This pipeline turns that raw material into an Obsidian note: something searchable, linkable, and skimmable that actually gets reused, whether the recording was a work call, a lecture, or a solo study session. The win is efficiency — turning "I have a video somewhere about this" into "let me pull up the note."

It produces two linked artifacts in the user's Obsidian vault:

1. **A note** that summarizes and indexes what happened in the recording.
2. **A companion attachments folder** holding the raw materials the note links back to: transcripts, transcription metadata, and a handful of hand-picked reference frames (for screen recordings or anything with visual content worth citing).

Everything runs locally. The source recording itself is never uploaded anywhere — only the note and derived text/frames leave the machine, and only insofar as the vault itself is synced/shared by the user's own setup.

## Terminology note

Use **"recording"** or **"session"**, not "meeting recording" — the same pipeline applies to lectures, interviews, podcasts, personal video logs, pair-programming sessions, therapy or coaching calls, or anything else with a spoken track. Defaulting to "meeting" biases what you look for (e.g. assuming there's a list of attendees to resolve) and can misdescribe a note about, say, a solo voice memo or a one-on-one interview. Likewise prefer **"participants"** over "attendees" in frontmatter and prose — it reads naturally whether there's one voice or ten.

## Privacy and consent — read this before running anything

Recordings often contain more than the task at hand. Treat every recording as potentially sensitive by default:

- **Never upload the source recording** to Google Drive, cloud transcription APIs, pastebins, or any third-party service. Do everything with local tools. If the user explicitly asks you to upload it somewhere, that's their call to make explicitly — don't do it on your own initiative.
- **Consent is the user's responsibility, but say something if it looks off.** If the recording is clearly of other people who may not know they're being recorded/transcribed (e.g. a call, a classroom, a public event), you don't need to interrogate the user, but it's fine to note in passing that you're archiving it as a searchable text note, since that's a different footprint than an unindexed video file.
- **Actively screen out incidental sensitive content** even if it appears in the raw footage: passwords/password-manager UIs, private messages/DMs unrelated to the recorded activity, financial account details, health/legal/immigration status screens, government ID numbers, on-screen credentials or API keys. If such content appears in a frame you'd otherwise embed, either exclude that frame entirely or describe the surrounding context in prose without including the sensitive detail — don't embed the image. Say in the note (or your final report to the user) that you did this, so nothing sensitive is silently lost without a trace.
- **Redact rather than transcribe verbatim** anything a participant explicitly says is off the record, if that's identifiable in the audio.

## Before you start

### 1. Learn the vault's conventions instead of inventing one

Every Obsidian vault is organized differently. Don't guess a folder structure or note format:

- If the user has existing notes of a similar kind, **read 2–3 recent examples** to learn the exact frontmatter fields, section headers, heading style, tone, and file/folder naming already in use — then mirror it precisely. Matching someone's existing conventions beats a generic template every time.
- If there's no precedent (first time in this vault, or a fresh setup), fall back to `references/note-template.md` bundled with this skill, and tell the user plainly that you used the default template so they can redirect you.
- Ask the user once (not on every run) where notes of this kind should live and what naming convention to use, unless it's already obvious from an example note or from context they've given you.

### 2. Confirm scope and settings before doing real work

Before transcribing, especially the first time in a session, check with the user on anything that changes the plan materially:

- **Speed vs. accuracy trade-off** for the speech-to-text model (see `references/transcription-commands.md` for concrete options per platform). A good default to propose: the faster/"turbo"-class model for anything over ~20–30 minutes, the larger/most-accurate model for short or high-stakes recordings — but let the user pick.
- **How long this will take.** Transcribing and reviewing a long recording can take real wall-clock time. If it'll take more than a couple of minutes, ask whether they want it run in the background (recommended — see below) or want you to narrate progress step by step.
- **Whether the recording is longer than the actual content.** Screen/video recorders are often left running after the real activity ends. Before committing to processing the whole file, do a quick check (silence detection, or spot-checking a few timestamps) rather than assuming the file duration equals the content duration — flag any mismatch you find rather than silently processing dead air, and note the discrepancy in the output.

### 3. Prefer running the heavy lifting out of the main conversation

Transcription (especially of long recordings) and frame review produce a lot of intermediate output — raw transcript text, tool logs, dozens of candidate frames — that doesn't need to sit in the main conversation. If your environment supports it, do the actual pipeline work in a background/forked subagent that inherits context but keeps that noise out, and have it report back a concise summary when done (paths to the outputs, who's in it, and anything worth double-checking). If no such mechanism is available, just work through the steps below directly and keep your own narration brief.

## Pipeline

1. **Extract audio** from the recording (see `references/transcription-commands.md` for the exact command). Keep this as a separate, short-lived file — no need to keep it around after transcription succeeds.
2. **Sanity-check real content length** before committing to the full file — e.g. silence detection, or spot-checking timestamps near the end. If the tail (or a long lead-in) is dead air, trim the audio to the real content (command in the reference file), and record the discrepancy (file duration vs. actual content duration) in the transcription metadata file.
3. **Transcribe** the real-content portion locally, keeping segment-level timestamps. Pick a model per the platform (Apple Silicon vs. NVIDIA GPU vs. CPU-only) using `references/transcription-commands.md`, honoring whatever speed/accuracy trade-off the user picked.
4. **Produce the transcript artifacts** with `scripts/write_transcripts.py`: it writes a plain raw transcript, a `[HH:MM:SS]` timestamped version, and the structured JSON results, and flags suspected hallucination loops. Then write a short metadata summary (model/settings used, language, duration vs. file length, any confidence caveats, silence-gap or diarization caveats). Match whatever format the vault's existing notes use if there's precedent; otherwise use plain, readable defaults.
5. **Extract candidate frames** if the recording has meaningful visual content (screen share, whiteboard, slides, on-screen text) — scene-change detection plus periodic sampling as a backstop (commands in the reference file). Then **look at the candidate frames yourself** (most coding agents today can read images directly) rather than routing through a separate OCR tool — you'll usually get a more reliable read of on-screen text and context that way. Keep only the frames that are actually informative, give them short descriptive filenames that keep the timestamp prefix (so each frame can be matched to the transcript), and discard the rest. Apply the privacy screening from above here.
6. **Identify participants** from any visible name tags/gallery views plus transcript context (introductions, names used in conversation). Hedge honestly where it's unclear ("appears briefly," "name uncertain — audio renders it as X") rather than guessing confidently.
7. **Write the note itself** — summary, key discussion points, decisions, action items, open questions, and a visual-notes section (if applicable) with the kept frames embedded — matching the depth and structure you learned from existing notes (or the default template). Infer a specific, descriptive title from the actual content rather than a generic one like "Call notes."
8. **Save everything**: the note goes wherever the vault's existing convention (or the user's stated preference) says notes of this kind live; the attachments folder sits alongside it holding the transcript artifacts and kept frames, named to match the note.
9. **If the vault has some kind of running/rolling to-do or follow-up file** that similar notes typically link to, reference it the way existing notes do — but don't edit its contents yourself; just flag in your final report if you think it needs new entries based on what you found.
10. **Report back concisely**: note path, attachments folder path, participants identified (with confidence), the real vs. file duration if they differed, and anything worth the user double-checking (uncertain names/terms, sensitive content you deliberately excluded, discrepancies you noticed).

## Reference files

- `references/note-template.md` — default note structure to fall back on when the vault has no existing precedent to mirror.
- `references/transcription-commands.md` — concrete, ready-to-run commands for audio extraction, silence detection, frame extraction, and local transcription across Apple Silicon, NVIDIA GPU, and CPU-only setups, plus guidance on reusing an existing local environment instead of reinstalling on every run.
- `scripts/transcribe_faster_whisper.py` — faster-whisper transcription (NVIDIA GPU or CPU) that writes the same JSON shape as mlx-whisper.
- `scripts/write_transcripts.py` — turns that JSON into the transcript artifacts and checks for hallucination loops. Standard library only.
