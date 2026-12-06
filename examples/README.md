# Example

[`vault/Recordings/`](./vault/Recordings) holds the output of one full run of the skill: a note and its attachments folder (transcripts, transcription metadata, and three kept frames).

The input is a synthetic 64-second screen share of a two-person call, made by [`make_demo_recording.py`](./make_demo_recording.py) (macOS `say` voices, Pillow-rendered slides). It's built to exercise the parts that go wrong on real recordings:

- **Misheard names and terms.** Whisper wrote "Ragunathan", "GVECTOR", "Tomáš", and "helm shot". They were corrected using the spellings on the slides, and the metadata lists each correction.
- **A 40-second stretch where nobody talks.** Without the silence settings, Whisper filled it with invented sentences. With them, nothing was placed there.
- **A sensitive frame.** A terminal briefly prints a `.env` file with a (fake) API key. The frame was excluded, and the note says so.
- **Slides in the same template.** These score only about 0.07 on ffmpeg's scene-change detection, so a fixed 0.3 threshold missed them. (This example's frames were picked with a fixed 0.05 threshold; the skill now uses `scripts/extract_frames.py`, which picks a budget of the biggest changes instead, because real recordings needed very different thresholds.)

To rebuild the input recording (macOS only):

```bash
pip install pillow
python3 make_demo_recording.py /tmp/demo   # writes /tmp/demo/demo-call.mp4
```

The recording itself isn't checked in, because a skill run never copies the source file into the vault.
