"""Measure two disposable native servers at idle and under the same byte-range load.

Build ./bloodyfin, then: uv run --with psutil==7.2.2 python bench/direct.py /path/to/jellyfin
Run from the project root. Needs ffmpeg with libx264 and the Jellyfin server distribution.
The only output on stdout is JSON. No existing server or media library is used.
"""
import json
import secrets
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from contextlib import ExitStack
from pathlib import Path

import psutil

SIZE = 1024 * 1024
ROOT = Path(__file__).resolve().parents[1]


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def request(url, headers, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as result:
        return result.status, result.read()


def ready(server, url):
    for _ in range(150):
        if server.poll() is not None:
            raise RuntimeError("Test server exited during startup")
        try:
            request(url, {})
            return
        except OSError:
            time.sleep(.2)
    raise RuntimeError("Startup timed out")


def jellyfin(base, media):
    auth = 'MediaBrowser Client="bench", Device="bench", DeviceId="bench", Version="1"'
    headers = {"Authorization": auth, "Content-Type": "application/json"}

    def api(path, body=None):
        _, data = request(base + path, headers, "GET" if body is None else "POST", body)
        return json.loads(data) if data else None

    password = secrets.token_urlsafe(24)
    api("/Startup/Configuration", {"UICulture": "en-US", "MetadataCountryCode": "US",
                                   "PreferredMetadataLanguage": "en"})
    api("/Startup/User")
    api("/Startup/User", {"Name": "bench", "Password": password})
    api("/Startup/Complete", {})
    user = api("/Users/AuthenticateByName", {"Username": "bench", "Pw": password})
    headers["Authorization"] += ', Token="' + user["AccessToken"] + '"'
    folder = urllib.parse.urlencode({"name": "Test", "collectionType": "homevideos",
                                     "paths": str(media), "refreshLibrary": "true"})
    api("/Library/VirtualFolders?" + folder, {"LibraryOptions": {"EnableInternetProviders": False}})
    for _ in range(60):
        time.sleep(1)
        items = api("/Items?userId=" + user["User"]["Id"] + "&recursive=true&mediaTypes=Video")["Items"]
        if len(items) == 1:
            return base + "/Videos/" + items[0]["Id"] + "/stream.mp4?static=true", headers
    raise RuntimeError("No test video indexed")


def cpu(proc):
    times = proc.cpu_times()
    return times.user + times.system


def sample(proc, seconds, work=None):
    rss, elapsed = [], []
    start_cpu = cpu(proc)
    start = time.monotonic()
    for tick in range(seconds * 10):
        if work and tick % 10 == 0:
            began = time.monotonic()
            work(tick // 10)
            elapsed.append((time.monotonic() - began) * 1000)
        rss.append(proc.memory_info().rss / 1e6)
        time.sleep(max(0, start + (tick + 1) / 10 - time.monotonic()))
    wall = time.monotonic() - start
    used = cpu(proc) - start_cpu
    return dict(wall_s=round(wall, 3), cpu_ms=round(used * 1000, 3),
                core_pct=round(used * 100 / wall, 4), rss_median_MB=round(statistics.median(rss), 2),
                rss_max_MB=round(max(rss), 2), requests=len(elapsed),
                range_median_ms=round(statistics.median(elapsed), 3) if elapsed else None)


def stop(server):
    if server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=8)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


def run(home, binary):
    media = home / "media"
    media.mkdir()
    video = media / "Test.mp4"
    ffmpeg = shutil.which("ffmpeg")
    subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "40",
                    "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-b:v", "8M",
                    "-g", "60", "-c:a", "aac", "-movflags", "+faststart", str(video)], check=True)
    if video.stat().st_size < 30 * SIZE:
        raise RuntimeError("Fixture too small")
    jp, bp = port(), port()
    while bp == jp:
        bp = port()
    config = home / "config"
    config.mkdir()
    (config / "network.xml").write_text(
        f"<NetworkConfiguration><InternalHttpPort>{jp}</InternalHttpPort>"
        f"<PublicHttpPort>{jp}</PublicHttpPort><AutoDiscovery>false</AutoDiscovery>"
        "<EnableIPv6>false</EnableIPv6><LocalNetworkAddresses><string>127.0.0.1</string>"
        "</LocalNetworkAddresses></NetworkConfiguration>")
    shutil.copytree(ROOT / "web", home / "web")
    with ExitStack() as stack:
        def spawn(*args):
            server = subprocess.Popen(args, cwd=home, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            stack.callback(stop, server)
            return server

        j = spawn(binary, "--datadir", home / "data", "--configdir", config, "--cachedir", home / "cache",
                  "--logdir", home / "log", "--webdir", binary.parent / "jellyfin-web", "--ffmpeg", ffmpeg)
        base = f"http://127.0.0.1:{jp}"
        ready(j, base + "/Startup/Configuration")
        jurl, headers = jellyfin(base, media)
        version = json.loads(request(base + "/System/Info/Public", {})[1])["Version"]
        b = spawn(ROOT / "bloodyfin", media, str(bp))
        base = f"http://127.0.0.1:{bp}"
        ready(b, base + "/api/library")
        key = json.loads(request(base + "/api/library", {})[1])[0]["id"]
        servers = {"Bloodyfin": (psutil.Process(b.pid), base + "/media/" + key + "/original", {}),
                   "Jellyfin": (psutil.Process(j.pid), jurl, headers)}

        def fetch(name, n):
            _, url, options = servers[name]
            start = n * SIZE
            status, data = request(url, options | {"Range": f"bytes={start}-{start + SIZE - 1}"})
            with video.open("rb") as source:
                source.seek(start)
                if status != 206 or len(data) != SIZE or source.read(SIZE) != data:
                    raise RuntimeError(f"{name} returned a different range")

        print("Warming both servers", file=sys.stderr, flush=True)
        for name in servers:
            for n in range(30):
                fetch(name, n)
        time.sleep(20)
        rows = []
        for iteration in range(3):
            for name in list(servers)[::(-1 if iteration % 2 else 1)]:
                proc = servers[name][0]
                idle = sample(proc, 15)
                active = sample(proc, 30, lambda n: fetch(name, n))
                row = dict(run=iteration + 1, server=name, idle=idle, direct=active)
                print(row, file=sys.stderr, flush=True)
                rows.append(row)
        return {"jellyfin": version, "range_bytes": SIZE, "runs": rows}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="direct-test-") as tmp:
        print(json.dumps(run(Path(tmp), Path(sys.argv[1]).resolve()), indent=2))
