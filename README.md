<div align="center">

<img src="docs/hero.png" alt="Bloodyfin, in dripping red letters over a sea of blood cut by a shark fin with a play button" width="100%">

### Video that doesn't clot.

A private video server written in [Blood](https://blood-lang.org).<br>
About a second from tap to picture on good Wi-Fi. Through tunnels, dead Wi-Fi and 0.45 Mb/s, without a stop.

[Get started](#get-started) · [On your phone](#on-your-phone) · [Against Jellyfin](#against-jellyfin) · [Bad networks](#bad-networks) · [Contributing](CONTRIBUTING.md)

</div>

Point it at a folder of films and open the page on your phone. Bloodyfin cuts each film into short pieces as you watch, straight from the file, and picks the quality of every piece. Nothing is converted while you wait, because the smaller copies were made beforehand.

<img src="docs/screens.png" alt="The player on a computer and on an iPhone, with a red fractal playing" width="100%">

- **Starts at once, and stays on.** Up to three minutes ready ahead. A connection that goes silent is dropped and picked up where it was.
- **Every size, from 144 to 1440 lines.** Made with Intel, Apple or plain CPU encoding, frame by frame in step with the original.
- **Smaller, with proof.** `--compact` looks for the smallest HEVC copy that still reaches the quality score you ask for.
- **Opens what browsers can't.** `prepare` makes copies any browser can play of MKV, AVI, HEVC, AV1 and 10-bit films.
- **Knows what comes next.** Seasons, episode names and a picture of each, what you have seen, and the next episode by itself. After three in a row it asks if you are still there.
- **Works on a plane.** Save a film in any size and watch it with no connection.
- **Keeps to itself.** It only answers on its own computer and has no accounts. Playback figures go to your own server's log, without titles. It never writes to your originals.

## Get started

You need a Mac with Apple silicon, or x86-64 Linux with AVX2, glibc and Clang 16 or later. Install [Blood](https://blood-lang.org) 0.0.25. To make copies you also need [ffmpeg](https://ffmpeg.org) and its `ffprobe`, with libx264 and AAC, and 10-bit libx265 for `--compact` without an Intel or AMD encoder.

```sh
curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.25
export PATH="$HOME/.blood/bin:$PATH"
```

Then build Bloodyfin and point it at your films. Run it from this folder, because it reads the player from `web/`.

```sh
git clone https://github.com/Sergio-CVM00/bloodyfin-server
cd bloodyfin-server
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

## Against Jellyfin

[Jellyfin](https://github.com/jellyfin/jellyfin) is a whole media centre. Bloodyfin does one thing, playing your films in a browser. The same film on the same small machine:

<img src="docs/duel.png" alt="Five minutes of the same film. Processor at original quality: Bloodyfin 0.08 seconds, Jellyfin 1.35 to 1.45. Processor at 540 lines: Bloodyfin 35.6 to 36.9 seconds once, beforehand, Jellyfin 40.4 to 43.1 every time you watch. Wait for the first piece at 540 lines: 1 to 4 against 745 to 864 milliseconds. Memory: 17 against 123 to 126 MB" width="100%">

**Measured with the same encoder.** For these numbers both used the same ffmpeg and the same Intel encoder, and it costs them about the same. Bloodyfin does it once, before you press play, and then serving those five minutes takes 0.03 seconds of processor. So:

- Watched **once** at 540 lines, it is a draw. If you also make 360 and 240 lines, those five minutes cost 60 to 63 seconds and Jellyfin spends less.
- From the **second** time on, Bloodyfin spends less, because Jellyfin converts again.
- The wait comes back every time Jellyfin has to start converting, as when you press play or jump far.
- The price is disk: about 230 MB for three sizes of a 24-minute episode, made in some three and a half minutes.

Jellyfin can also use smaller versions you make yourself, and then it would not convert either.

**How it was measured.** Twice, with [`bench/jellyfin.py`](bench/jellyfin.py): one 720p episode, one viewer, Jellyfin 12.4 in a clean container with Intel encoding on. The wait is the time to receive the first whole piece on the same computer, so your network and the player come on top. Memory is what each server holds after the test, without the disk cache or the converter. Picture quality and several viewers at once were not compared.

| | Bloodyfin | Jellyfin |
| --- | --- | --- |
| Smaller sizes | Made beforehand | Made while you watch |
| Disk for smaller sizes | Yes, for as long as you keep them | Only a temporary cache |
| A film you have just added | The original, if a browser can play it, until you run `prepare` | Any size, right away |
| Changing quality | At the next piece, without a stop | Starts a new conversion |
| Watching offline | In the browser | In some of its apps |
| Apps for TV, consoles and Chromecast | No | **Yes** |
| Seasons, seen episodes and the next one by itself | Yes | Yes |
| Going on from another device | No, each one keeps its own place | **Yes** |
| Users, profiles and parental control | No | **Yes** |
| Posters and descriptions from the internet | No, a picture from the film itself | **Yes** |
| Subtitles and choice of audio track | No | **Yes** |
| Music, photos, books and live TV | No | **Yes** |
| HDR to normal colours | No | **Yes** |
| Age | New | Years of work by a large community |

**Choose Jellyfin** for a living room, a family or a large collection. **Choose Bloodyfin** for your own films on your own phone, from a machine that should barely notice. They can share the same folder.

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

## Bad networks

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
