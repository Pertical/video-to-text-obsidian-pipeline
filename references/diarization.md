# Optional: speaker labels (diarization)

Whisper doesn't say who is speaking. Without speaker labels, attribution in the note ("Alex will send the numbers") is inferred from context and can be wrong. That's fine for a solo lecture or voice memo; it matters for calls where action items need the right owner.

Diarization is optional and takes one-time setup that only the user can do, so offer it rather than assuming it: "This is a 4-person call; want speaker labels? It needs a free Hugging Face token." If they decline or setup fails, continue without it and say in the metadata that turns are inferred.

## Setup (once, by the user)

`pyannote/speaker-diarization-community-1` runs locally. It needs Python 3.11+, `ffmpeg`, and a Hugging Face account:

1. Accept the model's conditions at <https://hf.co/pyannote/speaker-diarization-community-1>.
2. Create a read token at <https://hf.co/settings/tokens>. Either export it as `HF_TOKEN` or store it with `hf auth login` (which saves it to `~/.cache/huggingface/token`). Don't write the token into notes, scripts, or the vault.
3. Install into its own environment (check for an existing one first): `pip install pyannote.audio`.

**Use only the local `community-1` pipeline.** pyannote also offers `speaker-diarization-precision-2`, which looks like the same API but sends the audio to pyannoteAI's servers. That breaks this skill's no-upload rule; don't use it unless the user explicitly asks.

## Run

Diarize the same (trimmed) `.wav` that was transcribed, and write standard RTTM:

```bash
python3 - "<audio>.wav" "<output dir>/diarization.rttm" <<'EOF'
import os, sys
import torch
from pyannote.audio import Pipeline

audio, rttm = sys.argv[1], sys.argv[2]
pipeline = Pipeline.from_pretrained(
    # None falls back to the token saved by `hf auth login`
    "pyannote/speaker-diarization-community-1", token=os.environ.get("HF_TOKEN")
)
if torch.cuda.is_available():
    pipeline.to(torch.device("cuda"))
output = pipeline(audio)
with open(rttm, "w") as f:
    for turn, speaker in output.speaker_diarization:
        f.write(f"SPEAKER audio 1 {turn.start:.3f} {turn.end - turn.start:.3f} "
                f"<NA> <NA> {speaker} <NA> <NA>\n")
EOF
```

If the user knows the number of speakers, passing `num_speakers=<n>` to `pipeline(...)` usually helps. Diarization on CPU is slower than real time on long files; set expectations, same as for CPU transcription.

## Merge speakers into the transcript

```bash
python3 <skill dir>/scripts/assign_speakers.py "<result>.json" "<output dir>/diarization.rttm" "<result>.speakers.json"
```

This gives each segment the speaker whose turns overlap it most. Then run `write_transcripts.py` on `<result>.speakers.json` instead of `<result>.json`; the transcripts will show `**SPEAKER_00:**` labels.

## Putting names on the labels

The diarizer gives anonymous labels. Map them to people from the transcript: self-introductions, people addressing each other by name, or a visible name tag in a frame at that timestamp. Then rerun with names:

```bash
python3 <skill dir>/scripts/assign_speakers.py "<result>.json" "<output dir>/diarization.rttm" "<result>.speakers.json" \
  --names SPEAKER_00=Alex,SPEAKER_01=Sam
```

Only map a label when the evidence is clear; leave it as `SPEAKER_02` and say so in the note rather than guessing. Diarization itself makes mistakes too, especially with crosstalk and short interjections, so treat it as strong evidence for attribution, not proof.
