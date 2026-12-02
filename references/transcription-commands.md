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

## 3. Transcribe locally

Pick based on the platform check above. In all cases, prefer segment-level timestamps in the output.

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
  --output-format json --output-dir "<output dir>"
```

Swap `mlx-community/whisper-large-v3-turbo` for `mlx-community/whisper-large-v3` for the slower/more-accurate variant if that's what the user picked. Model repo names on the MLX community hub do shift over time — if the given one 404s, search `mlx-community` on Hugging Face for the current `whisper-large-v3*` listing rather than guessing further variants.

**Always pass `--condition-on-previous-text False`.** The default (`True`) feeds each window's output back in as a prompt for the next, and on real recordings this can lock the decoder into a loop — it was observed repeating short phrases like "Thank you." for up to 28 minutes straight *over actual ongoing conversation*, not silence, which is easy to mistake for a quiet stretch if you don't check. Disabling it trades a small amount of cross-window coherence for immunity to this failure mode, which is the right trade for an unattended transcription pipeline. This same flag exists in `faster-whisper` (`condition_on_previous_text=False` in the Python calls below) and is worth setting there too.

**After transcribing, scan for hallucination loops before trusting the output.** `write_transcripts.py` (step 4) does this for you and prints any long runs of near-identical segments. A handful of repeats during genuine dead air (silence, hold music) is normal and harmless; dozens of repeats spanning minutes is the loop failure mode above, which can still happen in rare cases even with the flag off. If you see it, cross-check that stretch against the audio's actual volume (real silence vs. the decoder just stuck) before treating the transcript as reliable, and re-run that segment if needed.

The mlx-whisper JSON lands in `<output dir>/<audio basename>.json`; hand that to step 4.

### NVIDIA GPU (Linux/Windows with CUDA) → `faster-whisper`

Use the bundled script, which writes the same JSON shape as mlx-whisper (a venv works as well as conda; check for an existing one first):

```bash
python3 -c "import faster_whisper" 2>/dev/null || pip install faster-whisper
python3 <skill dir>/scripts/transcribe_faster_whisper.py "<audio>.wav" "<output dir>/result.json" \
  --model large-v3-turbo --device cuda
```

(`--compute-type int8_float16` if VRAM is tight.) The script sets `condition_on_previous_text=False` and prints segments as it goes, so progress is visible on long files.

### CPU-only fallback (any platform) → `faster-whisper` on CPU

`faster-whisper` on CPU with `int8` (the script's CPU default) is meaningfully faster than the reference `openai-whisper` implementation and works fine as a universal fallback:

```bash
python3 <skill dir>/scripts/transcribe_faster_whisper.py "<audio>.wav" "<output dir>/result.json" \
  --model large-v3-turbo --device cpu
```

CPU transcription of anything over ~30-45 minutes of real content will be slow (potentially longer than the recording itself) — set expectations with the user accordingly, and lean harder on trimming dead air first. `--model medium` or `small` is a reasonable speed trade on CPU for clear, single-speaker audio.

## 4. Write the transcript artifacts (any platform, standard library only)

```bash
python3 <skill dir>/scripts/write_transcripts.py "<result>.json" "<attachments dir>" [--offset <seconds trimmed from start>]
```

This writes `Raw Transcript.md`, `Timestamped Transcript.md` (`[HH:MM:SS]` per segment), and `Transcription Results.json` into the attachments folder, and prints the segment count, speech span, language, and any suspected hallucination loops. Copy that summary into the `Transcription Metadata` note together with the model/settings and the file-vs-content duration from step 2.

## 5. Extract candidate frames (any platform, needs `ffmpeg` ≥ 5.1)

Scene-change detection catches slide/screen transitions; periodic sampling is a backstop for content that changes gradually (e.g. someone scrolling through a document) or barely at all. Both commands log each frame's timestamp through `showinfo`, and the rename loop puts that timestamp in the filename, so every frame can be matched to the same `[HH:MM:SS]` in the timestamped transcript:

```bash
cd "<frames dir>"

# Scene-change candidates
ffmpeg -hide_banner -i "<input video>" -vf "select='gt(scene,0.3)',showinfo" -fps_mode vfr scene_%04d.jpg 2> scene.log

# Periodic backstop, e.g. one frame per 2 minutes
ffmpeg -hide_banner -i "<input video>" -vf "fps=1/120,showinfo" sampled_%04d.jpg 2> sampled.log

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

If the recording was trimmed with `-ss` in step 2, these timestamps are already relative to the original file, so no offset is needed here. Lower the `scene,0.3` threshold (e.g. `0.15`) if a mostly-static screen share produces too few candidates; raise it if a busy screen produces too many near-duplicates. On ffmpeg older than 5.1, use `-vsync vfr` in place of `-fps_mode vfr`.

Review the candidates yourself (read the images directly) and keep only the informative ones — don't keep every extracted frame. When renaming kept frames to descriptive names, keep the timestamp (e.g. `001342 Budget slide.jpg`) so the note can cite the moment.
