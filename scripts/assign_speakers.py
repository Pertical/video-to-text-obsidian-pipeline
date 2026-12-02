#!/usr/bin/env python3
"""Label transcript segments with speakers from a diarization RTTM file.

RTTM is the standard output of speaker diarization tools (pyannote and
others): one line per speech turn,
  SPEAKER <file> <channel> <start> <duration> <NA> <NA> <speaker> <NA> <NA>

Each Whisper segment gets the speaker whose turns overlap it most, stored
as a "speaker" field; `write_transcripts.py` then prints it in the
transcripts. Segments that overlap no turn are left unlabeled.
Standard library only.

Usage:
  python3 assign_speakers.py <result.json> <diarization.rttm> <out.json> \
      [--names SPEAKER_00=Alex,SPEAKER_01=Sam]
"""
import argparse
import json
from collections import defaultdict


def read_rttm(path):
    turns = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 8 and parts[0] == "SPEAKER":
                start, dur = float(parts[3]), float(parts[4])
                turns.append((start, start + dur, parts[7]))
    return turns


def main():
    p = argparse.ArgumentParser()
    p.add_argument("result_json")
    p.add_argument("rttm")
    p.add_argument("out_json")
    p.add_argument("--names", default="",
                   help="map diarization labels to names, e.g. SPEAKER_00=Alex,SPEAKER_01=Sam")
    args = p.parse_args()

    names = dict(pair.split("=", 1) for pair in args.names.split(",") if "=" in pair)
    turns = read_rttm(args.rttm)
    with open(args.result_json, encoding="utf-8") as f:
        result = json.load(f)

    labeled = 0
    for seg in result.get("segments", []):
        overlap = defaultdict(float)
        for start, end, speaker in turns:
            o = min(seg["end"], end) - max(seg["start"], start)
            if o > 0:
                overlap[speaker] += o
        seg.pop("speaker", None)
        if overlap:
            best = max(overlap, key=overlap.get)
            seg["speaker"] = names.get(best, best)
            labeled += 1

    result["diarization"] = {"rttm": args.rttm, "names": names}
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    total = len(result.get("segments", []))
    print(f"labeled {labeled}/{total} segments; speakers: "
          f"{sorted({names.get(t[2], t[2]) for t in turns})}")


if __name__ == "__main__":
    main()
