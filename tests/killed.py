#!/usr/bin/env python3
"""Kills `prepare` halfway and starts it again, while the encoder of the first one still runs: it is stopped for a
moment, so that both write at the same time.
Every copy must be whole. Give it a film of a minute or more, so that they overlap for long enough.
usage: tests/killed.py BLOODYFIN FILM WORK_DIR [PREPARE_OPTION...]"""
import os, pathlib, shutil, signal, subprocess, sys, time

program, film, work, more = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), sys.argv[4:]
shutil.rmtree(work, ignore_errors=True)
(work / 'media').mkdir(parents=True)
shutil.copy(film, work / 'media' / film.name)
prepare = [program, 'prepare', work / 'media', work / 'copies', '--heights', '360,240', *more]

def frames(path):
    out = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-stats', '-i', path, '-map', '0:v:0', '-fps_mode', 'passthrough', '-enc_time_base', '1:90000', '-f', 'null', '-'], capture_output=True, text=True).stderr
    words = out.replace('=', ' ').split()
    return int(words[len(words) - 1 - words[::-1].index('frame') + 1]), 'error' in out.lower()

whole, _ = frames(film)
bad = 0
for wait in (.2, .5, 1, 2):
    shutil.rmtree(work / 'copies', ignore_errors=True)
    old, own = work / 'copies/old/.part-1.mp4', work / 'copies/old/.partial.mp4'
    old.parent.mkdir(parents=True)
    old.touch(), own.touch()
    first = subprocess.Popen(prepare, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.monotonic() + 30
    while not list(work.glob('copies/[0-9]*/.part-*.mp4')) and time.monotonic() < end: time.sleep(.02)
    time.sleep(wait)
    encoders = [int(p) for p in subprocess.run(['pgrep', '-P', str(first.pid)], capture_output=True, text=True).stdout.split()]
    for p in encoders: os.kill(p, signal.SIGSTOP)
    first.send_signal(signal.SIGKILL)
    first.wait()
    second = subprocess.Popen(prepare, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    time.sleep(1)
    for p in encoders: os.kill(p, signal.SIGCONT)
    said, _ = second.communicate()
    copies = sorted(work.glob('copies/*/*.mp4'))
    copies = [c for c in copies if not c.name.startswith('.')]
    left = list(work.glob('copies/*/.part-*'))
    got = [frames(c) for c in copies]
    ok = second.returncode == 0 and len(copies) >= 2 and all(g == (whole, False) for g in got) and not left and own.exists()
    bad += not ok
    print('ok ' if ok else 'BAD', f'killed after {wait} s with {len(encoders)} encoder running: {got} of {whole} frames, left behind {[p.name for p in left]} {said if not ok else ""}', flush=True)
sys.exit(bool(bad))
