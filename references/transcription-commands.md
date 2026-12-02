# Transcription commands, by platform

Detect the platform once, then reuse an existing local environment if one is already set up rather than reinstalling on every run — check before you install anything.

```bash
uname -s   # Darwin / Linux / MINGW*(Windows via Git Bash)
uname -m   # arm64 (Apple Silicon) vs x86_64
nvidia-smi 2>/dev/null && echo "NVIDIA GPU present"
```

## 1. Extract audio (any platform, needs `ffmpeg`)

```bash
ffmpeg -i "<input video>" -vn -ac 1 -ar 16000 -c:a pcm_s16le "<audio>.wav"
```

Mono, 16kHz is what every Whisper variant expects internally anyway — extracting at that rate avoids a resample step and keeps the intermediate file small.

## 2. Check real content length vs. file length

Recorders often get left running. Before transcribing the whole file, check for a long silent tail:

```bash
ffmpeg -i "<audio>.wav" -af silencedetect=noise=-30dB:d=60 -f null - 2>&1 | grep silence
```

Look for a `silence_start` well before the file's actual end with no matching `silence_end` (or one right at EOF) — that's a strong sign the recorder kept running after the real activity ended. Cross-check with a couple of spot-listens or by skimming the transcript's last few real segments once you have it. Only fully re-run steps if you significantly over- or under-trimmed.

To trim, cut the audio to the real content (add a little margin, e.g. 30s) before transcribing. `-ss` drops a dead lead-in; `-t` is the duration to keep from there:

```bash
ffmpeg -i "<audio>.wav" -ss <start seconds> -t <duration seconds> -c copy "<audio>.trimmed.wav"
```

If you used `-ss`, pass the same value as `--offset` to `write_transcripts.py` (step 4) so the transcript's timestamps still line up with the original recording and its frames.

Then log the shorter pauses in the audio you'll actually transcribe. `write_transcripts.py` uses this log to flag text that Whisper placed in silence:

```bash
ffmpeg -i "<audio to transcribe>.wav" -af silencedetect=noise=-30dB:d=2 -f null - 2> "<output dir>/silence.log"
```

## 3. Transcribe locally

Pick based on the platform check above. In all cases, prefer segment-level timestamps in the output, and pass the language (`en`, `zh`, ...) when you know it rather than relying on auto-detection from the first 30 seconds.

**Whisper invents text over silence.** In testing, a 40-second pause inside an otherwise normal recording came back as the same made-up sentence repeated 7 times, or as YouTube-outro filler ("Thanks for watching! … Subscribe"). Each path below has a setting that prevents this, and step 4 checks for anything that gets through anyway.

### Apple Silicon (macOS, arm64) → `mlx-whisper`

Fastest, most natural fit — uses Apple's Metal/Neural Engine via MLX instead of emulating CUDA. If `mlx_whisper` isn't already importable in some environment, set one up (a small conda/venv env is fine; check first):

```bash
python3 -c "import mlx_whisper" 2>/dev/null || \
  (conda create -n whisper-transcribe python=3.11 -y && \
   conda run -n whisper-transcribe pip install mlx-whisper)
```

Transcribe:

```bash
conda run -n whisper-transcribe mlx_whisper "<audio>.wav" \
  --model mlx-community/whisper-large-v3-turbo \
  --condition-on-previous-text False \
  --word-timestamps True --hallucination-silence-threshold 2 \
  --language <code> \
  --output-format json --output-dir "<output dir>"
```

`--hallucination-silence-threshold 2` (which needs `--word-timestamps True`) skips silent gaps longer than 2 seconds when it finds a likely hallucination there. In testing, it removed the invented text over a pause and kept all the real speech.

Swap `mlx-community/whisper-large-v3-turbo` for `mlx-community/whisper-large-v3` for the slower/more-accurate variant if that's what the user picked. Model repo names on the MLX community hub do shift over time — if the given one 404s, search `mlx-community` on Hugging Face for the current `whisper-large-v3*` listing rather than guessing further variants.

**Always pass `--condition-on-previous-text False`.** The default (`True`) feeds each window's output back in as a prompt for the next, and on real recordings this can lock the decoder into a loop — it was observed repeating short phrases like "Thank you." for up to 28 minutes straight *over actual ongoing conversation*, not silence, which is easy to mistake for a quiet stretch if you don't check. Disabling it trades a small amount of cross-window coherence for immunity to this failure mode, which is the right trade for an unattended transcription pipeline. The bundled faster-whisper script sets the same option (`condition_on_previous_text=False`).

**After transcribing, scan for hallucinations before trusting the output.** `write_transcripts.py` (step 4) does this for you: it prints runs of near-identical segments and, with the silence log, text placed in silent audio. A handful of repeats during genuine dead air (silence, hold music) is normal and harmless; dozens of repeats spanning minutes is the loop failure mode above, which can still happen in rare cases even with the flag off. If you see it, cross-check that stretch against the audio's actual volume (real silence vs. the decoder just stuck) before treating the transcript as reliable, and re-run that segment if needed.

The mlx-whisper JSON lands in `<output dir>/<audio basename>.json`; hand that to step 4.

### NVIDIA GPU (Linux/Windows with CUDA) → `faster-whisper`

Use the bundled script, which writes the same JSON shape as mlx-whisper (a venv works as well as conda; check for an existing one first):

```bash
python3 -c "import faster_whisper" 2>/dev/null || pip install faster-whisper
python3 <skill dir>/scripts/transcribe_faster_whisper.py "<audio>.wav" "<output dir>/result.json" \
  --model large-v3-turbo --device cuda
```

(`--compute-type int8_float16` if VRAM is tight; add `--language <code>` when known.) The script sets `condition_on_previous_text=False`, turns on faster-whisper's built-in silence filter (`vad_filter`), and prints segments as it goes, so progress is visible on long files. In testing, the silence filter removed all invented text over a pause without losing speech. Pass `--no-vad` only if it's dropping quiet speech, e.g. a faint far-end voice on a call.

### CPU-only fallback (any platform) → `faster-whisper` on CPU

`faster-whisper` on CPU with `int8` (the script's CPU default) is meaningfully faster than the reference `openai-whisper` implementation and works fine as a universal fallback:

```bash
python3 <skill dir>/scripts/transcribe_faster_whisper.py "<audio>.wav" "<output dir>/result.json" \
  --model large-v3-turbo --device cpu
```

CPU transcription of anything over ~30-45 minutes of real content will be slow (potentially longer than the recording itself) — set expectations with the user accordingly, and lean harder on trimming dead air first. `--model medium` or `small` is a reasonable speed trade on CPU for clear, single-speaker audio.

### Names and jargon: fix them afterward, not with a prompt

Whisper misspells names and terms it hasn't heard ("Ragunathan", "Thomas" for Tomasz, "Gevector" for pgvector). Both tools accept an `--initial-prompt` listing the right spellings, and it does fix them, **but don't use it in this pipeline.** In testing, the prompt made the decoder invent a long run of filler over a pause, and with the silence filter on it merged the whole transcript into a single segment, which loses the timestamps. Instead:

1. Collect the likely names and terms (from the user, the file name, earlier vault notes with the same people or topic, and on-screen text in the frames: slide text and name tags usually have the right spelling).
2. After transcribing, map the misheard forms to the right ones, and use the right spellings in the note. Replacing them in the transcript files is fine too, but only where the context makes it unambiguous (the transcript's "Thomas" might be a different person).
3. List any spellings you're unsure of in the final report.

## 4. Write the transcript artifacts (any platform, standard library only)

```bash
python3 <skill dir>/scripts/write_transcripts.py "<result>.json" "<attachments dir>" \
  --silence-log "<output dir>/silence.log" [--offset <seconds trimmed from start>]
```

This writes `Raw Transcript.md`, `Timestamped Transcript.md` (`[HH:MM:SS]` per segment, with speaker labels if you ran `references/diarization.md`), and `Transcription Results.json` into the attachments folder. It prints the segment count, speech span, and language, plus two checks: runs of near-identical segments (decoder loops) and segments that start in, and mostly sit inside, silent audio. Listen to or skip flagged stretches, keep their content out of the note, and mention them in the metadata. Copy that summary into the `Transcription Metadata` note together with the model/settings and the file-vs-content duration from step 2.

## 5. Extract candidate frames (any platform, needs `ffmpeg` ≥ 5.1)

Scene-change detection catches slide/screen transitions; periodic sampling is a backstop for content that changes gradually (e.g. someone scrolling through a document) or barely at all. Both commands log each frame's timestamp through `showinfo`, and the rename loop puts that timestamp in the filename, so every frame can be matched to the same `[HH:MM:SS]` in the timestamped transcript:

```bash
cd "<frames dir>"

# Scene-change candidates (threshold: see below)
ffmpeg -hide_banner -i "<input video>" -vf "select='gt(scene,<threshold>)',showinfo" -fps_mode vfr scene_%04d.jpg 2> scene.log

# Periodic backstop, one frame every <interval> seconds
ffmpeg -hide_banner -i "<input video>" -vf "fps=1/<interval>,showinfo" sampled_%04d.jpg 2> sampled.log

# Rename to <kind>_HHMMSS.jpg using the logged timestamps
for kind in scene sampled; do
  i=1
  grep -o 'pts_time:[0-9.]*' "$kind.log" | cut -d: -f2 | while read -r t; do
    s=${t%.*}
    mv "$(printf '%s_%04d.jpg' "$kind" "$i")" \
       "$(printf '%s_%02d%02d%02d.jpg' "$kind" $((s/3600)) $((s%3600/60)) $((s%60)))"
    i=$((i+1))
  done
done
```

**Pick the scene threshold by content.** The score is how much the whole picture changed, so moving from one slide to the next in the same template scores low: about 0.06–0.08 in testing, with the same white background and title position. A threshold of 0.3 missed every slide change and caught only a switch to a dark terminal window.

- Slides, screen shares, documents: `0.05`.
- Camera video (lecture hall, webcam): `0.3`. Lower thresholds pick up people moving.

If you get hundreds of candidates (a busy screen, a video playing inside the share), raise the threshold step by step; if a section you know had visual changes produced none, lower it.

**Pick the sampling interval by length**, aiming for about 30–40 sampled frames: roughly the duration in seconds divided by 40, kept between 10 and 120 seconds (e.g. 60 s for a 40-minute recording).

If the recording was trimmed with `-ss` in step 2, these timestamps are already relative to the original file, so no offset is needed here. On ffmpeg older than 5.1, use `-vsync vfr` in place of `-fps_mode vfr`.

Review the candidates yourself (read the images directly) and keep only the informative ones — don't keep every extracted frame. When renaming kept frames to descriptive names, keep the timestamp (e.g. `001342 Budget slide.jpg`) so the note can cite the moment.
