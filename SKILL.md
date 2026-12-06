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
- **Actively screen out incidental sensitive content** even if it appears in the raw footage: passwords/password-manager UIs, private messages/DMs unrelated to the recorded activity, financial account details, health/legal/immigration status screens, government ID numbers, on-screen credentials or API keys. Full-screen recordings also catch the desktop, file browser listings, other apps (chat or AI-assistant windows, email), and notifications; treat those as incidental too and keep them out of the note. If such content appears in a frame you'd otherwise embed, either exclude that frame entirely or describe the surrounding context in prose without including the sensitive detail — don't embed the image. Say in the note (or your final report to the user) that you did this, so nothing sensitive is silently lost without a trace.
- **Redact rather than transcribe verbatim** anything a participant explicitly says is off the record, if that's identifiable in the audio.
- **Personal matters that come up in conversation** (visa or immigration status, pay, health, family) are a judgement call, not an automatic cut. If they're the user's own, follow what the vault already does: if past notes record them, record them briefly and factually; if there's no precedent, keep it to a line and mention it in your report. Keep third parties' personal details to the minimum the note needs.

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
- **Names, jargon, and language.** Whisper misspells names and domain terms it hasn't heard. Gather the likely ones (from the user, the file name, earlier vault notes with the same people or topic, and later on-screen text such as slides and name tags in the frames) so you can correct them afterward. Don't feed them to Whisper as an initial prompt; that destabilizes transcription (details in `references/transcription-commands.md`). On language: Whisper guesses it once from the first 30 seconds and silently *translates* everything else if it guesses wrong, which is easy to trigger with an opening chat in another language. Use per-window detection (the default in the bundled faster-whisper script) or set the language explicitly; see the reference file.
- **Speaker labels**, if several people are talking and it matters who said what (e.g. who owns an action item). This is optional and needs one-time setup by the user; see `references/diarization.md`. Without it, attribution is inferred from context, and the note should say so.
- **Whether the recording is longer than the actual content.** Screen/video recorders are often left running after the real activity ends. Before committing to processing the whole file, do a quick check (silence detection, or spot-checking a few timestamps) rather than assuming the file duration equals the content duration — flag any mismatch you find rather than silently processing dead air, and note the discrepancy in the output.

### 3. Prefer running the heavy lifting out of the main conversation

Transcription (especially of long recordings) and frame review produce a lot of intermediate output — raw transcript text, tool logs, dozens of candidate frames — that doesn't need to sit in the main conversation. If your environment supports it, do the actual pipeline work in a background/forked subagent that inherits context but keeps that noise out, and have it report back a concise summary when done (paths to the outputs, who's in it, and anything worth double-checking). If no such mechanism is available, just work through the steps below directly and keep your own narration brief.

## Pipeline

1. **Extract audio** from the recording (see `references/transcription-commands.md` for the exact command). If the file won't open (e.g. `moov atom not found`, a recording that was never finalized), stop and tell the user; the reference file covers what they can do. Keep this as a separate, short-lived file — no need to keep it around after transcription succeeds.
2. **Sanity-check real content length** before committing to the full file — e.g. silence detection, or spot-checking timestamps near the end. If the tail (or a long lead-in) is dead air, trim the audio to the real content (command in the reference file), and record the discrepancy (file duration vs. actual content duration) in the transcription metadata file.
3. **Transcribe** the real-content portion locally, keeping segment-level timestamps. Pick a model per the platform (Apple Silicon vs. NVIDIA GPU vs. CPU-only) using `references/transcription-commands.md`, honoring whatever speed/accuracy trade-off the user picked, and pass the language from above. If the user set up speaker labels, run diarization now too (`references/diarization.md`).
4. **Produce the transcript artifacts** with `scripts/write_transcripts.py`: it writes a plain raw transcript, a `[HH:MM:SS]` timestamped version, and the structured JSON results, and flags likely hallucinations (repeat loops, and text placed in silent audio). Correct misheard names and terms using the list you gathered. Then spot-check the start, middle, and end of the transcript to confirm it's in the language actually spoken there, not a translation. Then write a short metadata summary (model/settings used, language, duration vs. file length, any confidence caveats, silence-gap or diarization caveats). Match whatever format the vault's existing notes use if there's precedent; otherwise use plain, readable defaults.
5. **Extract candidate frames** if the recording has meaningful visual content (screen share, whiteboard, slides, on-screen text) — run `scripts/extract_frames.py` (pass `--start`/`--end` with the real-content range from step 2), which picks a fixed budget of the biggest visual changes plus periodic samples and writes contact sheets. Skim the contact sheets first, then open promising frames at full size. **Look at the frames yourself** (most coding agents today can read images directly) rather than routing through a separate OCR tool — you'll usually get a more reliable read of on-screen text and context that way. Keep only the frames that are actually informative, give them short descriptive filenames that keep the timestamp prefix (so each frame can be matched to the transcript), and discard the rest. Apply the privacy screening from above here. On-screen text is also the best source for correcting misheard names, paper titles, and terms in the transcript.
6. **Identify participants** from any visible name tags/gallery views plus transcript context (introductions, names used in conversation). Hedge honestly where it's unclear ("appears briefly," "name uncertain — audio renders it as X") rather than guessing confidently.
7. **Write the note itself** — summary, key discussion points, decisions, action items, open questions, and a visual-notes section (if applicable) with the kept frames embedded — matching the depth and structure you learned from existing notes (or the default template). Infer a specific, descriptive title from the actual content rather than a generic one like "Call notes."
   - **Cite the moment.** End key points, decisions, and action items with the `[HH:MM:SS]` from the timestamped transcript, so the reader can check a claim or jump to it. Kept frames already carry their timestamp in the filename.
   - **Long recordings.** An hour of speech is roughly 8,000–10,000 words. Don't skim the start and extrapolate. Read the timestamped transcript in time-ordered chunks of about 15–20 minutes; for each chunk, write down topics, claims, decisions, and action items with their timestamps; then write the note from those chunk notes, merging topics that come up more than once. The chunk notes are scratch work; don't save them to the vault.
8. **Save everything**: the note goes wherever the vault's existing convention (or the user's stated preference) says notes of this kind live; the attachments folder sits alongside it holding the transcript artifacts and kept frames, named to match the note.
9. **If the vault has some kind of running/rolling to-do or follow-up file** that similar notes typically link to, reference it the way existing notes do — but don't edit its contents yourself; just flag in your final report if you think it needs new entries based on what you found.
10. **Report back concisely**: note path, attachments folder path, participants identified (with confidence), the real vs. file duration if they differed, and anything worth the user double-checking (uncertain names/terms, sensitive content you deliberately excluded, discrepancies you noticed).

## Scope and re-runs

- **Local files only.** If the user gives a URL (YouTube, a Zoom cloud link, etc.), say this skill works on a local file. If they download it themselves, it's a normal local recording from there.
- **Don't create duplicates.** Before writing, check whether the vault already has a note for this recording (search for the source file name, which the note's `source` field records, or a note with the same date and topic). If one exists, ask whether to update it or make a new one. Never overwrite a note the user may have edited without asking.
- **Reuse earlier work.** If transcript artifacts for the same file already exist and the user didn't ask for a different model or settings, reuse them instead of transcribing again.
- **Several recordings at once.** Process them one at a time, each with its own note and attachments folder, and give one combined report at the end.

## Reference files

- `references/note-template.md` — default note structure to fall back on when the vault has no existing precedent to mirror.
- `references/diarization.md` — optional speaker labels with a local pyannote pipeline.
- `references/transcription-commands.md` — concrete, ready-to-run commands for audio extraction, silence detection, frame extraction, and local transcription across Apple Silicon, NVIDIA GPU, and CPU-only setups, plus guidance on reusing an existing local environment instead of reinstalling on every run.
- `scripts/transcribe_faster_whisper.py` — faster-whisper transcription (NVIDIA GPU or CPU) that writes the same JSON shape as mlx-whisper.
- `scripts/extract_frames.py` — picks and extracts candidate frames (budgeted scene changes plus periodic samples, named by timestamp) and builds contact sheets for quick review. Standard library + ffmpeg.
- `scripts/assign_speakers.py` — merges diarization output (RTTM) into the transcript JSON as speaker labels. Standard library only.
- `scripts/write_transcripts.py` — turns that JSON into the transcript artifacts and flags likely hallucinations (repeat loops, text in silent audio). Standard library only.
