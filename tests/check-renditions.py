#!/usr/bin/env python3
"""Checks every rendition against its original: same frames at the same times, and every keyframe
of the original is one too, which is what makes a change of quality seamless.
usage: tests/check-renditions.py MEDIA_DIR RENDITIONS_DIR [TEXT_IN_PATH]"""
import bisect, concurrent.futures, pathlib, subprocess, sys

media, renditions = map(pathlib.Path, sys.argv[1:3])
only = sys.argv[3] if len(sys.argv) > 3 else ''

def packets(path):
    out = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'packet=pts_time,flags', '-of', 'csv=p=0', path], text=True)
    rows = [line.split(',') for line in out.split() if not line.startswith('N/A')]
    times = sorted(float(r[0]) for r in rows)
    return times, sorted(float(r[0]) for r in rows if 'K' in r[1])

def farthest(wanted, present):
    def gap(t):
        i = bisect.bisect(present, t)
        return min(abs(t - p) for p in present[max(0, i - 1):i + 1])
    return max(map(gap, wanted), default=0) * 1000

def check(original):
    lines = []
    name = original.relative_to(media)
    copy = name if name.suffix.lower() in ('.mp4', '.m4v') else pathlib.Path(f'{name}.mp4')
    found = sorted(p for p in renditions.glob(f'*/{glob_escape(str(copy))}') if p.is_file())
    if not found: return lines
    times, keys = packets(original)
    for path in found:
        t, k = packets(path)
        frames, key = farthest(times, t), farthest(keys, k)
        ok = len(t) == len(times) and frames < 1.5 and key < 1.5
        lines.append((ok, f"{'ok ' if ok else 'BAD'} {path.relative_to(renditions)}: {len(t)}/{len(times)} frames, off by {frames:.1f} ms, keyframes off by {key:.1f} ms"))
    return lines

def glob_escape(text): return ''.join(f'[{c}]' if c in '*?[' else c for c in text)

files = [p for p in sorted(media.rglob('*')) if p.is_file() and not any(x.startswith('.') for x in p.relative_to(media).parts) and only in str(p)]
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    results = [r for rows in pool.map(check, files) for r in rows]
for _, line in results: print(line)
bad = sum(not ok for ok, _ in results)
print(f'{len(results) - bad} of {len(results)} renditions match')
sys.exit(bool(bad) or not results)
