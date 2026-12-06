#!/usr/bin/env python3
"""Build the synthetic demo recording used by the example in this folder.

A 64-second "screen share" of a two-person call: macOS `say` voices for the
audio, Pillow-rendered slides for the video, a 40-second stretch where
nobody talks (to exercise the hallucination checks), and a 4-second flash
of a terminal showing a fake API key (to exercise privacy screening).

Needs macOS (`say`), ffmpeg, and Pillow. Usage:
  python3 make_demo_recording.py <output dir>   # writes <output dir>/demo-call.mp4
"""
import argparse
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

LINES = [  # (voice, text, seconds of silence after)
    ("Samantha", "Hi, I'm Priya Raghunathan. Let's review the pgvector migration. "
                 "The Kubernetes cluster ran out of memory twice last week.", 1),
    ("Daniel", "Thanks Priya. I'm Tomasz. I think we should move the embeddings "
               "to a separate node pool before Friday.", 40),
    ("Samantha", "Agreed. Tomasz, can you write the Helm chart change? "
                 "I will update the runbook.", 1),
    ("Daniel", "Yes, I'll have the Helm chart ready by Thursday.", 0),
]

SLIDES = [  # (start second, kind, title, lines)
    (0, "slide", "pgvector migration: status", [
        "Cluster OOM-killed twice last week (Nov 24, Nov 27)",
        "Embedding workers share the node pool with the API",
        "Peak memory during index build: 27.4 GiB of 32 GiB",
    ]),
    (15, "slide", "Proposal: dedicated node pool for embeddings", [
        "2 x r6i.2xlarge, taint workload=embeddings:NoSchedule",
        "Move pgvector index builds off the API nodes",
        "Target: before Fri Dec 4",
    ]),
    (30, "terminal", "~/infra $ cat .env", [
        "DATABASE_URL=postgres://app@db.internal:5432/app",
        "OPENAI_API_KEY=sk-demo-NOT-A-REAL-KEY-0000000000",
    ]),
    (34, "slide", "Proposal: dedicated node pool for embeddings", [
        "2 x r6i.2xlarge, taint workload=embeddings:NoSchedule",
        "Move pgvector index builds off the API nodes",
        "Target: before Fri Dec 4",
    ]),
    (55, "slide", "Next steps", [
        "Helm chart: embeddings node pool + tolerations - Tomasz, Thu",
        "Runbook: OOM response for index builds - Priya",
    ]),
]

W, H = 1280, 720
SANS = "/System/Library/Fonts/Helvetica.ttc"
MONO = "/System/Library/Fonts/Menlo.ttc"


def concat_entry(path):
    # ffmpeg concat lists quote paths with ' and escape embedded ones as '\''
    return "file '" + path.replace("'", "'\\''") + "'\n"


def run(*cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def render(kind, title, lines, path):
    if kind == "terminal":
        img = Image.new("RGB", (W, H), "#1e1e1e")
        d = ImageDraw.Draw(img)
        font = ImageFont.truetype(MONO, 30)
        for i, text in enumerate([title] + lines):
            d.text((60, 80 + 50 * i), text, font=font, fill="#d4d4d4")
    else:
        img = Image.new("RGB", (W, H), "white")
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 12], fill="#3b6ea8")
        d.text((80, 90), title, font=ImageFont.truetype(SANS, 52), fill="#1a1a1a")
        body = ImageFont.truetype(SANS, 34)
        for i, text in enumerate(lines):
            d.text((100, 230 + 80 * i), "•  " + text, font=body, fill="#333333")
    img.save(path)


def main():
    p = argparse.ArgumentParser(description="Build the synthetic demo recording.")
    p.add_argument("out_dir")
    out = os.path.abspath(p.parse_args().out_dir)
    work = os.path.join(out, "build")
    os.makedirs(work, exist_ok=True)

    parts = []
    for i, (voice, text, pause) in enumerate(LINES):
        aiff, wav = f"{work}/line{i}.aiff", f"{work}/line{i}.wav"
        run("say", "-v", voice, "-o", aiff, text)
        run("ffmpeg", "-y", "-i", aiff, "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav)
        parts.append(wav)
        if pause:
            gap = f"{work}/gap{i}.wav"
            run("ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono",
                "-t", str(pause), "-c:a", "pcm_s16le", gap)
            parts.append(gap)
    with open(f"{work}/audio.txt", "w") as f:
        f.writelines(concat_entry(part) for part in parts)
    audio = f"{work}/audio.wav"
    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{work}/audio.txt", "-c", "copy", audio)
    total = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", audio],
        check=True, capture_output=True, text=True).stdout)

    with open(f"{work}/video.txt", "w") as f:
        for i, (start, kind, title, lines) in enumerate(SLIDES):
            path = f"{work}/slide{i}.png"
            render(kind, title, lines, path)
            end = SLIDES[i + 1][0] if i + 1 < len(SLIDES) else total
            f.write(concat_entry(path) + f"duration {end - start}\n")
        f.write(concat_entry(path))  # concat demuxer needs the last file repeated

    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{work}/video.txt", "-i", audio,
        "-vf", "fps=10,format=yuv420p", "-c:v", "libx264", "-c:a", "aac", "-shortest",
        f"{out}/demo-call.mp4")
    print(f"{out}/demo-call.mp4 ({total:.1f}s)")


if __name__ == "__main__":
    main()
