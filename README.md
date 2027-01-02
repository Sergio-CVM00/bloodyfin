<div align="center">

<img src="docs/hero.png" alt="Bloodyfin, in dripping red letters over a sea of blood cut by a shark fin with a play button" width="100%">

### A video server for small machines and unreliable connections

[![Written in Blood](https://img.shields.io/badge/Written%20in-Blood-cf1020?style=for-the-badge)](https://blood-lang.org)

Watch your own videos in a browser.

[Get started](#get-started) · [CPU and RAM](#against-jellyfin) · [How Blood handles video](#how-blood-handles-video) · [Bad networks](#bad-networks) · [On your phone](#on-your-phone)

</div>

Bloodyfin runs on a home server and reads the same media folder you can use with Jellyfin. Point it at a compatible MP4 and it can serve the original straight away. If your connection often slows down, run `prepare` once. The browser can then switch to a smaller copy without asking the server to encode video while you watch.

**Already running Jellyfin?** Try Bloodyfin alongside it with the same files. It's a separate, single-user server. Running both adds memory use. The numbers below compare what each server costs on its own.

## Against Jellyfin

On an **Intel N150 mini PC**, serving five minutes of a 720p original took **0.08 seconds of CPU time** in Bloodyfin and **1.35–1.45 seconds** in Jellyfin 12.4. That's about **94% less CPU time in this test**. Neither server transcoded. The native Bloodyfin service delivered video segments. Jellyfin ran in Docker and delivered byte ranges covering roughly the same playback time. The requests and byte counts differed.

### What the web player uses

On an **Apple M4 Pro**, Bloodyfin used **9.85 MB of server RAM** while Chromium played a 720p video. The server spent **98 ms of CPU time** in the first 30 seconds, including the work of loading ahead. The browser ran separately.

| Bloodyfin server | Median RAM (RSS) | Average share of one core |
| --- | ---: | ---: |
| Fresh server at idle, 15 s | 4.33 MB | 0.26% |
| Web player streaming, 30 s | 9.85 MB | 0.33% |

These are medians from [three real playback runs](bench/README.md#what-does-the-web-player-use) with a ten-minute synthetic file. The player requested segments and built up about three minutes of video ahead of playback. Longer videos and more cached indexes can use more RAM.

### Sending the same bytes

To compare identical requests, we tested direct file delivery on an **Apple M4 Pro** with both servers running natively. Each sent the same 30 MiB of a synthetic 720p file over 30 seconds. We checked every byte. These are medians from three runs, with one client and one file in the library.

| Server process | Bloodyfin | Jellyfin 12.4 |
| --- | ---: | ---: |
| RAM at idle (RSS) | **6.70 MB** | 405.91 MB |
| RAM while serving (RSS) | **7.21 MB** | 408.75 MB |
| CPU time, 15 s idle | 27.7 ms | **6.1 ms** |
| CPU time, 30 s serving | **110 ms** | 716 ms |
| Average share of one core at idle | 0.18% | **0.04%** |
| Average share of one core while serving | **0.37%** | 2.39% |

Jellyfin used less CPU at idle. Bloodyfin used less RAM in both states and less CPU while sending the file. These are whole-process readings for direct HTTP range requests. The usual Bloodyfin player requests segments and uses additional memory for the index. Your library size, hardware and clients matter. [Run both tests or inspect the raw readings](bench/README.md).

## How Blood handles video

Blood compiles the server to a native executable. The JavaScript player runs in your browser. The server has two ways to send video.

- **Direct playback.** For an HTTP range request, [`send_file`](server.blood) calls Blood's `std.sys.Net.sendfile` to send just the requested bytes from the file to the socket, up to 256 KiB per call. This is the path measured on the Mac above.
- **Adaptive playback.** [`piece_of`](server.blood) keeps recently used MP4 indexes in memory. [`mp4.cut`](mp4.blood) uses the index to find a keyframe and read the ranges needed for the next segment. A change in file size or modification time makes the server reload the index.

How much does reusing the index help? We requested the **same 50 segments** from the same Blood binary. Forcing it to reload the index took **1.23 ms of CPU per segment**. Reusing the index took **0.85 ms**, about **31% less**. [The test](bench/README.md#what-does-the-mp4-index-save) isolates an implementation choice. A comparison between two different servers can't tell us how much the language alone saves.

### When smaller copies pay off

On the Intel N150, both servers used the same FFmpeg and Intel hardware encoder for the 540p test. Preparing a copy moves work to a time you choose.

| Five minutes of video on the N150 | Bloodyfin | Jellyfin 12.4 |
| --- | ---: | ---: |
| Original 720p, CPU time | 0.08 s | 1.35–1.45 s |
| 540p, CPU time to encode | 35.6–36.9 s once | 40.4–43.1 s per live conversion |
| 540p, CPU time to serve an existing copy | 0.03 s | Not measured |
| First complete 540p segment on loopback | 1–4 ms, prepared | 745–864 ms, live |
| Anonymous memory **after the full test** | 17 MB | 123–126 MB |

Preparing three sizes cost 60–63 seconds of CPU for five minutes of video. For a single viewing, live conversion can be cheaper. Three extra sizes for one 24-minute episode took about 230 MB of disk. Jellyfin can also serve versions you prepare in advance.

The N150 test ran twice with one viewer. It compared similar playback time using different requests. The memory reading excludes file cache and tells you what remained after the test. It isn't peak RAM. [See the method and limits](bench/README.md#how-much-work-moves-to-preparation).

## Bad networks

The browser loads video ahead and can switch quality at the next segment. In one Chromium test, the connection ran at 40 Mb/s for eight seconds, went silent for **30 seconds**, then recovered. Both players had the same 1080p source. Bloodyfin also had a prepared 720p copy available.

| Player | Most video buffered before the cut | Time stalled |
| --- | ---: | ---: |
| Bloodyfin, automatic quality | 44.97 s | **0 s** |
| Jellyfin, default settings | 14.25 s | 16.3 s |
| Jellyfin, manually capped at 4 Mb/s | 27.08 s | 3.5 s |

Bloodyfin switched from 1080p to 720p and back. The buffer already held more than 30 seconds when the connection dropped. If the connection drops before it can load enough, playback can still stop. [One simulated run per setting, with playback samples](bench/README.md#what-happens-during-a-dropout).

<details>
<summary>Slow links, tunnels and switching from Wi-Fi to mobile data</summary>

From tapping a film to moving pictures, then 45 seconds of watching. A stop is the film's clock standing still for more than 0.35 s. Each row is the range over six browser setups on a busy Mac, with a synthetic 720p film and a simulated network:

| Network | Start | Stops |
| --- | ---: | ---: |
| 40 Mb/s | 0.6 to 1.3 s | 0 |
| 1.2 and 0.8 Mb/s | 2.1 to 3.1 s | 0 |
| 0.45 Mb/s | 2.7 to 4.2 s | 0 |
| Swinging between 0.7 and 10 Mb/s | | 0 |
| Tunnel: 14 s of silence, 8 s at 3 Mb/s, then 6 s with no network | | 0 |
| Wi-Fi to 5G, old connections dead for 9 s | | 0 |

The setups are the engines of Safari 27.2 (iPhone 15 profile), Firefox 162 and Chromium 161 (computer and Pixel 7 profile), and Chrome 159 and Brave 159. None of them is a physical phone. Safari before 17.1 plays whole files instead of pieces. [Requirements](docs/REQUIREMENTS.md) lists every promise, how it was tested and what has not been.

</details>

## Is it a fit for your library?

Bloodyfin works well for one person watching in a browser. It reads episode names from local files, remembers your place in each browser and lets you save videos for offline playback. It leaves your originals alone.

Keep Jellyfin if you need TV apps, Chromecast, shared progress across devices, multiple profiles, subtitles or audio track selection. Bloodyfin has no built-in accounts. Keep it private.

<img src="docs/screens.png" alt="The player on a computer and an iPhone showing a red fractal" width="100%">

## Get started

You need a Mac with Apple silicon, or x86-64 Linux with AVX2, glibc and Clang 16 or later. Install [Blood](https://blood-lang.org) 0.0.25. To make copies you also need [ffmpeg](https://ffmpeg.org) and its `ffprobe`, with libx264 and AAC, and 10-bit libx265 for `--compact` without an Intel or AMD encoder.

```sh
curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.25
export PATH="$HOME/.blood/bin:$PATH"
```

Then build Bloodyfin and point it at your films. Run it from this folder, because it reads the player from `web/`.

```sh
git clone https://github.com/Sergio-CVM00/bloodyfin
cd bloodyfin
blood build --release -o bloodyfin

./bloodyfin prepare ~/Movies renditions     # optional: 720, 540, 360 and 240 lines
./bloodyfin ~/Movies                        # http://127.0.0.1:8787
```

MP4, M4V and MOV files appear at once, and play if your browser knows what is inside. Other formats, such as MKV, appear once `prepare` has made a copy. Keep `renditions` outside your films folder, and if you call it something else, start the server with `--renditions DIR`. The player is in English or Spanish, whichever the device asks for first.

> [!WARNING]
> Blood is early pre-alpha, and Bloodyfin is as young. Keep it on your private network, never on the open internet.

## On your phone

The server only answers on its own computer. [Tailscale](https://tailscale.com) gives it a private HTTPS address for your other devices:

1. Install Tailscale on the computer and on the phone, with the same account.
2. Leave Bloodyfin running. In another terminal, run `tailscale serve --bg --https=8787 http://127.0.0.1:8787`. If it prints a link to turn on HTTPS, follow it. `tailscale serve status` shows the address.
3. In the folder you started Bloodyfin from, write `viewer.txt` with exactly two lines. First the name and port, with no `https://` and no slash at the end. Then the Tailscale login that may watch, which must be the one on the phone. There is no need to restart.

   ```text
   your-computer.your-tailnet.ts.net:8787
   you@example.com
   ```

4. Open the address on the phone. On an iPhone, use Safari, tap **Share**, then **Add to Home Screen**.

[Watching on an iPhone](docs/IPHONE.md) covers saving films for a trip, what iOS does not allow and what to do when it fails. [Deployment](docs/DEPLOYMENT.md) keeps the server running on Linux and prepares new films every hour.

## Series

Files called `Show - S01E02.mp4` become a series. If there are `.nfo` files beside them, as Jellyfin and Kodi keep, Bloodyfin takes names from there: `tvshow.nfo` for the show, `season.nfo` for the season and one with the video's name for the episode. It looks nothing up on the internet. `bloodyfin prepare` takes a picture of each video from the video itself.

What you have seen and where you stopped stay in each browser. The server does not know.

## Every size

```sh
./bloodyfin prepare ~/Movies renditions --heights 1080,720,480,240
./bloodyfin prepare ~/Movies renditions --compact --quality 94
```

| Lines | 144 | 240 | 360 | 480 | 540 | 720 | 1080 | 1440 |
| --- | --: | --: | --: | --: | --: | --: | --: | --: |
| kb/s | 110 | 200 | 300 | 400 | 450 | 900 | 2200 | 4500 |

Every frame of a copy keeps its exact time, and every keyframe of the original is one in the copy. That is why a change of quality shows no jump.

`--compact` tries settings on three stretches of the film and keeps the smallest that reaches `--quality`, a [VMAF](https://github.com/Netflix/vmaf) score, where higher is closer to the original. An already well-compressed 24-minute 720p episode, with x265:

| Quality asked for | Score of the samples | Size of the copy |
| ---: | ---: | ---: |
| 95 | 95.1 | 81% |
| **94** (default) | 94.4 | 73% |
| 93 | 93.7 | 66% |

A copy that would save less than 15% is not made. To try another quality, use an empty folder: what is already made stays as it is. If your ffmpeg has no VMAF, it uses SSIM, a rougher guide.

Compact copies save data while you watch, not disk. **Keep the originals:** a film whose original is gone disappears from the library, even if its copies are there.

## Inside

```mermaid
flowchart LR
  O[Your films] --> F["bloodyfin prepare<br>ffmpeg, once"] --> R["renditions/<br>240, 360, 540, 720-hevc"]
  O --> C["bloodyfin<br>cuts at a keyframe"]
  R --> C
  C -- "8 seconds of film" --> P["Player<br>picks the next piece"]
  P -- "/stream/id/540/61000" --> C
```

| File | What is in it |
| --- | --- |
| [mp4.blood](mp4.blood) | Reads MP4 indexes and cuts pieces, without converting |
| [server.blood](server.blood) | Routes, indexes kept in memory, byte ranges |
| [transcode.blood](transcode.blood) | Sizes, compression, choice of encoder: bloodletter, a graphics chip or ffmpeg |
| [library.blood](library.blood) | Films and their renditions |
| [series.blood](series.blood) | Shows, seasons and episodes, from `.nfo` files and names |
| [web/index.html](web/index.html) | The whole player, with no dependencies |

The [HTTP interface](docs/API.md) is small enough to use from a script.

## Contributing

Bug reports, tests on real phones and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) says how to run the tests and which ones each change needs.

## Naming compliance

After [Anomaly's statement on product names](https://x.com/anomalyco/status/2138864061211140546), we audited Bloodyfin.

- [x] Written in Blood.
- [x] Starts with Blood.
- [x] Sounds like a death metal album.
- [x] Even the shark has a play button.
- [ ] Every dependency starts with Blood.

We brought in a video encoder called [Bloodletter](https://github.com/Sergio-CVM00/bloodletter). It still uses FFmpeg.

We're looking into it.

## License

[MIT](LICENSE).
