"""Measure the Bloodyfin server process while Chromium plays the segmented stream."""
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse

import psutil
from playwright.sync_api import sync_playwright

from direct import ROOT, cpu, port, ready, sample, stop
from index_cost import fixture


def trial(home, media, browser):
    shutil.copytree(ROOT / "web", home / "web")
    number = port()
    base = f"http://127.0.0.1:{number}"
    server = subprocess.Popen([ROOT / "bloodyfin", media, str(number)], cwd=home, stderr=subprocess.DEVNULL)
    try:
        ready(server, base + "/api/library")
        proc = psutil.Process(server.pid)
        idle = sample(proc, 15)
        context = browser.new_context(service_workers="block")
        page = context.new_page()
        paths = []
        page.on("request", lambda r: paths.append(urlparse(r.url).path))
        page.goto(base)
        page.locator("#list button").first.click()
        page.evaluate("() => {window.v = document.querySelector('video'); v.muted = true}")
        rss = []
        start_cpu, start = cpu(proc), time.monotonic()
        page.click("#play")
        for tick in range(300):
            rss.append(proc.memory_info().rss / 1e6)
            time.sleep(max(0, start + (tick + 1) / 10 - time.monotonic()))
        wall, used = time.monotonic() - start, cpu(proc) - start_cpu
        played, height, ahead = page.evaluate("""() => [v.currentTime, v.videoHeight,
            v.buffered.length ? v.buffered.end(v.buffered.length - 1) - v.currentTime : 0]""")
        segments = sum(p.startswith("/stream/") for p in paths)
        if segments < 3 or any(p.startswith("/media/") for p in paths) or played < 28 or height != 720:
            raise RuntimeError(f"Expected segmented playback, got {segments} segments, {played}s, {height}p")
        context.close()
        return dict(idle=idle, playback=dict(wall_s=round(wall, 3), cpu_ms=round(used * 1000, 3),
                    core_pct=round(100 * used / wall, 4), rss_median_MB=round(statistics.median(rss), 2),
                    rss_max_MB=round(max(rss), 2), segments=segments, played_s=round(played, 2),
                    buffered_ahead_s=round(ahead, 2), height=height))
    finally:
        stop(server)


def run(home):
    media = fixture(home).parent
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        data = {"chromium": browser.version, "runs": []}
        for n in range(3):
            run_dir = home / str(n)
            run_dir.mkdir()
            result = trial(run_dir, media, browser)
            print(result, file=sys.stderr, flush=True)
            data["runs"].append(result)
        browser.close()
        return data


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="player-test-") as tmp:
        print(json.dumps(run(Path(tmp)), indent=2))
