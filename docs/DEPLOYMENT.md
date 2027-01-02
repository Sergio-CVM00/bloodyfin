# Deployment

## Linux binary

On the Linux machine itself, `blood build --release -o bloodyfin` is enough. It needs Clang 16 or later.

Without Blood there, `tools/build-linux.sh HOST OUTPUT` compiles on a Mac, links on an x86-64 Linux `HOST` with gcc over SSH and leaves the binary on the Mac, in `OUTPUT`. Copy it to a checkout of the same commit on Linux, as `bloodyfin`, and go on there.

## Service

The units expect your films in `~/Videos`, which must exist. If they are elsewhere, change `%h/Videos` in both `.service` files first. After building, on Linux and from the repository's folder:

```sh
root=~/services/bloodyfin version=$(git rev-parse --short HEAD)
mkdir -p "$root/$version" "$root/renditions" ~/.config/systemd/user
cp -R bloodyfin web deploy "$root/$version/"
if [ -f viewer.txt ]; then cp viewer.txt "$root/$version/"; fi
ln -sfn "$version" "$root/current"
cp deploy/*.service deploy/*.timer ~/.config/systemd/user/
```

Each version keeps its own directory and `current` is a link, so going back is switching the link and restarting. The service reads `viewer.txt` from `current/` and the copies from `~/services/bloodyfin/renditions`. Move there the ones you already have.

Then choose the ffmpeg that prepares new films:

- **The system's:** remove `--tools` and the path after it from `~/.config/systemd/user/bloodyfin-prepare.service`.
- **Jellyfin's**, for systems whose own ffmpeg cannot use the Intel encoder: `deploy/jellyfin` has wrappers that run it from its image, and the unit already uses them. They need Docker without `sudo`, and `docker pull ghcr.io/jellyfin/jellyfin:12.4`.

Stop the server you started by hand, and start the service:

```sh
systemctl --user daemon-reload
systemctl --user enable --now bloodyfin.service bloodyfin-prepare.timer
loginctl enable-linger "$USER"     # keeps it running when you log out
```

### Bloodletter

Bloodletter makes the smaller copies with the processor alone. How much faster depends on the film: in seven jobs on an Intel N150 it went from 2.2 to 0.9 times as fast as ffmpeg, with 26 to 58% less processor time in all of them. `prepare` uses it when it finds a program called `bloodletter` in the `--tools` directory, or in `PATH` when there is no `--tools`. The timer has `--tools`, so there the program goes to `deploy/jellyfin/bloodletter` of the release, built on Linux as Bloodletter's README says.

Films it does not handle go to ffmpeg, which `prepare` still needs for that, for stills, for `ffprobe` and for `--compact`.

The Intel encoder leaves more of the processor free, about 12 seconds of it for a minute of film in three sizes against 20 to 25, and its copies look worse. `--encoder vaapi` goes back to it.

## Watching from other devices

The server listens on 127.0.0.1 and must stay there. Put Tailscale Serve in front for private HTTPS:

```sh
tailscale serve --bg --https=8787 http://127.0.0.1:8787
```

Then write `viewer.txt` in the working directory, with exactly two lines: the host with its port, without `https://` or a slash at the end, and the Tailscale login allowed to watch. It is read on every request, so there is no need to restart. Any other request that is not local gets a 403. Never commit that file.

## Is it going well?

```sh
journalctl --user -u bloodyfin | grep playback
```

`phone=1` is a browser without `MediaSource`, which usually means an iPhone. `stalls` counts stops of half a second or more, and `reduced` counts pieces from a version smaller than the largest file.

## From a Mac

Once built, `mac/Bloodyfin.command` opens Bloodyfin with the films in `~/Movies/Bloodyfin`. It can first copy an MP4 or M4V from the server's `~/Videos` over SSH. For that, `~/.ssh/config` needs a host called `mini-pc` that connects without asking anything, and both computers need Python 3.9 or later. Its messages are in Spanish.
