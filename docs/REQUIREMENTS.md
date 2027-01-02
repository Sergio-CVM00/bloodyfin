# Requirements

Each promise, how it is checked and what came out on 2026-12-31. `B` is `tests/browser.py`, `L` is `tests/live.py`, `R` is `tests/check-renditions.py`, `U` is `blood test --release`. The films are the synthetic ones from `tests/make-media.sh` unless it says otherwise.

Browser engines: WebKit 27.2 with an iPhone 15 profile, Firefox 162, Chromium 161 with and without a Pixel 7 profile, Chrome 159 and Brave 159, on an Apple silicon Mac.

The N150 is a mini PC with an Intel N150 processor.

## Playback

| | Requirement | Check | Result |
| --- | --- | --- | --- |
| P1 | Moving pictures within 1.5 s of the tap on a good connection | B `net-good` | 6 of 6 browsers, 0.64 to 1.28 s on a busy Mac |
| P2 | No stop at 1.2 and 0.8 Mb/s | B `net-1.2`, `net-0.8` | 6 of 6 browsers each, start 2.1 to 3.1 s |
| P3 | No stop at 0.45 Mb/s | B `net-0.45` | 6 of 6 browsers, start 2.7 to 4.2 s |
| P4 | No stop while the speed swings between 0.7 and 10 Mb/s | B `net-wave` | 6 of 6 browsers |
| P5 | No stop through 14 silent seconds, 8 at 3 Mb/s and then 6 without network | B `net-tunnel` | 6 of 6 browsers |
| P6 | No stop when changing network leaves connections dead for 9 s | B `net-wifi-to-5g` | 6 of 6 browsers |
| P7 | Seeks forward and back continue without a stop | B `seeks` | 6 of 6 browsers |
| P8 | Reaches the end and plays again | B `end` | 6 of 6 browsers |
| P9 | Continues where it was after a reload | B `resume` | 6 of 6 browsers |
| P10 | Survives twelve quick changes of film | B `switching` | 6 of 6 browsers |
| P11 | Quality can be fixed by hand and changes without a stop, HEVC included where it plays | B `quality` | 5 of 6 browsers. Firefox on a Mac sometimes goes on showing 240 lines until the next jump, without stopping. Earlier versions do it too |
| P12 | A film saved at 360 lines plays with the server gone | B `offline` | 6 of 6 browsers, also when the server stays silent instead of refusing: open in under 10 s |
| P13 | Browsers without Media Source Extensions play whole files | B `plain` | 6 of 6 browsers |
| P14 | The same through private HTTPS from the N150, with real films and while it prepares others | By hand, 30 s, a seek to minute 10 and 12 s more | WebKit, Firefox, Chrome, Brave and Pixel profile: start 0.5 to 1.3 s, seek 0.2 to 0.7 s, no stops |
| P15 | A jump to where only a hair of picture is left fetches the rest | B `edge` | WebKit, Firefox, Chromium, Chrome, Brave and Pixel profile. The version before stayed waiting for ever in Chromium |
| P16 | WebKit throwing away data without a word does not stop a jump | B `deaf` | 6 of 6 browsers |
| P17 | An iPhone 17 profile shows the 1080-line original over home Wi-Fi, from the N150 | L `start`, `seeks`, `long`, about 40 Mb/s | 1080 from the first picture in 0.75 s, jumps in 0.5 to 0.9 s, 10 minutes with no stop and no frame lost |
| P18 | The same going from Wi-Fi to mobile, 9 s silent, then 20 s with no network | L `roam` | No stop in 75 s |
| P19 | Goes on after 40 s with the page stopped and its connections dead, as when the phone locks | L `lock` | Back in 3.6 s, and a jump after it works |

A stop is the film's clock standing still for more than 0.35 s. Network cases last 45 s.

## Series

| | Requirement | Check | Result |
| --- | --- | --- | --- |
| E1 | Shows, seasons and names from `.nfo` files, or from `S01E02` in the file name | U, B `series` | 6 of 6 browsers |
| E2 | A picture of each video, also of one cut short, and none served for a video without it | U, B `series` | 6 of 6 browsers |
| E3 | The next episode starts 8 seconds after the end, also in the next season, and can be cancelled | B `series` | 6 of 6 browsers |
| E4 | Seen episodes are marked, and opening the page goes to the one that follows | B `series` | 6 of 6 browsers |
| E5 | Films saved and places kept by earlier versions are still there | A film saved and a place kept with 1.0.1, opened with this version, also with no server | WebKit, Firefox and Chromium |
| E6 | The player is in English or Spanish, whichever the device asks for first, and in English if it asks for neither | B `language` | WebKit, Firefox, Chromium, Chrome and Pixel profile |

## Formats

| | Requirement | Check | Result |
| --- | --- | --- | --- |
| F1 | H.264, HEVC 10-bit, AV1, Matroska with AC-3, 2160 lines, variable frame rate and no sound all play, as the original or as a copy | B `formats` | 6 of 6 browsers. The 2160-line film was watched as its 540-line copy |
| F2 | A film cut short does not stop the server or the page | B `truncated`, U | 6 of 6 browsers |
| F3 | A damaged index is refused or cut, never a crash: every byte of one index flipped three ways | U | Pass |
| F4 | HEVC and AV1 get the exact codec name browsers ask for | U | Pass |

## Renditions

| | Requirement | Check | Result |
| --- | --- | --- | --- |
| T1 | Copies at 144, 240, 360, 480, 540, 720, 1080 and 1440 lines, never above the original's | R, U | 45 of 45 copies on a Mac, and 53 of 53 on Linux with an AMD encoder and `--heights 144,240,360,480,540,720,1080,1440`. The last frame of the film cut short is broken, and its 5 copies leave it out |
| T2 | Same frames at the same times, and every keyframe kept | R | Off by 0.0 ms in all of them |
| T3 | Works with Apple, Intel and software encoders | `prepare` on a Mac and an Intel N150 | Pass |
| T4 | Compact copies reach the VMAF asked for in the samples | Real 24-minute episode at 93, 94 and 95 | 93.7, 94.4 and 95.1 |
| T5 | Originals are never written | Media is mounted read-only in the Intel runs | Pass |
| T6 | Copies by bloodletter hold T1 and T2, and what it refuses goes to ffmpeg | R on 29 films on a Mac and 5 on the N150; B `formats`, `truncated`, `seeks`, `end`, `switching`, `net-0.8`, `net-wave` | 91 of 97 and 19 of 19 copies. The other 6, of a film cut short and one cut between keyframes, differ in the same way with ffmpeg. 21 of 21 in browsers |

## Server

Measured on the N150 with a real library of 74 films.

| | Requirement | Check | Result |
| --- | --- | --- | --- |
| S1 | At most half the processor time per piece of the version before | 707 pieces, both versions in turn | 1.5 ms against 5.8 ms |
| S2 | Every film can be cut at the start and at minute 10, original and copy | 296 requests | 296 of 296 |
| S3 | 24 viewers at once stay under 128 MB | 74 films at random, `MALLOC_MMAP_THRESHOLD_=262144` | 95 MB |
| S4 | Only local requests, or the configured viewer through the proxy | U | Pass |
| S5 | Files outside the library cannot be reached, by path or by link | U | Pass |
| S6 | Answers as a systemd service with a limit of 32, 64, 128 or 256 threads, or none, also behind 40 silent connections | `tests/service.sh` | 5 of 5: under 20 ms, and 5 to 50 s behind the silent ones |

## To run it

| | Needs | Tested with |
| --- | --- | --- |
| Build | Blood 0.0.25, and Clang 16 or later on Linux | macOS arm64 and Linux x86-64. Blood 0.0.28 also builds it and passes `U` on Linux |
| Serve | macOS arm64, or Linux x86-64 with AVX2 and glibc | macOS 27, Pop!_OS with an Intel N150 |
| Prepare | bloodletter is optional. ffmpeg with libx264 and aac, and libx265 for `--compact` without an Intel encoder. libvmaf is optional | Homebrew ffmpeg, Jellyfin 12.4 image |
| Browser tests | uv, Chrome and Brave if you name them | macOS. On Linux only Chromium: 19 of 19 cases |

## Not tested

- Watching at 1440 or 2160 lines: the 1440 copy was checked frame by frame, not played.
- The next episode by itself with an iPhone in full screen or locked. Each platform decides whether a page may go on.
- This version on a physical iPhone or Android phone. The iPhone profile uses a Mac's decoder and network, and `lock` stops the page's process: it is not iOS.
- The real Safari application, AirPlay and picture in picture.
- Firefox before 162 and Chrome before 159. The old builds tried could not decode any video, or did not finish, on this macOS.
- Safari 16.4's engine played everything as whole files. There, changing quality by hand reloads the film, with a pause of about 0.7 s.
- HDR films: they are converted without tone mapping, so colours may look flat.
- Windows.

## Not supported

External or embedded subtitles that are not burned into the picture, and choosing between several sound tracks: copies use the first.
