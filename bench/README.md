# Measuring Bloodyfin

Each test answers a different question. Use the same hardware, endpoint and workload on both sides when comparing your own numbers.

## What does the web player use?

[Raw readings](results/player-m4-pro.json) · [Test script](player.py) · Apple M4 Pro, macOS 27, Blood 0.0.25, Chromium 161.0.8219.4.

The test launches a fresh release server for each of three trials. First it measures 15 seconds at idle. Then a fresh headless Chromium context opens the library and plays a ten-minute synthetic 720p MP4 on loopback. We sample the server for 30 seconds starting at the play click, including initial buffering. No other quality levels are available. Each trial checks that the player used `/stream/`, never fell back to `/media/`, and played at least 28 seconds at 720p. CPU and memory figures exclude the browser and the cost of generating the test file.

The median server RSS was 9.85 MB during playback. The largest of the sampled RSS values in any run was 10.26 MB. The direct file test below uses a different fixture, request rate and warm-up. Subtracting these measurements would not isolate the cost of the index.

From the repo root, after building the release server and installing FFmpeg with libx264, run

```sh
uv run --with playwright==1.66.1 playwright install chromium
uv run --with psutil==7.2.2 --with playwright==1.66.1 python bench/player.py > player.json
```

## What does serving the original cost?

[Raw readings](results/direct-m4-pro.json) · [Test script](direct.py) · Apple M4 Pro, macOS 27, Blood 0.0.25 release build at `7558aa8`, Jellyfin 12.4.0, both native.

From the repo root, build the binary and run the test with [uv](https://docs.astral.sh/uv/), FFmpeg with libx264 and an unpacked Jellyfin distribution including its web client. Supply the executable inside that distribution.

```sh
blood build --release -o bloodyfin
uv run --with psutil==7.2.2 python bench/direct.py /path/to/jellyfin > direct.json
uv run --with psutil==7.2.2 python bench/index_cost.py > index.json
```

The first script starts two temporary servers with a one-file library. FFmpeg generates a 40-second 720p MP4. The client asks each server for the same 30 consecutive 1 MiB ranges on loopback. It checks every HTTP 206 response against the file. The client issues one request per second during measurement, about 8.39 Mb/s. There is no browser, decoding or conversion in this test. Jellyfin handles authenticated requests. Bloodyfin runs in its local single-user mode.

After a warm-up of 30 requests per server and a 20-second pause, each server gets 15 seconds idle and 30 seconds serving data. The order alternates across three pairs of runs. Both processes stay up throughout. Each cell below is the median of three per-run values.

| Server and workload | RAM, median RSS | CPU time | Average share of one core |
| --- | ---: | ---: | ---: |
| Bloodyfin idle, 15 s | 6.70 MB | 27.7 ms | 0.184% |
| Jellyfin idle, 15 s | 405.91 MB | 6.1 ms | 0.041% |
| Bloodyfin serving, 30 s | 7.21 MB | 110.4 ms | 0.368% |
| Jellyfin serving, 30 s | 408.75 MB | 716.5 ms | 2.388% |

RSS is the server process's resident memory sampled ten times a second, in decimal MB. It includes shared pages. A sampled maximum can miss short spikes. CPU time is the change in user plus system time for that process. Divide it by wall time and multiply by 100 for the share of one core. Neither measure includes child processes. CPU clock speed alone cannot tell you how much work a request took.

These are short samples on a working Mac. Background tasks can move the results. Serving CPU time ranged from 86 to 117 ms for Bloodyfin and 523 to 1,618 ms for Jellyfin. The JSON's request timings include the client's file check. The numbers say little about large libraries, long-term memory use or a busy household.

## What does the MP4 index save?

[Raw readings](results/index-m4-pro.json) · [Test script](index_cost.py) · Same Mac and Bloodyfin release build.

The second script exercises the adaptive endpoint. It creates a ten-minute 720p MP4 and warms the server. Each pass requests the same 50 positions, 11 seconds apart. SHA-256 checks ensure the returned fragments match across passes. In one condition the file stays unchanged. In the other, the client changes its modification time before each request so the server has to read and store the index again. The file contents stay the same.

The median of five batch averages was **0.8510 ms of server CPU per request with reuse** and **1.2294 ms with invalidation**. That is a 30.8% reduction. The order alternated. This includes cache replacement costs and measures one choice in the Blood implementation. It cannot isolate the effect of the programming language.

## How much work moves to preparation?

[Linux test script](jellyfin.py) · [Intel N150 results](../README.md#against-jellyfin)

The earlier Linux comparison ran twice with one viewer, a warm disk cache, a 720p episode and Jellyfin 12.4 in a fresh container. For original quality, Jellyfin served byte ranges estimated from the average bitrate. Bloodyfin returned keyframe-aligned fragments. Both delivered about five minutes of video, with different requests and byte counts.

The 540p test used the same five-minute cut, FFmpeg and Intel VAAPI encoder. Jellyfin's live CPU time covers its container. The one-time Bloodyfin figure sums the preparation tool containers. It excludes the parent process. The first-piece timer covers reception of a complete segment on loopback at startup or after a seek. The player still has to decode and display it. Anonymous cgroup memory was read after the benchmark, excluding file cache. It cannot be compared directly to Mac RSS. The test did not compare quality or simultaneous viewers.

## What happens during a dropout?

[Chromium measurements](results/outage-chromium.json) · One run per setting, 45 seconds sampled after playback started.

The simulated link delivered 40 Mb/s for 8 seconds, then no data for 30 seconds, then 40 Mb/s again. The video was the same 1080p input at 8 Mb/s. Bloodyfin also had a prepared 720p copy. The Jellyfin version was 12.4. The archived results do not record the exact Chromium build or measured bitrate of the prepared copy. Each row is [elapsed milliseconds, playback position in seconds, seconds buffered ahead, video height, ready state]. `ahead_at_tunnel` is the maximum buffer observed before the cut. Each entry in `stops` gives the onset and duration in seconds of a playback clock pause longer than 350 ms. The 4 Mb/s cap was a separate Jellyfin run.

The player can keep going only while it has video buffered. A slower connection before the cut or an earlier outage can exhaust that reserve.
