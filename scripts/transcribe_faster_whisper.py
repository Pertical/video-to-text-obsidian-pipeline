#!/usr/bin/env python3
"""Transcribe audio with faster-whisper and write Whisper-style JSON.

The output has the same shape as mlx-whisper's `--output-format json`
({"text", "language", "segments": [{"start", "end", "text"}, ...]}), so
`write_transcripts.py` can turn either one into the vault artifacts.

Usage:
  python3 transcribe_faster_whisper.py <audio.wav> <out.json> \
      [--model large-v3-turbo] [--device cuda|cpu] [--compute-type float16|int8_float16|int8]
      [--language en] [--single-language] [--no-vad]
"""
import argparse
import json

from faster_whisper import WhisperModel


def main():
    p = argparse.ArgumentParser()
    p.add_argument("audio")
    p.add_argument("out_json")
    p.add_argument("--model", default="large-v3-turbo")
    p.add_argument("--device", default="cuda", choices=["cuda", "cpu"])
    p.add_argument("--compute-type", default=None,
                   help="default: float16 on cuda, int8 on cpu")
    p.add_argument("--language", default=None, help="e.g. en; default: auto-detect")
    p.add_argument("--single-language", action="store_true",
                   help="detect the language once from the start instead of per window")
    p.add_argument("--no-vad", action="store_true",
                   help="disable the silence filter (keep it on unless it drops quiet speech)")
    args = p.parse_args()

    compute_type = args.compute_type or ("float16" if args.device == "cuda" else "int8")
    model = WhisperModel(args.model, device=args.device, compute_type=compute_type)
    # condition_on_previous_text=False avoids decoder hallucination loops,
    # vad_filter skips silence, where Whisper tends to invent text, and
    # multilingual re-detects the language per window: detecting it once from
    # the opening small talk made Whisper translate a whole English meeting
    # into Chinese. See references/transcription-commands.md.
    segments, info = model.transcribe(
        args.audio,
        language=args.language,
        multilingual=args.language is None and not args.single_language,
        condition_on_previous_text=False,
        vad_filter=not args.no_vad,
    )

    out_segments = []
    for seg in segments:  # generator: transcription happens while iterating
        out_segments.append({"start": seg.start, "end": seg.end, "text": seg.text})
        print(f"[{seg.start:8.2f}] {seg.text.strip()}", flush=True)

    result = {
        "text": "".join(s["text"] for s in out_segments),
        "language": info.language,
        "language_probability": info.language_probability,
        "duration": info.duration,
        "model": args.model,
        "vad_filter": not args.no_vad,
        "multilingual": args.language is None and not args.single_language,
        "segments": out_segments,
    }
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
