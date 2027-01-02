#!/bin/bash
# Makes the synthetic videos the browser tests play. usage: tests/make-media.sh DIR
set -euo pipefail
mkdir -p "${1:?usage: make-media.sh DIR}" && cd "$1"
f() { ffmpeg -nostdin -v error -y "$@"; }
picture() { echo "testsrc2=s=$1:r=$2:d=$3,drawbox=x='mod(t*240\,iw)':y=ih/2:w=40:h=40:c=red:t=fill"; }
sound() { echo "sine=f=440:b=2:r=48000:d=$1"; }
h264=(-c:v libx264 -preset veryfast -pix_fmt yuv420p -bf 3 -g 240 -c:a aac -b:a 128k -movflags +faststart)
f -f lavfi -i "$(picture 1280x720 24 180)" -f lavfi -i "$(sound 180)" "${h264[@]}" -b:v 1500k "Long 720p.mp4" &
f -f lavfi -i "$(picture 1280x720 30 40)" -f lavfi -i "$(sound 40)" -vf "select='not(eq(mod(n\,5)\,3))'" -fps_mode vfr "${h264[@]}" -b:v 1500k "Variable rate.mp4" &
f -f lavfi -i "$(picture 1920x1080 24 40)" -f lavfi -i "$(sound 40)" -c:v libx265 -preset ultrafast -pix_fmt yuv420p10le -x265-params log-level=error -tag:v hvc1 -b:v 2500k -c:a aac "HEVC 1080p.mp4" &
f -f lavfi -i "$(picture 1280x720 24 40)" -f lavfi -i "$(sound 40)" -c:v libsvtav1 -preset 10 -b:v 1000k -c:a aac "AV1 720p.mp4" 2>/dev/null &
f -f lavfi -i "$(picture 1280x720 24 40)" -f lavfi -i "$(sound 40)" "${h264[@]:0:10}" -b:v 1500k -c:a ac3 "Matroska.mkv" &
f -f lavfi -i "$(picture 3840x2160 24 20)" -f lavfi -i "$(sound 20)" "${h264[@]}" -b:v 12000k "UHD 2160p.mp4" &
f -f lavfi -i "$(picture 1280x720 24 40)" "${h264[@]:0:10}" -b:v 1500k -an "Silent.mp4" &
episode() { # number, seconds, title, file
  f -f lavfi -i "$(picture 640x360 24 $2)" -f lavfi -i "$(sound $2)" "${h264[@]}" -g 48 -b:v 400k "$4.mp4"
  echo "<episodedetails><title>$3</title><season>${1%.*}</season><episode>${1#*.}</episode></episodedetails>" >"$4.nfo"
}
mkdir -p "Salt/Season 1" "Salt/Season 2"
echo "<tvshow><title>Salt &amp; Bone</title></tvshow>" >Salt/tvshow.nfo
echo "<season><title>The Reef</title><seasonnumber>1</seasonnumber></season>" >"Salt/Season 1/season.nfo"
episode 1.1 30 "Low tide" "Salt/Season 1/Salt - S01E01" &
episode 1.2 30 "Red water" "Salt/Season 1/Salt - S01E02" &
episode 2.1 30 "Undertow" "Salt/Season 2/Salt - S02E01" &
wait
head -c 3000000 "Long 720p.mp4" >"Truncated.mp4"
