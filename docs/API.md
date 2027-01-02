# HTTP interface

`GET` and `HEAD` only. `{name}` is `original` or a rendition such as `540` or `720-hevc`.

| Path | Answer |
| --- | --- |
| `/api/library` | Every film: `id`, `title`, `size`, `direct` (browsers may open the original), `renditions` (`name`, `size`), `name` (from its `.nfo`), `show`, `season`, `season_name`, `episode` and `still` (there is a picture). `show` is empty for what is not an episode |
| `/still/{id}` | A JPEG 320 pixels wide |
| `/stream/{id}/{name}/{ms}` | Fragmented MP4 from the keyframe at or before `ms`, 8 seconds or up to the next keyframe |
| `/media/{id}/{name}` | The whole file, with byte ranges. `/media/{id}` is the original |
| `/report/{phone}/{start_ms}/{played_ms}/{stalls}/{stalled_ms}/{kbps}/{pieces}/{reduced}` | Writes one line to the log. The player sends one per minute, without titles |

A piece carries `X-Start` (its keyframe), `X-Next` (where the following piece starts, absent at the end) and `X-Duration`, in milliseconds, and its codecs in `Content-Type`.

| Status | When |
| --- | --- |
| 400 | The time or a report number is not a number |
| 403 | The `Host` is not local and `viewer.txt` does not allow the request |
| 404 | No such film or rendition |
| 415 | The file cannot be cut: another codec, unusual edit lists, over 60 seconds between keyframes, or a truncated copy |
| 416 | A byte range outside the file |
