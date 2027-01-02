"""Isolate index reuse in the same Blood binary. See bench/README.md."""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import psutil

from direct import ROOT, cpu, port, ready, request, stop


def fixture(home):
    media = home / "media"
    media.mkdir()
    video = media / "Test.mp4"
    source = home / "loop.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "8",
                    "-c:v", "libx264", "-threads", "3", "-preset", "veryfast", "-g", "60",
                    "-b:v", "1500k", "-c:a", "aac", str(source)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-stream_loop", "74", "-i", str(source),
                    "-c", "copy", "-t", "600", "-movflags", "+faststart", str(video)], check=True)
    return video


def measure(home):
    video = fixture(home)
    media = video.parent
    shutil.copytree(ROOT / "web", home / "web")
    number = port()
    base = f"http://127.0.0.1:{number}"
    server = subprocess.Popen([ROOT / "bloodyfin", media, str(number)], cwd=home, stderr=subprocess.DEVNULL)
    try:
        ready(server, base + "/api/library")
        key = json.loads(request(base + "/api/library", {})[1])[0]["id"]
        proc = psutil.Process(server.pid)
        expected = {}
        stamp = int(time.time()) - 1000
        # The same 50 positions in each pass. Only the mtime differs.
        def batch(invalidate):
            nonlocal stamp
            start = cpu(proc)
            for i in range(50):
                if invalidate:
                    stamp += 1
                    os.utime(video, (stamp, stamp))
                status, data = request(f"{base}/stream/{key}/original/{i * 11000}", {})
                digest = hashlib.sha256(data).digest()
                if status != 200 or not data or digest != expected.setdefault(i, digest):
                    raise RuntimeError(f"Different or missing fragment at position {i}")
            return round(1000 * (cpu(proc) - start) / 50, 4)

        batch(False)
        rows = []
        for iteration in range(5):
            for invalidate in [False, True][::(-1 if iteration % 2 else 1)]:
                rows.append(dict(run=iteration + 1, index="invalidate" if invalidate else "reuse",
                                 cpu_ms_per_request=batch(invalidate)))
        return {"positions": len(expected), "same_bytes": True, "runs": rows}
    finally:
        stop(server)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="index-test-") as tmp:
        print(json.dumps(measure(Path(tmp)), indent=2))
