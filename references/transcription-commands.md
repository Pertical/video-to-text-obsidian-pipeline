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

**After transcribing, scan for hallucination loops before trusting the output**: look for runs of many consecutive segments with identical or near-identical text. A handful of repeats during genuine dead air (silence, hold music) is normal and harmless; dozens of repeats spanning minutes is the loop failure mode above, even with the flag off in rare cases — if you see it, cross-check that stretch against the audio's actual volume (real silence vs. the decoder just stuck) before treating the transcript as reliable, and re-run that segment if needed.

### NVIDIA GPU (Linux/Windows with CUDA) → `faster-whisper`

```bash
pip install faster-whisper
python3 - <<'EOF'
from faster_whisper import WhisperModel
model = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
segments, info = model.transcribe("<audio>.wav", word_timestamps=True, condition_on_previous_text=False)
for seg in segments:
    print(f"[{seg.start:.2f}-{seg.end:.2f}] {seg.text}")
EOF
```

(`compute_type="int8_float16"` if VRAM is tight.)

### CPU-only fallback (any platform) → `faster-whisper` on CPU, or `openai-whisper`

`faster-whisper` on CPU with `int8` is meaningfully faster than the reference `openai-whisper` implementation and works fine as a universal fallback:

```bash
pip install faster-whisper
python3 - <<'EOF'
from faster_whisper import WhisperModel
model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
segments, info = model.transcribe("<audio>.wav", word_timestamps=True, condition_on_previous_text=False)
EOF
```

CPU transcription of anything over ~30-45 minutes of real content will be slow (potentially longer than the recording itself) — set expectations with the user accordingly, and lean harder on trimming dead air first.

## 4. Extract candidate frames (any platform, needs `ffmpeg`)

Scene-change detection catches slide/screen transitions; periodic sampling is a backstop for content that changes gradually (e.g. someone scrolling through a document) or barely at all:

```bash
# Scene-change candidates
ffmpeg -i "<input video>" -vf "select='gt(scene,0.3)'" -vsync vfr "<frames dir>/scene_%04d.jpg"

# Periodic backstop, e.g. one frame per 2 minutes
ffmpeg -i "<input video>" -vf "fps=1/120" "<frames dir>/sampled_%04d.jpg"
```

Lower the `scene,0.3` threshold (e.g. `0.15`) if a mostly-static screen share produces too few candidates; raise it if a busy screen produces too many near-duplicates. Review the candidates yourself (read the images directly) and keep only the informative ones — don't keep every extracted frame.
