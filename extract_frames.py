"""Cut 5 frames per trial (first, 25%, 50%, 75%, last) from the overhead dataset videos.

`python extract_frames.py 10 trials_10f.txt` cuts 10 evenly spaced frames for the listed trials into frames10/ instead.

Reads ../so101_videos/trials.csv, whose from/to times come from the LeRobot episode metadata.
Frames: frames/<session>_ep<NNN>_f<0-4>.jpg. Excluded trials are skipped.
"""
import csv
import sys
from pathlib import Path

import av

HERE = Path(__file__).resolve().parent
N = int(sys.argv[1]) if len(sys.argv) > 1 else 5
OUT = HERE / ("frames" if N == 5 else f"frames{N}")
OUT.mkdir(exist_ok=True)
FPS = 30

rows = [r for r in csv.DictReader(open(HERE.parent / "so101_videos/trials.csv")) if r["outcome"] != "excluded"]
if len(sys.argv) > 2:
    keep = open(HERE / sys.argv[2]).read().split()
    rows = [r for r in rows if r["trial"] in keep]
wanted = {}  # video -> {frame number in file: output name}
for r in rows:
    a, b = round(float(r["top_from_s"]) * FPS), round(float(r["top_to_s"]) * FPS) - 1
    for k in range(N):
        name = f"{r['session']}_ep{int(r['episode']):03d}_f{k}.jpg"
        wanted.setdefault(r["top_video"], {}).setdefault(round(a + (b - a) * k / (N - 1)), []).append(name)
n = 0
for video, frames in wanted.items():
    with av.open(video) as c:
        s = c.streams.video[0]
        s.thread_type = "AUTO"
        for f in c.decode(s):
            for name in frames.pop(round(float(f.pts * s.time_base) * FPS), []):
                f.to_image().save(OUT / name, quality=92)
                n += 1
    assert not frames, f"{video}: frames not found {frames}"
print(f"{len(rows)} trials, {n} frames")
