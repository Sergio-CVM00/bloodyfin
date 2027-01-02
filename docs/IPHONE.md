# Watching on an iPhone

First set up the private address, as in [On your phone](../README.md#on-your-phone). On a phone in Spanish, so are the player's buttons.

<img src="iphone.png" alt="An episode ready to watch, the same one playing, and the same one saved on the phone" width="100%">

1. Open **Tailscale** and turn it on, with the login written in `viewer.txt`.
2. In **Safari**, open your address, such as `https://your-computer.your-tailnet.ts.net:8787`. It asks for no password: the server knows you by your Tailscale login.
3. Tap **Share**, then **Add to Home Screen**. From now on, open Bloodyfin from its icon.
4. Choose a film and tap **Watch now**. Leave **Quality** on **Automatic**: it shows the original when the network allows it.

## With no connection

Open Bloodyfin from its icon, choose the film and tap **Save offline**. Keep it on the screen until **Delete copy** appears. If it is cut, tap again and it goes on from there.

**Automatic** saves the original of MP4, M4V and MOV files, even if the phone cannot play what is inside, and a copy of any other. Choose **540p** first, if it is offered, to use less space or when the original does not play. Before a trip, turn on airplane mode and check that it plays.

## When it fails

| You see | Do this |
| --- | --- |
| Safari cannot find the server | Turn Tailscale on. If it is on, the computer is off or has no network |
| `403 Forbidden` | Tailscale is on with another login, or `viewer.txt` is missing or does not match the address, port included |
| The library is empty, or a saved film is missing | You are in Safari and saved it from the icon, or the other way round. iOS keeps them apart |

## What iOS does not allow or guarantee

- A download stops when you lock the phone or change to another app. Bloodyfin asks it to keep the screen on.
- iOS may delete saved films if the phone runs out of space. The originals stay on the computer.
- Locking the phone may pause the video. Unlock and tap play: it goes on from the same point.
- With the video in full screen or the phone locked, the next episode may wait for you to tap.
