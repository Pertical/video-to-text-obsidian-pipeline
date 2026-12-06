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

If `ffmpeg`/`ffprobe` fails with **`moov atom not found`**, the recording was never finalized. The recorder crashed, the machine slept, or the app was force-quit mid-recording, so the `.mov`/`.mp4` index is missing. Nothing in this pipeline can read it. Tell the user rather than retrying. Recovery is sometimes possible with [untrunc](https://github.com/anthwlock/untrunc) plus a healthy recording from the same recorder and settings, but that's their call. Recording to MKV, or OBS's hybrid/fragmented MP4, avoids this in future.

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

Pick based on the platform check above. In all cases, prefer segment-level timestamps in the output.

**Language: Whisper translates when it guesses wrong.** By default, Whisper detects the language once, from the first 30 seconds, and uses it for the whole file. On a real 3-hour meeting that opened with a minute of Chinese small talk and then ran in English, it wrote the *entire* meeting as Chinese translations of the English speech. The output gave no sign of this, and those stretches also produced three hallucination loops. So:

- **faster-whisper:** the bundled script re-detects the language per 30-second window by default (`multilingual=True`). On that meeting this gave verbatim English, kept the Chinese opening as Chinese, had no loops, and ran twice as fast. Pass `--language <code>` only when the whole recording is in one known language.
- **mlx-whisper** has no per-window option. Pass `--language` with the main spoken language. For a recording that really mixes languages, consider the faster-whisper script on CPU, or transcribe the sections separately.
- **Always spot-check:** read a few lines from the start, middle, and end of the transcript. If the text is in a language the participants weren't speaking at that point (frames and context usually make this obvious), it's a translation; redo it with the right language setting.

**Whisper invents text over silence.** In testing, a 40-second pause inside an otherwise normal recording came back as the same made-up sentence repeated 7 times, or as YouTube-outro filler ("Thanks for watching! … Subscribe"). Each path below has a setting that prevents this, and step 4 checks for anything that gets through anyway.

### Apple Silicon (macOS, arm64) → `mlx-whisper`

Fastest, most natural fit — uses Apple's Metal/Neural Engine via MLX instead of emulating CUDA. If `mlx_whisper` isn't already importable in some environment, set one up (a small conda/venv env is fine; check first):

```bash
conda run -n whisper-transcribe python -c "import mlx_whisper" 2>/dev/null || \
  { conda env list | grep -q '^whisper-transcribe ' || conda create -n whisper-transcribe python=3.11 -y; \
    conda run -n whisper-transcribe pip install mlx-whisper; }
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

Use the bundled script, which writes the same JSON shape as mlx-whisper (a venv works as well as conda; check for an existing one first). It needs faster-whisper 1.1 or newer for the `large-v3-turbo` model name and per-window language detection:

```bash
python3 -c "import faster_whisper" 2>/dev/null || pip install "faster-whisper>=1.1"
python3 <skill dir>/scripts/transcribe_faster_whisper.py "<audio>.wav" "<output dir>/result.json" \
  --model large-v3-turbo --device cuda
```

**If it fails with `Library libcublas.so.12 is not found` (or a cuDNN error)**, the GPU is fine; ctranslate2 just can't find CUDA 12 cuBLAS and cuDNN 9. On a machine without a system CUDA toolkit this is the usual case. Install them into the same environment and point the loader at them (note `__path__[0]`: these are namespace packages, so the `__file__`-based snippet you may find online fails):

```bash
pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"
export LD_LIBRARY_PATH=$(python3 -c "import nvidia.cublas.lib, nvidia.cudnn.lib; print(nvidia.cublas.lib.__path__[0] + ':' + nvidia.cudnn.lib.__path__[0])")
```

That's for Linux, where this was tested. On Windows, the same libraries must be on `PATH` instead; see the faster-whisper README's GPU section.

(`--compute-type int8_float16` if VRAM is tight; add `--language <code>` when known.) On an RTX 4070 Ti, large-v3-turbo transcribed a 39-minute meeting in 25 s. The script sets `condition_on_previous_text=False`, turns on faster-whisper's built-in silence filter (`vad_filter`), and prints segments as it goes, so progress is visible on long files. In testing, the silence filter removed all invented text over a pause without losing speech. Pass `--no-vad` only if it's dropping quiet speech, e.g. a faint far-end voice on a call.

### CPU-only fallback (any platform) → `faster-whisper` on CPU

`faster-whisper` on CPU with `int8` (the script's CPU default) is meaningfully faster than the reference `openai-whisper` implementation and works fine as a universal fallback:

```bash
python3 -c "import faster_whisper" 2>/dev/null || pip install "faster-whisper>=1.1"
python3 <skill dir>/scripts/transcribe_faster_whisper.py "<audio>.wav" "<output dir>/result.json" \
  --model large-v3-turbo --device cpu
```

CPU transcription of anything over ~30-45 minutes of real content will be slow (potentially longer than the recording itself) — set expectations with the user accordingly, and lean harder on trimming dead air first. `--model medium` or `small` is a reasonable speed trade on CPU for clear, single-speaker audio.

### Expect lowercase, unpunctuated text on conversational audio

Casual conversation often comes back all lowercase with almost no punctuation ("hello hello oh good morning professor how are you"). On a real 39-minute meeting this happened with every setting tried: turbo and large-v3, with and without the silence filter, and with `condition_on_previous_text` on or off. A punctuated "style" prompt ("Hello, everyone. Let's get started.") brings back some punctuation, but it dropped about 2.5% of the words and produced 64-second segments, so it isn't worth it. The words are right; keep the transcript as is and write the note in normal prose.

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

This writes `Raw Transcript.md`, `Timestamped Transcript.md` (`[HH:MM:SS]` per segment, with speaker labels if you ran `references/diarization.md`), and `Transcription Results.json` (the full results, with timestamps shifted by `--offset` and the offset recorded) into the attachments folder. It prints the segment count, speech span, and language, plus two checks: runs of near-identical segments (decoder loops) and segments with too little non-silent audio to hold their words (under 0.05 s per word; Chinese, Japanese, and Korean characters count as words), which is what text invented over silence looks like. Listen to or skip flagged stretches, keep their content out of the note, and mention them in the metadata. Copy that summary into the `Transcription Metadata` note together with the model/settings and the file-vs-content duration from step 2.

## 5. Extract candidate frames (any platform, needs `ffmpeg`)

```bash
python3 <skill dir>/scripts/extract_frames.py "<input video>" "<frames dir>" [--start <s> --end <s>]
```

Pass `--start`/`--end` with the real-content range from step 2 (the same range you trimmed the audio to); otherwise samples land in the dead lead-in or tail. On a 3-hour recording with a 65-minute dead tail, a third of the samples would have been empty desktop.

The script scores every frame for visual change once (on a downscaled 2 fps copy, so it's fast: about 15 s for a 39-minute 720p recording). It keeps up to 40 of the biggest changes, spaced at least 20 s apart, plus up to 20 evenly spaced samples (samples within 5 s of a kept change are dropped, so short recordings get fewer), and extracts those at full resolution as `scene_HHMMSS.jpg` / `sampled_HHMMSS.jpg`. The timestamps match the `[HH:MM:SS]` in the timestamped transcript. Timestamps are relative to the original file, so a `-ss` trim in step 2 needs no offset here.

It uses a fixed budget instead of a threshold because no single threshold works across recordings. In testing, moving between slides in the same template scored about 0.07, while a real 39-minute screen recording (scrolling documents, a webcam tile, window switches) had 787 frames above 0.05 and 33 above 0.3. Raise `--budget` and `--samples` for long, visually busy recordings (e.g. a 3-hour lecture with many slides); lower `--min-gap` for fast slide decks.

**Review the contact sheets first.** The script also writes `sheet_NN.jpg`: 16 candidates per image in time order, with the matching filenames printed. Skim the sheets, then open only the promising frames at full size. That's about 4 sheet reads instead of 60 single-frame reads for an hour of video. Keep only frames that add information beyond the transcript (slides, equations, tables, documents being discussed, name tags). Give kept frames descriptive names that keep the timestamp prefix (e.g. `001342 Budget slide.jpg`), and discard the rest.

Full-screen recordings capture more than the shared window: the desktop, file browsers, other apps, notifications. Treat all of that as incidental (see the privacy rules in `SKILL.md`).
