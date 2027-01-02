#!/bin/bash
# Runs a Linux binary as a systemd user service under several thread limits, and checks that it answers,
# also with 40 silent connections open. Blood's thread pool shrinks with the limit, which once left the
# server mute only as a service.
# usage: tests/service.sh BINARY MEDIA_DIR RENDITIONS_DIR [PORT]   (from the directory that holds web/)
set -u
binary=$(realpath "$1") media=$(realpath "$2") renditions=$(realpath "$3") port=${4:-8820}
check() {
  local limit=$1 port=$2 unit=bloodyfin-test-$2
  systemd-run --user -q --unit="$unit" --working-directory="$PWD" -p TasksMax="$limit" -p MemoryMax=512M -p NoNewPrivileges=yes \
    -E MALLOC_MMAP_THRESHOLD_=262144 "$binary" "$media" "$port" --renditions "$renditions"
  python3 - "$limit" "$port" <<'P'
import json, socket, sys, time, urllib.request
limit, port = sys.argv[1], int(sys.argv[2])
def get(path, seconds): return urllib.request.urlopen(f'http://127.0.0.1:{port}{path}', timeout=seconds).read()
def timed(path, seconds):
    began = time.monotonic(); get(path, seconds); return time.monotonic() - began
time.sleep(1)
try:
    film = json.loads(get('/api/library', 5))[0]['id']
    quick = max(timed(f'/stream/{film}/original/0', 3) for _ in range(5))
    silent = [socket.create_connection(('127.0.0.1', port)) for _ in range(40)]
    time.sleep(.3)
    crowded = timed(f'/stream/{film}/original/0', 70)
    time.sleep(6)
    after = timed(f'/stream/{film}/original/0', 3)
    print(f'ok   TasksMax={limit}: {quick * 1000:.0f} ms, {crowded:.1f} s behind 40 silent connections, {after * 1000:.0f} ms after them')
except Exception as error:
    print(f'FAIL TasksMax={limit}: {error!r}'); sys.exit(1)
P
  local result=$?
  systemctl --user stop "$unit"; return $result
}
pids=()
for limit in 32 64 128 256 infinity; do check "$limit" "$port" & pids+=($!); port=$((port + 1)); done
failed=0; for p in "${pids[@]}"; do wait "$p" || failed=1; done
exit $failed
