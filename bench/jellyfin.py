#!/usr/bin/env python3
"""Bloodyfin against Jellyfin on the same Linux machine and film: a throwaway Jellyfin container and a
throwaway Bloodyfin service, both on loopback. Both convert with the same ffmpeg, Jellyfin's, and the Intel encoder.
Converting is measured on a cut of exactly five minutes, so that neither side does more work. Nothing is left behind.

usage: bench/jellyfin.py MEDIA_DIR RENDITIONS_DIR FILM   (FILM is relative to MEDIA_DIR and needs a 540 rendition.
Run it from the directory that holds the bloodyfin binary and web/)"""
import json, pathlib, shutil, subprocess, sys, tempfile, time, urllib.request

media, renditions = (pathlib.Path(p).resolve() for p in sys.argv[1:3]); film = media / sys.argv[3]
IMAGE, NAME = 'ghcr.io/jellyfin/jellyfin:12.4', 'bloodyfin-bench'
JELLYFIN, BLOODYFIN = 'http://127.0.0.1:18777', 'http://127.0.0.1:18778'
MINUTES = 5
FFMPEG = '/usr/lib/jellyfin-ffmpeg/'
work = pathlib.Path(tempfile.mkdtemp(prefix='bloodyfin-bench-')); (work / 'cut').mkdir()
token = ''

def sh(*args): return subprocess.run(args, capture_output=True, text=True).stdout.strip()
def ask(url, method='GET', body=None, headers={}):
    who = 'MediaBrowser Client="bench", Device="bench", DeviceId="bench", Version="1"' + (f', Token="{token}"' if token else '')
    data = json.dumps(body).encode() if body is not None else b'' if method == 'POST' else None
    request = urllib.request.Request(url, data, {'Authorization': who, 'Content-Type': 'application/json', **headers}, method=method)
    return urllib.request.urlopen(request, timeout=60)
def jellyfin(path, *args): data = ask(JELLYFIN + path, *args).read(); return json.loads(data) if data[:1] in (b'{', b'[') else data
def group(path): return pathlib.Path('/sys/fs/cgroup') / path.lstrip('/')
def cpu(g): return int((g / 'cpu.stat').read_text().split()[1]) / 1e6
def memory(g): return next(int(l.split()[1]) for l in (g / 'memory.stat').read_text().splitlines() if l.startswith('anon ')) / 1e6

def set_up_jellyfin():
    global token
    sh('docker', 'run', '-d', '--rm', '--pull', 'never', '--name', NAME, '-p', '127.0.0.1:18777:8096', '--device', '/dev/dri/renderD128',
       '--tmpfs', '/config', '--tmpfs', '/cache', '-v', f'{film}:/media/Film/Film.mp4:ro', '-v', f'{work}/cut:/media/Cut:ro', IMAGE)
    for _ in range(200):
        try: jellyfin('/Startup/Configuration'); break
        except Exception: time.sleep(.3)
    jellyfin('/Startup/Configuration', 'POST', {'UICulture': 'en-US', 'MetadataCountryCode': 'US', 'PreferredMetadataLanguage': 'en'})
    jellyfin('/Startup/User'); jellyfin('/Startup/User', 'POST', {'Name': 'bench', 'Password': 'bench'}); jellyfin('/Startup/Complete', 'POST')
    login = jellyfin('/Users/AuthenticateByName', 'POST', {'Username': 'bench', 'Pw': 'bench'}); token = login['AccessToken']
    options = jellyfin('/System/Configuration/encoding')
    options |= {'HardwareAccelerationType': 'vaapi', 'VaapiDevice': '/dev/dri/renderD128', 'EnableHardwareEncoding': True, 'HardwareDecodingCodecs': ['h264', 'hevc']}
    jellyfin('/System/Configuration/encoding', 'POST', options)
    jellyfin('/Library/VirtualFolders?name=Films&collectionType=homevideos&paths=/media&refreshLibrary=true', 'POST', {'LibraryOptions': {}})
    for _ in range(60):
        time.sleep(1); found = jellyfin(f"/Items?userId={login['User']['Id']}&recursive=true&mediaTypes=Video")['Items']
        if len(found) == 2: return next(f['Id'] for f in found if f['Name'] == 'Film'), next(f['Id'] for f in found if f['Name'] == 'Cut')
    sys.exit('Jellyfin did not find the films')

def make_cut():
    subprocess.run(['docker', 'run', '--rm', '--network', 'none', '-v', f'{film}:/film.mp4:ro', '-v', f'{work}/cut:/out', '--entrypoint', FFMPEG + 'ffmpeg', IMAGE,
                    '-v', 'error', '-ss', '300', '-t', str(MINUTES * 60), '-i', '/film.mp4', '-map', '0:v:0', '-map', '0:a:0', '-c', 'copy', '/out/Cut.mp4'], check=True)

def prepare(heights):
    """Processor seconds and bytes `bloodyfin prepare` takes for the cut. Each ffmpeg runs in its own container and notes what it used."""
    out, tools = work / f'out-{heights}', work / 'tools'; out.mkdir(); tools.mkdir(exist_ok=True); used = work / 'used'; used.write_text('')
    for name in ('ffmpeg', 'ffprobe'):
        script = tools / name
        script.write_text(f'#!/bin/bash\nexec docker run --rm --network none --device /dev/dri/renderD128 -v {work}:{work} --entrypoint sh {IMAGE} '
                          f"-c '{FFMPEG}{name} \"$@\"; code=$?; head -1 /sys/fs/cgroup/cpu.stat >> {used}; exit $code' {name} \"$@\"\n"); script.chmod(0o755)
    began = time.monotonic()
    done = subprocess.run(['./bloodyfin', 'prepare', work / 'cut', out, '--heights', heights, '--encoder', 'vaapi', '--tools', tools], capture_output=True, text=True)
    if done.returncode: sys.exit(done.stderr)
    return sum(int(l.split()[1]) for l in used.read_text().splitlines()) / 1e6, time.monotonic() - began, sum(p.stat().st_size for p in out.rglob('*.mp4')) / 1e6

def convert(film_id, session, start, seconds):
    """Asks Jellyfin for 540 lines from `start`. Answers the seconds to the end of the first segment, then fetches the rest."""
    base = f'/Videos/{film_id}/'
    query = (f'api_key={token}&MediaSourceId={film_id}&DeviceId={session}&PlaySessionId={session}&VideoCodec=h264&AudioCodec=aac&VideoBitrate=450000'
             '&AudioBitrate=64000&MaxHeight=540&SegmentContainer=mp4&MinSegments=1&TranscodeReasons=ContainerBitrateExceedsLimit')
    began = time.monotonic(); lines = jellyfin(f'{base}main.m3u8?{query}').decode().splitlines()
    parts = [l for l in lines if l and l[0] != '#']; lengths = [float(l[8:].split(',')[0]) for l in lines if l.startswith('#EXTINF')]
    at, i, first = 0, 0, None
    while at + lengths[i] <= start: at += lengths[i]; i += 1
    while first is None or at < start + seconds and i < len(parts):
        jellyfin(base + parts[i]); first = first or time.monotonic() - began; at += lengths[i]; i += 1
    return first
def stop(session): jellyfin(f'/Videos/ActiveEncodings?deviceId={session}&playSessionId={session}', 'DELETE'); time.sleep(1.5)

def pieces(film_id, name, start, seconds):
    """Plays Bloodyfin's pieces from `start`. Answers the seconds each took, complete."""
    at, waits = start * 1000, []
    while not waits or at < (start + seconds) * 1000:
        began = time.monotonic(); answer = ask(f'{BLOODYFIN}/stream/{film_id}/{name}/{at}'); answer.read(); waits.append(time.monotonic() - began)
        at = int(answer.headers['X-Next'])
    return waits

def ms(values): return f'{min(values) * 1000:.0f} to {max(values) * 1000:.0f} ms'
def spent(g, work): before = cpu(g); work(); return cpu(g) - before

try:
    make_cut(); jelly_id, cut_id = set_up_jellyfin()
    sh('systemd-run', '--user', '-q', f'--unit={NAME}', f'--working-directory={pathlib.Path.cwd()}', '-p', 'TasksMax=256', '-E', 'MALLOC_MMAP_THRESHOLD_=262144',
       str(pathlib.Path('bloodyfin').resolve()), str(media), '18778', '--renditions', str(renditions))
    time.sleep(20)  # Jellyfin finishes its scan
    j = group(sh('bash', '-c', f"cut -d: -f3 /proc/$(docker inspect {NAME} --format '{{{{.State.Pid}}}}')/cgroup")); b = group(sh('systemctl', '--user', 'show', NAME, '-p', 'ControlGroup', '--value'))
    blood_id = next(f['id'] for f in json.loads(ask(BLOODYFIN + '/api/library').read()) if f['title'] == film.stem)
    seconds = MINUTES * 60
    length = float(sh('docker', 'exec', NAME, '/usr/lib/jellyfin-ffmpeg/ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', '/media/Film/Film.mp4'))
    step = int(film.stat().st_size / length * 8)
    def ranges():
        for k in range(seconds // 8 + 1): ask(f'{JELLYFIN}/Videos/{jelly_id}/stream.mp4?static=true', headers={'Range': f'bytes={k * step}-{(k + 1) * step - 1}'}).read()
    ranges(); pieces(blood_id, 'original', 0, seconds); pieces(blood_id, '540', 0, seconds)  # warm the disk cache
    print(f'{MINUTES} minutes of the original, processor: Jellyfin {spent(j, ranges):.2f} s, Bloodyfin {spent(b, lambda: pieces(blood_id, "original", 0, seconds)):.2f} s')
    live = []
    for n in range(2): live.append(spent(j, lambda: convert(cut_id, f'whole{n}', 0, seconds))); stop(f'whole{n}')
    one, three = prepare('540'), prepare('540,360,240')
    print(f'{MINUTES} minutes at 540 lines, processor: Jellyfin {live[0]:.1f} and {live[1]:.1f} s, each time it is watched')
    print(f'    Bloodyfin {one[0]:.1f} s once ({one[1]:.0f} s of clock, {one[2]:.0f} MB) and {spent(b, lambda: pieces(blood_id, "540", 0, seconds)):.2f} s each time')
    print(f'    Bloodyfin with 540, 360 and 240 lines: {three[0]:.1f} s once ({three[1]:.0f} s of clock, {three[2]:.0f} MB)')
    waits = []
    for n, start in enumerate([0, 900] * 3): waits.append(convert(jelly_id, f'jump{n}', start, 1)); stop(f'jump{n}')
    print(f'540 lines, wait for the first piece, complete: Jellyfin {ms(waits)}, Bloodyfin {ms([pieces(blood_id, "540", s, 1)[0] for s in [0, 900] * 3])}')
    print(f'Memory afterwards: Jellyfin {memory(j):.0f} MB, Bloodyfin {memory(b):.0f} MB')
finally:
    sh('docker', 'stop', '-t', '3', NAME); sh('systemctl', '--user', 'stop', NAME)
    sh('docker', 'run', '--rm', '-v', f'{work}:/work', '--entrypoint', 'sh', IMAGE, '-c', 'rm -rf /work/*'); shutil.rmtree(work)  # the container's files may be root's
