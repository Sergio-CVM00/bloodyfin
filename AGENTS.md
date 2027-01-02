This is a Blood package (`package.blood` + `.blood` files).
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check`, `blood lint` and `blood test --release` after edits.

- After changing `web/`, run `tests/browser.py` (see README). A stop in any network case is a failure.
- After changing `transcode.blood`, run `tests/check-renditions.py`: a shifted keyframe leaves holes when quality changes. And `tests/killed.py`: a copy made by two programs at once must never get a name.
- After changing how requests are served, or `deploy/bloodyfin.service`, run `tests/service.sh` on Linux: a run from a shell does not have the service's limits.
- Bump `shell` in `web/sw.js` when the page and the service worker must change together.
- The browser database is still called `reserva`: renaming it loses the films people saved.
- Never commit `viewer.txt`, media or renditions.
