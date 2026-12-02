#!/usr/bin/env python3
"""Turn a Whisper-style JSON result into the note's transcript artifacts.

Reads the JSON written by mlx-whisper (`--output-format json`) or by
`transcribe_faster_whisper.py`, and writes into <attachments dir>:

  Raw Transcript.md          plain text, one paragraph per segment
  Timestamped Transcript.md  [HH:MM:SS] per segment (with speaker, if labeled)
  Transcription Results.json copy of the input (structured results)

It also flags likely hallucinations so they can be checked and noted in
the metadata: runs of near-identical segments (decoder loops) and, given
an ffmpeg silencedetect log, text placed where the audio is silent.
Standard library only.

Usage:
  python3 write_transcripts.py <result.json> <attachments dir> \
      [--offset SECONDS] [--silence-log silence.log]

--offset shifts every timestamp, for when the audio was trimmed and
transcription started partway into the recording.
--silence-log is the stderr of
  ffmpeg -i <audio>.wav -af silencedetect=noise=-30dB:d=2 -f null -
run on the same audio that was transcribed (so before --offset applies).
"""
import argparse
import json
import os
import re
import shutil

LOOP_MIN_SEGMENTS = 4     # this many near-identical segments in a row...
LOOP_MIN_SECONDS = 15.0   # ...spanning at least this long gets flagged
SILENT_FRACTION = 0.8     # segments at least this much inside silence get flagged


def hms(seconds):
    s = int(seconds)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def label(segment):
    return f"**{segment['speaker']}:** " if segment.get("speaker") else ""


def normalize(text):
    return re.sub(r"[^\w]+", " ", text.lower()).strip()


def find_loops(segments):
    loops = []
    i = 0
    while i < len(segments):
        key = normalize(segments[i]["text"])
        j = i
        while j + 1 < len(segments) and normalize(segments[j + 1]["text"]) == key:
            j += 1
        count = j - i + 1
        span = segments[j]["end"] - segments[i]["start"]
        if key and count >= LOOP_MIN_SEGMENTS and span >= LOOP_MIN_SECONDS:
            loops.append((segments[i]["start"], segments[j]["end"], count,
                          segments[i]["text"].strip()))
        i = j + 1
    return loops


def read_silences(path):
    """Parse (start, end) silent intervals from an ffmpeg silencedetect log."""
    silences, start = [], None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.search(r"silence_start: (-?[\d.]+)", line)
            if m:
                start = float(m.group(1))
            m = re.search(r"silence_end: ([\d.]+)", line)
            if m and start is not None:
                silences.append((start, float(m.group(1))))
                start = None
    if start is not None:  # silence runs to end of file
        silences.append((start, float("inf")))
    return silences


def find_text_in_silence(segments, silences, offset):
    flagged = []
    for s in segments:
        start, end = s["start"] - offset, s["end"] - offset
        length = max(end - start, 1e-6)
        silent = sum(max(0.0, min(end, b) - max(start, a)) for a, b in silences)
        # Also require the segment to start in silence: real speech whose end
        # timestamp overshoots into a following pause shouldn't be flagged.
        starts_silent = any(a + 0.5 <= start < b for a, b in silences)
        if starts_silent and silent / length >= SILENT_FRACTION:
            flagged.append(s)
    return flagged


def main():
    p = argparse.ArgumentParser()
    p.add_argument("result_json")
    p.add_argument("out_dir")
    p.add_argument("--offset", type=float, default=0.0)
    p.add_argument("--silence-log", default=None)
    args = p.parse_args()

    with open(args.result_json, encoding="utf-8") as f:
        result = json.load(f)
    segments = [
        {"start": s["start"] + args.offset, "end": s["end"] + args.offset,
         "text": s["text"], "speaker": s.get("speaker")}
        for s in result.get("segments", [])
        if s.get("text", "").strip()
    ]

    os.makedirs(args.out_dir, exist_ok=True)
    with open(os.path.join(args.out_dir, "Raw Transcript.md"), "w", encoding="utf-8") as f:
        f.write("\n\n".join(label(s) + s["text"].strip() for s in segments) + "\n")
    with open(os.path.join(args.out_dir, "Timestamped Transcript.md"), "w", encoding="utf-8") as f:
        for s in segments:
            f.write(f"[{hms(s['start'])}] {label(s)}{s['text'].strip()}\n")
    results_path = os.path.join(args.out_dir, "Transcription Results.json")
    if os.path.abspath(args.result_json) != os.path.abspath(results_path):
        shutil.copyfile(args.result_json, results_path)

    print(f"segments: {len(segments)}")
    if segments:
        print(f"speech span: {hms(segments[0]['start'])} - {hms(segments[-1]['end'])}")
    print(f"language: {result.get('language', 'unknown')}")
    speakers = sorted({s["speaker"] for s in segments if s.get("speaker")})
    if speakers:
        print(f"speakers: {speakers}")
    loops = find_loops(segments)
    if loops:
        print("POSSIBLE HALLUCINATION LOOPS (check against the audio):")
        for start, end, count, text in loops:
            print(f"  {hms(start)}-{hms(end)}: {count}x {text!r}")
    else:
        print("no hallucination loops detected")
    if args.silence_log:
        flagged = find_text_in_silence(segments, read_silences(args.silence_log), args.offset)
        if flagged:
            print("TEXT IN SILENT AUDIO (likely hallucinated; check and drop from the note):")
            for s in flagged:
                print(f"  [{hms(s['start'])}] {s['text'].strip()!r}")
        else:
            print("no text found in silent stretches")


if __name__ == "__main__":
    main()
