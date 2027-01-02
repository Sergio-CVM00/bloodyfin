# Contributing to Bloodyfin

Bloodyfin does one thing: it plays your own films in a browser, from a machine that should barely notice. Fixes, tests on devices we do not have and changes that keep it that small are welcome.

## Report a problem

Look through the [open issues](https://github.com/Sergio-CVM00/bloodyfin-server/issues) first. Then tell us:

- What you did, what you expected and what happened.
- The commit (`git rev-parse --short HEAD`), `blood --version` and your system.
- For playback: the device, the browser and its version, and the server's `bloodyfin: playback` lines. They hold no titles.
- For a film that does not play or prepare: the output of `ffprobe -hide_banner FILE`, and your `ffmpeg -version`.

Remove private addresses, logins and film titles before you post. Do not attach films. If `tests/make-media.sh` can be changed to make one that fails the same way, that helps most.

**Security problems** do not go in an issue. Use [Report a vulnerability](https://github.com/Sergio-CVM00/bloodyfin-server/security/advisories/new), which only the maintainer can read.

## Where help is needed

- **Real phones.** The tests use browser engines with phone profiles. Nobody has recorded this version on a physical iPhone or Android phone.
- **Firefox on a Mac.** After changing quality by hand, it sometimes goes on showing 240 lines until the next jump.

[Requirements](docs/REQUIREMENTS.md#not-tested) lists what else has not been tested. For a new feature or a large change, open an issue before writing it.

## Set up

Build it as in [Get started](README.md#get-started). The tests also need:

- `ffmpeg` and `ffprobe`, with libx264, libx265 (10-bit), libsvtav1, AAC and AC-3.
- Python 3.9 or later, and [uv](https://docs.astral.sh/uv/) for the browser tests.
- The browsers: `uv run --with playwright playwright install chromium firefox webkit`. Playwright's WebKit does not run on every Linux distribution. If you do not have it, add `--browsers chromium,firefox` and say so in the pull request.

Make the test films and their copies once:

```sh
tests/make-media.sh /tmp/bf/media
./bloodyfin prepare /tmp/bf/media /tmp/bf/renditions
```

Check that `AV1 720p.mp4` is there: an ffmpeg without libsvtav1 leaves it out without a word.

## Check your change

Always, and after building again:

```sh
blood check && blood lint && blood test --release
```

Then what your change touches:

| You changed | Run |
| --- | --- |
| `web/` | `tests/browser.py /tmp/bf/media /tmp/bf/renditions` |
| `transcode.blood` | `./bloodyfin prepare /tmp/bf/media FOLDER` into an empty folder, with `--compact` at the end if you touched compact copies. Then `tests/check-renditions.py /tmp/bf/media FOLDER`, which only checks the copies it finds: look that none is missing. The copies of `Truncated.mp4` may lack its last frame, which is cut in half |
| How requests are served, or `deploy/bloodyfin.service` | `tests/service.sh ./bloodyfin /tmp/bf/media /tmp/bf/renditions`, on Linux with systemd |
| Speed or memory | `bench/jellyfin.py MEDIA RENDITIONS FILM` before and after, if you have Linux with systemd and cgroup v2, Docker without `sudo` and an Intel GPU. `FILM` is relative to `MEDIA`: an H.264 and AAC MP4 of 16 minutes or more, with a 540 copy |

`tests/browser.py` takes `--browsers chromium,firefox` and `--cases net-good,seeks` to run fewer. A stop in any network case is a failure. Close other heavy programs first: a busy machine makes starts slower.

`tests/live.py https://HOST:8787 'TITLE' --cases start --height 1080` plays a film from your own server over your own network, with an iPhone profile. It needs Playwright's WebKit, and `--height` is that of the original. The other cases need an MP4 over 22 minutes with copies at 240, 360 and 540 lines. `roam` and `lock` also need an address on the same computer, such as `http://127.0.0.1:8787`, which can be an SSH tunnel.

## Keep in mind

- The player is one file, `web/index.html`, with no dependencies.
- Every text in it is in English and Spanish, side by side: `say('Watch now', 'Ver ahora')` in the script and `data-es` in the page. Write both, unless the word is the same.
- Change `shell` in `web/sw.js` when the page and the service worker must change together.
- The browser database is called `reserva`. Renaming it loses the films people saved.
- A copy keeps every frame time and every keyframe of its original. A shifted keyframe leaves holes when quality changes.
- Never commit films, copies or `viewer.txt`. Test films are made by `tests/make-media.sh`.
- A number in the documentation comes from a run. Say on what machine.

## Send a pull request

1. Branch from `main` and keep to one change.
2. Add a test that fails without it, if a test can show it.
3. Update `docs/API.md` or `docs/REQUIREMENTS.md` if a promise changes.
4. Write commit titles as an instruction: "Keep answering when the service has a thread limit".
5. In the pull request, say what changes for whoever is watching, which checks you ran and what came out, including those you could not run.

What you send is published under the [MIT license](LICENSE) of the project.

Coding agents: read [AGENTS.md](AGENTS.md) too. Whoever opens the pull request answers for what it says.
