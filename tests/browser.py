#!/usr/bin/env -S uv run -q --with playwright python
"""Plays synthetic films in real browsers, over networks that misbehave.

usage: tests/browser.py MEDIA_DIR RENDITIONS_DIR [--browsers a,b] [--cases a,b] [--seconds N]

Make the films with tests/make-media.sh and their renditions with `bloodyfin prepare` first.
A case passes when the picture never stops for 0.35 s or more after it starts."""
import argparse, asyncio, json, pathlib, socket, subprocess, sys, time
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
# (seconds, Mb/s) steps. 0 keeps connections open and silent for good, as when a phone changes network. None cuts them.
NETWORKS = {
    'net-good': [(999, 40)], 'net-1.2': [(999, 1.2)], 'net-0.8': [(999, .8)], 'net-0.45': [(999, .45)],
    'net-wave': [(6, 10), (6, .7), (6, 4), (6, .7), (6, 8), (6, .7), (999, 3)],
    'net-tunnel': [(8, 6), (14, 0), (8, 3), (6, None), (999, 5)],
    'net-wifi-to-5g': [(10, 12), (9, 0), (999, 6)],
}
FILMS = {'HEVC 1080p': 1080, 'AV1 720p': 720, 'Matroska': 720, 'UHD 2160p': 2160, 'Silent': 720, 'Variable rate': 720}

class Net:
    """A TCP proxy to the server that follows a plan."""
    def __init__(self, port): self.port, self.plan, self.began, self.clock, self.dead, self.up = port, NETWORKS['net-good'], time.monotonic(), 0, set(), True
    def follow(self, plan): self.plan, self.began = plan, time.monotonic()
    def rate(self):
        past = time.monotonic() - self.began
        for seconds, rate in self.plan:
            if past < seconds: return rate
            past -= seconds
        return rate
    async def pipe(self, reader, writer, shaped):
        try:
            while data := await reader.read(2048):
                while shaped and (not self.rate() or writer in self.dead):
                    self.dead.add(writer); await asyncio.sleep(.1)
                    if writer.transport.is_closing(): return
                if shaped:
                    self.clock = max(self.clock, time.monotonic()) + len(data) / (self.rate() * 125000)
                    await asyncio.sleep(max(0, self.clock - time.monotonic()))
                writer.write(data); await writer.drain()
        except (OSError, ZeroDivisionError, TypeError): pass
        finally: writer.close()
    async def accept(self, reader, writer):
        if not self.up or self.rate() is None: return writer.transport.abort()
        writer.transport.set_write_buffer_limits(16384); await asyncio.sleep(.08)
        r, w = await asyncio.open_connection('127.0.0.1', self.port, limit=16384)
        await asyncio.gather(self.pipe(reader, w, False), self.pipe(r, writer, True))

WATCH = """seconds => new Promise(done => {
  const gaps = [], began = performance.now(); let last = v.currentTime, moved = began, first = last
  const check = now => { if (now - moved > 350) gaps.push([+last.toFixed(1), +((now - moved) / 1000).toFixed(1)]) }
  const timer = setInterval(() => {
    const now = performance.now()
    if (v.currentTime !== last || v.ended) { check(now); last = v.currentTime; moved = now }
    if (now - began < seconds * 1000 && !v.ended) return
    check(now); clearInterval(timer)
    const q = v.getVideoPlaybackQuality()
    done({stops: gaps, played: +(last - first).toFixed(1), height: v.videoHeight, dropped: q.droppedVideoFrames})
  }, 40) })"""

class Page:
    def __init__(self, page, net): self.page, self.net, self.errors, self.log = page, net, [], []; page.on('console', lambda m: self.log.append(m.text)); page.on('request', lambda r: self.log.append('/'.join(r.url.split('/')[-2:]))); page.on('pageerror', lambda e: self.errors.append(str(e)))
    async def js(self, code, arg=None): return await self.page.evaluate(code, arg)
    async def until(self, code, ms=30000): await self.page.wait_for_function(code, polling=30, timeout=ms)
    async def load(self, origin):
        await self.page.goto(origin); await self.page.wait_for_selector('#list button')
        await self.js("() => { window.v = document.querySelector('video'); v.muted = true }")
    async def choose(self, title):
        await self.page.fill('#search', title); await self.page.locator('#list button', has_text=title).click()
    async def play(self, title, plan=None):
        """Seconds from the tap on the film, already on the network under test, to moving pictures."""
        if plan: self.net.follow(plan)
        began = time.monotonic(); await self.choose(title); await self.page.click('#play')
        await self.until('v.currentTime > .1', 60000); return round(time.monotonic() - began, 2)
    async def seek(self, to):
        began = time.monotonic(); await self.js(f'v.currentTime = {to}')
        await self.until(f'v.currentTime > {to} + .05 && !v.seeking'); return round(time.monotonic() - began, 2)
    async def watch(self, seconds): return await self.js(WATCH, seconds)

def steady(result, seconds):
    if result['stops']: raise AssertionError(f"stopped {result['stops']}")
    if result['played'] < seconds * .9: raise AssertionError(f"played {result['played']} of {seconds} s")

async def case_network(p, plan, seconds):
    out = {'start': await p.play('Long 720p', plan)}; result = await p.watch(seconds); out |= result; steady(result, seconds); return out
async def case_formats(p, *_):
    heights = {}
    for title, original in FILMS.items():
        await p.play(title); result = await p.watch(3); steady(result, 3)
        if result['height'] not in (240, 360, 540, original, 720, 1080): raise AssertionError(f"{title}: {result['height']} lines")
        heights[title] = result['height']
    return heights
async def case_truncated(p, *_): await p.play('Truncated'); steady(await p.watch(3), 3)
async def case_seeks(p, *_):
    await p.play('Long 720p'); times = [await p.seek(t) for t in (100, 20, 160, 5.5, 60)]; steady(await p.watch(5), 5); return {'seconds': times}
async def case_edge(p, *_):
    """A jump to a point with only a hair of picture left, as when iOS drops data, once nothing else is being fetched."""
    await p.play('Long 720p'); await p.until('v.buffered.length === 1 && v.buffered.end(0) > 55', 40000); await asyncio.sleep(2)
    await p.until('!sb.updating'); await p.js("new Promise(done => { sb.addEventListener('updateend', done, {once: true}); sb.remove(35.05, 38) })"); left = await p.js('v.buffered.end(0)')
    took = await p.seek(35); await asyncio.sleep(1); steady(await p.watch(6), 6); return {'left until': round(left, 2), 'seconds': took}
KEEP = """for (const S of [window.ManagedMediaSource, window.MediaSource]) if (S) { const add = S.prototype.addSourceBuffer
S.prototype.addSourceBuffer = function (kind) { return window.sb = add.call(this, kind) } }"""
async def case_deaf(p, *_):
    """WebKit sometimes throws away all it is given after a piece is cancelled. Here every other reset does that."""
    await p.play('Long 720p'); times = [await p.seek(t) for t in (100, 20, 160, 5.5)]; steady(await p.watch(3), 3); return {'seconds': times}
DEAF = """(() => { const P = SourceBuffer.prototype, { abort, appendBuffer } = P; let deaf = false
P.abort = function () { deaf = !deaf; return abort.call(this) }
P.appendBuffer = function (data) { return appendBuffer.call(this, deaf ? new Uint8Array(0) : data) } })()"""
async def case_end(p, *_):
    await p.play('Long 720p'); await p.seek(176); await p.until('v.ended', 15000); await p.js('v.play()'); await p.until('v.currentTime > .2 && v.currentTime < 20')
async def case_resume(p, *_):
    await p.play('Long 720p'); await p.seek(90); await p.watch(2); await p.page.reload(); await p.page.wait_for_selector('#list button')
    await p.js("() => { window.v = document.querySelector('video'); v.muted = true }"); await p.play('Long 720p'); at = await p.js('v.currentTime')
    if not 88 < at < 100: raise AssertionError(f'resumed at {at}')
async def case_switching(p, *_):
    for _ in range(4):
        for title in ('Long 720p', 'Variable rate', 'UHD 2160p'): await p.choose(title); await asyncio.sleep(.08)
    await p.play('Long 720p'); steady(await p.watch(3), 3)
async def case_quality(p, *_):
    await p.play('Long 720p'); await p.watch(4); out = {}
    offered = await p.js("[...document.querySelectorAll('#quality option')].map(o => o.value)")
    for name in ('240', 'original', '360', '720-hevc', '540'):
        if name not in offered and name == '720-hevc': out[name] = 'no decoder'; continue  # offered only where HEVC plays
        await p.page.select_option('#quality select', name)  # shows at the next keyframe, up to 10 s away in this film
        await p.until(f"v.videoHeight === {720 if name == 'original' else name.split('-')[0]}", 25000); result = await p.watch(3); steady(result, 3); out[name] = result['height']
    await p.page.select_option('#quality select', 'auto'); return out
async def case_offline(p, *_):
    await p.page.reload(); await p.page.wait_for_selector('#list button'); await p.js("() => navigator.serviceWorker.ready.then(() => { window.v = document.querySelector('video'); v.muted = true })")
    await p.page.select_option('#quality select', 'auto') if await p.page.locator('#quality').is_visible() else None
    await p.choose('Variable rate'); await p.page.select_option('#quality select', '360'); await p.page.click('#save')
    await p.page.wait_for_function("document.querySelector('#remove').hidden === false", timeout=60000)
    p.net.up = False; await p.page.reload(); await p.page.wait_for_selector('#list button'); await p.js("() => { window.v = document.querySelector('video'); v.muted = true }")
    await p.play('Variable rate'); await p.seek(20); result = await p.watch(3); steady(result, 3)
    if result['height'] != 360: raise AssertionError(f"saved {result['height']} lines")
    # A server that never answers, as through a VPN, must not keep what is saved from opening.
    p.net.up = True; p.net.follow([(999, 0)]); began = time.monotonic(); await p.page.reload(wait_until='commit'); await p.page.wait_for_selector('#list button'); waited = time.monotonic() - began
    if waited > 12: raise AssertionError(f'opened after {waited:.0f} s of silence')
    return {'opened with a silent server': round(waited, 1)}
async def case_series(p, *_):
    """Names, stills and seasons from the notes, what was seen, and the next episode by itself, across seasons."""
    page = p.page; text = lambda s: page.locator(s).inner_text(); credits = lambda: p.js('v.currentTime = v.duration - 1')
    def same(got, wanted):
        if got != wanted: raise AssertionError(f'{got!r} instead of {wanted!r}')
    same(await p.js("[...document.querySelectorAll('#season option')].map(o => o.textContent)"), ['1. The Reef', 'Season 2', 'Other videos'])
    same(await text('#title'), 'Low tide'); same(await text('#info'), 'Salt & Bone, season 1, episode 1')
    await p.until("document.querySelectorAll('#list img').length === 2 && [...document.querySelectorAll('#list img')].every(i => i.naturalWidth === 320)")
    await page.click('#play'); await p.until('v.currentTime > 3'); await p.seek(10); await p.until('v.currentTime > 11')
    same(await page.locator('#list button').first.locator('small').inner_text(), '1 min left')
    await credits(); await p.until("!document.querySelector('#upnext').hidden"); same(await text('#upnext strong'), 'Red water')
    began = time.monotonic(); await p.until("document.querySelector('#title').textContent === 'Red water' && v.currentTime > .1 && v.currentTime < 5"); waited = time.monotonic() - began
    if not 6 < waited < 12: raise AssertionError(f'next episode after {waited:.1f} s')
    same(await page.locator('#list button').first.locator('small').inner_text(), 'Watched')
    await credits(); await p.until("!document.querySelector('#upnext').hidden"); await page.click('#upnext .stop'); await asyncio.sleep(9.5); same(await text('#title'), 'Red water')
    await page.reload(); await page.wait_for_selector('#list button'); same(await text('#title'), 'Undertow'); same(await page.locator('#season option:checked').inner_text(), 'Season 2')
    await p.js("() => { window.v = document.querySelector('video'); v.muted = true }")
    await page.click('#play'); await p.until('v.currentTime > 1'); await credits(); await p.until('v.ended'); same(await page.locator('#upnext').is_hidden(), True)
    await page.click('#seen'); same(await text('#seen'), 'Mark as watched'); same(await page.locator('#next').is_hidden(), True)
    await p.js('v.currentTime = v.duration - 1'); await p.js('v.play()'); await p.until('v.ended'); await asyncio.sleep(.3); same(await text('#seen'), 'Mark as watched')
    await page.fill('#search', 'reef'); same(await page.locator('#list button').count(), 2)
async def case_language(p, *_):
    """Spanish or English, whichever the device asks for first, and English for any other."""
    words = {'es': ['Abrir archivos', 'Ver ahora', 'Siguiente episodio', 'Preparar sin conexión', 'Marcar como visto', 'Calidad', 'Biblioteca', 'temporada 1, episodio 1'],
             'en': ['Open files', 'Watch now', 'Next episode', 'Save offline', 'Mark as watched', 'Quality', 'Library', 'season 1, episode 1']}
    status = {'es': 'Reproduciendo en línea.', 'en': 'Playing online.'}; expected = {'es': ['es', 'Buscar por título', 'Automática'], 'en': ['en', 'Search by title', 'Automatic']}
    for asked, lang in (('es-ES', 'es'), ('es-MX', 'es'), ('en-GB', 'en'), ('fr-FR', 'en'), ('fr,es,en', 'es'), ('de,en,es', 'en')):
        context = await p.page.context.browser.new_context(locale=asked.split(',')[0], service_workers='block')
        try:
            if ',' in asked: await context.add_init_script(f"Object.defineProperty(navigator, 'languages', {{get: () => {json.dumps(asked.split(','))}}})")
            q = Page(await context.new_page(), p.net); q.page.on('pageerror', lambda e: p.errors.append(str(e))); await q.load(p.page.url); shown = await q.page.inner_text('body')
            missing = [w for w in words[lang] if w not in shown]; foreign = [w for w in words['en' if lang == 'es' else 'es'] if w in shown]
            if missing or foreign: raise AssertionError(f'{asked}: missing {missing}, in the other language {foreign}')
            got = await q.js("[document.documentElement.lang, document.querySelector('#search').placeholder, document.querySelector('#quality option').textContent]")
            if got != expected[lang]: raise AssertionError(f'{asked}: {got}')
            await q.play('Long 720p'); await q.until(f"document.querySelector('#status').textContent === '{status[lang]}'", 5000)
        finally: await context.close()
async def case_plain(p, *_):
    """A browser without Media Source Extensions, such as iOS before 17.1, plays whole files."""
    for title in ('Long 720p', 'Matroska'): await p.play(title); steady(await p.watch(3), 3); await p.seek(20)
CASES = {name[5:]: f for name, f in globals().items() if name.startswith('case_') and name != 'case_network'}

async def open_browser(pw, name):
    kinds = {'webkit': (pw.webkit, {}), 'firefox': (pw.firefox, {}), 'chromium': (pw.chromium, {}), 'chrome': (pw.chromium, {'channel': 'chrome'}),
             'brave': (pw.chromium, {'executable_path': '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'}), 'iphone': (pw.webkit, {}), 'pixel': (pw.chromium, {})}
    kind, options = kinds[name]; browser = await kind.launch(**options)
    device = {'iphone': 'iPhone 15', 'pixel': 'Pixel 7'}.get(name)
    return browser, dict(pw.devices[device]) if device else {}

async def trial(pw, server, browser_name, case, seconds):
    net = Net(server); proxy = await asyncio.start_server(net.accept, '127.0.0.1', 0); browser = p = None; began = time.monotonic()
    try:
        browser, options = await open_browser(pw, browser_name)
        context = await browser.new_context(**options, service_workers='allow' if case == 'offline' else 'block')
        if case == 'plain': await context.add_init_script('delete window.MediaSource; delete window.ManagedMediaSource')
        if case == 'edge': await context.add_init_script(KEEP)
        if case == 'deaf': await context.add_init_script(DEAF)
        page = await context.new_page(); page.set_default_timeout(30000); p = Page(page, net)
        await p.load(f'http://127.0.0.1:{proxy.sockets[0].getsockname()[1]}/')
        out = await (case_network(p, NETWORKS[case], seconds) if case in NETWORKS else CASES[case](p))
        if p.errors: raise AssertionError(p.errors[0])
        ok, note = True, out or {}
    except Exception as error:
        ok, note = False, {'error': str(error).split('\n')[0][:200]}
        try: note |= await p.js("() => ({at: v.currentTime, ready: v.readyState, height: v.videoHeight, status: document.querySelector('#status').textContent, buffered: [...Array(v.buffered.length)].map((_, i) => v.buffered.start(i).toFixed(2) + '-' + v.buffered.end(i).toFixed(2)).join(' ')})")
        except Exception: pass
        if p: note['log'] = p.log[-25:]
    finally:
        if browser: await browser.close()
        proxy.close()
    print(f"{'ok  ' if ok else 'FAIL'} {browser_name:9}{case:15}{time.monotonic() - began:5.0f}s  {json.dumps(note, ensure_ascii=False)}", flush=True)
    return ok

async def main():
    args = argparse.ArgumentParser(); args.add_argument('media'); args.add_argument('renditions'); args.add_argument('--browsers', default='iphone,firefox,chromium')
    args.add_argument('--cases', default=','.join([*CASES, *NETWORKS])); args.add_argument('--seconds', type=int, default=45); args.add_argument('--parallel', type=int, default=6); o = args.parse_args()
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
    server = subprocess.Popen([ROOT / 'bloodyfin', pathlib.Path(o.media).resolve(), str(port), '--renditions', pathlib.Path(o.renditions).resolve()], cwd=ROOT, stderr=subprocess.DEVNULL)
    try:
        await asyncio.sleep(1); limit = asyncio.Semaphore(o.parallel)
        async with async_playwright() as pw:
            async def go(b, c):
                async with limit: return await trial(pw, port, b, c, o.seconds)
            done = await asyncio.gather(*(go(b, c) for c in o.cases.split(',') for b in o.browsers.split(',')))
    finally: server.terminate()
    print(f'{sum(done)} of {len(done)} passed'); sys.exit(not all(done))
if __name__ == '__main__': asyncio.run(main())
