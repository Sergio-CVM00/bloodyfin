#!/usr/bin/env -S uv run -q --with playwright python
"""Plays a real library with an iPhone profile, over the real network to the server.

usage: tests/live.py ORIGIN TITLE [--cases a,b] [--minutes N] [--shots DIR]

ORIGIN is the private address, or an SSH tunnel to a version that is not in service yet. `roam` and `lock`
go through a local proxy that can cut connections, so they need a plain http:// ORIGIN."""
import argparse, asyncio, json, os, pathlib, signal, subprocess, sys, time, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from browser import Net, Page, async_playwright, steady

START = """() => new Promise(done => { const began = performance.now(), out = {}; const t = setInterval(() => {
  const s = (performance.now() - began) / 1000
  if (!out.moving && v.currentTime > .1) { out.moving = +s.toFixed(2); out.first = v.videoHeight }
  if (v.videoHeight >= top && !out.full) out.full = +s.toFixed(2)
  if (out.full && out.moving || s > 60) { clearInterval(t); out.height = v.videoHeight; done(out) } }, 20); document.querySelector('#play').click() })"""

async def play(p, title, original):
    # The list shows the episode's own name, but the search also knows the file's.
    await p.js(f'window.top_ = {original}'); await p.page.fill('#search', title); await p.page.locator('#list button').first.click(); return await p.js(START.replace('top', 'top_'))
async def case_start(p, o):
    """A phone that has never opened the page, then the same phone again."""
    out = {'first visit': await play(p, o.title, o.height)}; await p.page.reload(); await p.page.wait_for_selector('#list button')
    await p.js("() => { window.v = document.querySelector('video'); v.muted = true }"); out['again'] = await play(p, o.title, o.height); return out
async def case_seeks(p, o):
    await play(p, o.title, o.height); times = [await p.seek(t) for t in (600, 120, 1300, 1290, 900, 5, 700, 1000)]; result = await p.watch(10); steady(result, 10); return {'seconds': times, **result}
async def case_quality(p, o):
    await play(p, o.title, o.height); out = {}
    for name in ('360', 'original', '540', '240', 'auto'):
        began = time.monotonic(); await p.page.select_option('#quality select', name); await p.until(f"v.videoHeight === {o.height if name in ('original', 'auto') else name}", 40000)
        out[name] = round(time.monotonic() - began, 1); steady(await p.watch(4), 4)
    return out
async def case_long(p, o):
    out = await play(p, o.title, o.height); result = await p.watch(o.minutes * 60); steady(result, o.minutes * 60); return out | result
async def case_roam(p, o):
    """From Wi-Fi to mobile: silence for 9 s, then 6 Mb/s. Then a tunnel of 20 s with no network."""
    await play(p, o.title, o.height); p.net.follow([(5, 32), (9, 0), (20, 6), (20, None), (999, 6)]); result = await p.watch(75); steady(result, 75); return result
async def case_lock(p, o):
    """The phone locks: playback pauses, the page stops running for 40 s and its connections die."""
    await play(p, o.title, o.height); await p.watch(5); at = await p.js('(v.pause(), v.currentTime)'); p.net.follow([(999, 0)])
    pids = [int(x) for x in subprocess.run(['pgrep', '-f', 'ms-playwright/webkit.*WebContent'], capture_output=True, text=True).stdout.split() if int(x) not in o.others]
    if not pids: raise AssertionError('no page process to stop')
    for pid in pids: os.kill(pid, signal.SIGSTOP)
    try: await asyncio.sleep(40)
    finally:
        for pid in pids: os.kill(pid, signal.SIGCONT)
    p.net.follow([(999, 32)]); began = time.monotonic(); await p.js('v.play()'); await p.until(f'v.currentTime > {at} + .2'); back = round(time.monotonic() - began, 2)
    result = await p.watch(8); steady(result, 8); await p.seek(at + 400); steady(await p.watch(4), 4); return {'back after': back, **result}
CASES = {name[5:]: f for name, f in globals().items() if name.startswith('case_')}

async def trial(pw, case, o):
    began = time.monotonic(); origin, proxy, net = o.origin.rstrip('/'), None, None
    o.others = {int(x) for x in subprocess.run(['pgrep', '-f', 'ms-playwright/webkit.*WebContent'], capture_output=True, text=True).stdout.split()}
    if case in ('roam', 'lock'):
        net = Net(urllib.parse.urlsplit(origin).port); net.follow([(999, 32)]); proxy = await asyncio.start_server(net.accept, '127.0.0.1', 0); origin = f'http://127.0.0.1:{proxy.sockets[0].getsockname()[1]}'
    browser = await pw.webkit.launch()
    try:
        page = await (await browser.new_context(**pw.devices[o.device])).new_page(); page.set_default_timeout(40000); p = Page(page, net); await p.load(origin + '/')
        out = await CASES[case](p, o); out['speed Mb/s'] = round(await p.js("Number(localStorage.getItem('bloodyfin-speed'))") / 125000, 1); ok = not p.errors; out = out if ok else p.errors
        if o.shots: await page.screenshot(path=f'{o.shots}/{case}.png')
    except Exception as error:
        ok, out = False, {'error': str(error).split('\n')[0][:300]}
        try: out |= await p.js("() => ({at: v.currentTime, ready: v.readyState, height: v.videoHeight, status: document.querySelector('#status').textContent})")
        except Exception: pass
    finally:
        await browser.close()
        if proxy: proxy.close()
    print(f"{'ok  ' if ok else 'FAIL'} {case:8}{time.monotonic() - began:5.0f}s  {json.dumps(out, ensure_ascii=False)}", flush=True); return ok

async def main():
    args = argparse.ArgumentParser(); args.add_argument('origin'); args.add_argument('title'); args.add_argument('--cases', default=','.join(CASES)); args.add_argument('--minutes', type=float, default=10)
    args.add_argument('--height', type=int, default=1080, help='lines of the original'); args.add_argument('--device', default='iPhone 17'); args.add_argument('--shots'); o = args.parse_args()
    async with async_playwright() as pw: done = [await trial(pw, case, o) for case in o.cases.split(',')]
    sys.exit(not all(done))
if __name__ == '__main__': asyncio.run(main())
