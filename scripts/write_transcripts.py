#!/usr/bin/env python3
"""Turn a Whisper-style JSON result into the note's transcript artifacts.

Reads the JSON written by mlx-whisper (`--output-format json`) or by
`transcribe_faster_whisper.py`, and writes into <attachments dir>:

  Raw Transcript.md          plain text, one paragraph per segment
  Timestamped Transcript.md  [HH:MM:SS] per segment
  Transcription Results.json copy of the input (structured results)

It also scans for hallucination loops (long runs of near-identical
segments) and prints any it finds, so they can go into the metadata note.
Standard library only.

Usage:
  python3 write_transcripts.py <result.json> <attachments dir> [--offset SECONDS]

--offset shifts every timestamp, for when the audio was trimmed and
transcription started partway into the recording.
"""
import argparse
import json
import os
import re
import shutil

LOOP_MIN_SEGMENTS = 8     # this many near-identical segments in a row...
LOOP_MIN_SECONDS = 60.0   # ...spanning at least this long gets flagged


def hms(seconds):
    s = int(seconds)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("result_json")
    p.add_argument("out_dir")
    p.add_argument("--offset", type=float, default=0.0)
    args = p.parse_args()

    with open(args.result_json, encoding="utf-8") as f:
        result = json.load(f)
    segments = [
        {"start": s["start"] + args.offset, "end": s["end"] + args.offset,
         "text": s["text"]}
        for s in result.get("segments", [])
        if s.get("text", "").strip()
    ]

    os.makedirs(args.out_dir, exist_ok=True)
    with open(os.path.join(args.out_dir, "Raw Transcript.md"), "w", encoding="utf-8") as f:
        f.write("\n\n".join(s["text"].strip() for s in segments) + "\n")
    with open(os.path.join(args.out_dir, "Timestamped Transcript.md"), "w", encoding="utf-8") as f:
        for s in segments:
            f.write(f"[{hms(s['start'])}] {s['text'].strip()}\n")
    results_path = os.path.join(args.out_dir, "Transcription Results.json")
    if os.path.abspath(args.result_json) != os.path.abspath(results_path):
        shutil.copyfile(args.result_json, results_path)

    print(f"segments: {len(segments)}")
    if segments:
        print(f"speech span: {hms(segments[0]['start'])} - {hms(segments[-1]['end'])}")
    print(f"language: {result.get('language', 'unknown')}")
    loops = find_loops(segments)
    if loops:
        print("POSSIBLE HALLUCINATION LOOPS (check against the audio):")
        for start, end, count, text in loops:
            print(f"  {hms(start)}-{hms(end)}: {count}x {text!r}")
    else:
        print("no hallucination loops detected")


if __name__ == "__main__":
    main()
