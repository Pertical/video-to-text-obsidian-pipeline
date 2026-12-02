# Default note template

Use this only when the vault has no existing notes of a similar kind to mirror. If it does, prefer matching those exactly over this template — this is a reasonable fallback, not a house style to impose.

Fill in every placeholder in `<angle brackets>`. Drop any section that has nothing to say (e.g. no visual content → skip "Visual notes") rather than leaving it as an empty header.

```markdown
---
date: <YYYY-MM-DD>
type: recording-session
source: "<recording file name, used to spot re-runs of the same file>"
participants: [<Name 1>, <Name 2 (role, if useful)>, "<uncertain name — hedge here>"]
tags: [<topic tags relevant to the content>]
---
# <YYYY-MM-DD> - <specific, descriptive title drawn from the actual content>

## Follow-ups
- <link to the vault's existing running to-do/follow-up note, if one exists and this kind of note usually links it>
- <anything carried over from a previous related recording/note, if applicable>

## Summary
<A dense paragraph or two — what this recording was, who was in it, what the throughline was, and what it resolved or left open. Written so someone who wasn't there can get the gist in 30 seconds.>

## Key discussion points

### <Topic 1>
- <Specific claims, decisions, numbers, quotes — attributed to a participant where it matters. Prefer concrete detail over vague paraphrase.> `[HH:MM:SS]`

### <Topic 2>
- ...

## Decisions / working assumptions
- <Anything explicitly decided or assumed going forward, stated as a fact the reader can rely on.> `[HH:MM:SS]`

## Action items
- [ ] <Owner>: <specific, checkable task> `[HH:MM:SS]`
- [ ] ...

## Open questions
- <Anything left genuinely unresolved — don't invent resolution that wasn't in the recording.>

## Visual notes
<Only if the recording had meaningful visual content — screen share, whiteboard, slides, on-screen text worth citing. Embed only the frames that add real information; describe what's shown in a sentence per frame. Skip entirely for audio-only recordings.>

![[<attachments-folder-name>/<HHMMSS descriptive frame filename>.jpg]]
<One-sentence caption: what this frame shows and why it's here.> `[HH:MM:SS]`

## Appendix
- Raw transcript: [[<attachments-folder-name>/Raw Transcript]]
- Timestamped transcript: [[<attachments-folder-name>/Timestamped Transcript]]
- Transcription metadata: [[<attachments-folder-name>/Transcription Metadata]]
- Source recording: `<local file path>` — not uploaded anywhere
- Note on duration: <if the file's duration differs from the actual content length, say so here, e.g. "recording ran 2h10m; real content ends at 47m, remainder is silence">
- Transcription model/settings: <e.g. "mlx-whisper, large-v3-turbo, Apple Silicon; no speaker diarization — turns are inferred from context and may be mis-attributed">
- Timestamps: `[HH:MM:SS]` marks refer to the Timestamped Transcript and to the source recording
```

## Notes on filling this in

- **Title**: make it specific to the actual content ("Budget Review — Q3 Overrun and Hiring Freeze Decision"), never generic ("Meeting Notes" / "Call Summary").
- **participants**: use `"<uncertain>"` hedges rather than a confident wrong guess — e.g. `"Alex (name from audio only, unconfirmed)"`.
- **tags**: pull from the actual topics discussed, not generic boilerplate like `[recording]` or `[notes]`.
- **Action items**: only include things actually said or implied in the recording — don't invent follow-up tasks.
- **Timestamps**: cite where a point, decision, or action item comes from, using the time from the Timestamped Transcript. One timestamp per bullet is enough; skip it for the Summary.
- Keep the tone factual and dense. This note exists to be searched and skimmed later, not to read as a narrative.
