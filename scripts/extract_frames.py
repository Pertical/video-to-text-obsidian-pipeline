#!/usr/bin/env python3
"""Pick and extract a reviewable set of candidate frames from a recording.

A fixed scene-change threshold doesn't work across recordings: same-template
slide changes score ~0.07, while scrolling a document or a webcam tile
produces hundreds of changes above that. So this scores every frame once,
then keeps a fixed budget of the biggest changes (spaced apart) plus
periodic samples, and extracts just those at full resolution.

Writes into <frames dir>:
  scene_HHMMSS.jpg / sampled_HHMMSS.jpg   candidate frames
  sheet_NN.jpg                            contact sheets, 4x4 tiles in time order
and prints which timestamps are on each sheet, so the sheets can be
skimmed first and only promising frames opened at full size.

Needs ffmpeg/ffprobe on PATH. Standard library only.

Usage:
  python3 extract_frames.py <video> <frames dir> [--budget 40] [--min-gap 20] [--samples 20]
      [--start SECONDS] [--end SECONDS]

--start/--end limit picks to the real content (same range as the trimmed
audio), so samples don't land in a recorder's dead lead-in or tail.
"""
import argparse
import os
import re
import subprocess
import sys

SHEET_COLS, SHEET_ROWS = 4, 4


def hms(seconds, sep=""):
    s = int(seconds)
    return f"{s // 3600:02d}{sep}{s % 3600 // 60:02d}{sep}{s % 60:02d}"


def scene_scores(video):
    """(time, score) for every frame, scored at 2 fps on a downscaled copy."""
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-an", "-vf",
         "fps=2,scale=320:-2,select='gte(scene,0)',metadata=print", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace")
    scores, t = [], None
    for line in proc.stderr.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            t = float(m.group(1))
        m = re.search(r"lavfi\.scene_score=([\d.]+)", line)
        if m and t is not None:
            scores.append((t, float(m.group(1))))
            t = None
    return scores


def pick(scores, start, end, budget, min_gap, samples):
    scores = [(t, score) for t, score in scores if start <= t <= end]
    scenes = []
    for t, score in sorted(scores, key=lambda x: -x[1]):
        if len(scenes) >= budget or score <= 0:
            break
        if all(abs(t - c) >= min_gap for c in scenes):
            scenes.append(t)
    # Periodic samples catch slow changes (scrolling, gradual edits)
    # and stretches where nothing scores high. They only need to stay
    # clear of scene picks, not of each other.
    step = (end - start) / (samples + 1)
    sampled = [start + i * step for i in range(1, samples + 1)]
    sampled = [t for t in sampled if all(abs(t - c) >= min_gap / 4 for c in scenes)]
    return sorted([(t, "scene") for t in scenes] + [(t, "sampled") for t in sampled])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("out_dir")
    p.add_argument("--budget", type=int, default=40, help="max scene-change frames")
    p.add_argument("--min-gap", type=float, default=20.0, help="seconds between scene frames")
    p.add_argument("--samples", type=int, default=20, help="evenly spaced frames")
    p.add_argument("--start", type=float, default=0.0, help="ignore frames before this second")
    p.add_argument("--end", type=float, default=None, help="ignore frames after this second")
    args = p.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    scores = scene_scores(args.video)
    if not scores:
        sys.exit(f"no video frames found in {args.video} (audio-only, or under half a second?); skip frame extraction")
    # The last scored frame is where the video stream really ends; the
    # container duration can be longer (audio outlasting video) or missing.
    total = scores[-1][0]
    end = min(args.end, total) if args.end is not None else total
    chosen = pick(scores, args.start, end, args.budget, args.min_gap, args.samples)

    paths = []
    for t, kind in chosen:
        path = os.path.join(args.out_dir, f"{kind}_{hms(t)}.jpg")
        if path in paths:  # two picks in the same second
            continue
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}",
             "-i", args.video, "-frames:v", "1", "-q:v", "3", path])
        if os.path.exists(path):
            paths.append(path)
        else:
            print(f"warning: no frame at {hms(t, ':')}, skipped", file=sys.stderr)

    per_sheet = SHEET_COLS * SHEET_ROWS
    for n, i in enumerate(range(0, len(paths), per_sheet), start=1):
        batch = paths[i:i + per_sheet]
        sheet = os.path.join(args.out_dir, f"sheet_{n:02d}.jpg")
        inputs = []
        for path in batch:
            inputs += ["-i", path]
        if len(batch) == 1:
            filt = "[0:v]scale=480:-2,setsar=1[out]"
        else:
            # xstack layout: x in px, y as a sum of tile heights (h0+h0 = row 2)
            layout = "|".join(
                f"{(k % SHEET_COLS) * 480}_" + ("+".join(["h0"] * (k // SHEET_COLS)) or "0")
                for k in range(len(batch)))
            filt = "".join(f"[{k}:v]scale=480:-2,setsar=1[v{k}];" for k in range(len(batch)))
            filt += "".join(f"[v{k}]" for k in range(len(batch)))
            filt += f"xstack=inputs={len(batch)}:layout={layout}:fill=black[out]"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs,
                        "-filter_complex", filt, "-map", "[out]", "-q:v", "4", sheet], check=True)
        names = [os.path.basename(x) for x in batch]
        print(f"{os.path.basename(sheet)} (left to right, top to bottom): " + ", ".join(names))

    print(f"video ends {hms(total, ':')}, {len(scores)} frames scored, "
          f"{len(paths)} candidates written to {args.out_dir}")


if __name__ == "__main__":
    main()
