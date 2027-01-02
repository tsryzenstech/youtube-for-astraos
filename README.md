<img src="app/icon.png" width="96" alt="">

# YouTube (for astraOS)

YouTube on [astraOS](https://github.com/tnuproject/astraos), drawn by astraOS itself: an app in Lyra with
**Bubble Motion**, no web page and no browser inside.

> **Not affiliated with Google LLC.** This is an unofficial app. Google LLC neither made, approves nor
> supports it. YouTube and its logo are trademarks of Google LLC; they are used here only to say which service the app shows.

## What it does

- **Search** with suggestions, by video, channel, playlist, live, length and week; an address pasted into the field opens at once.
- **The player**: up to 2160p60, subtitles, speed, full screen, a small player in the corner while you go on
  looking around, a small window of its own, the next video by itself, comments and similar videos beside it.
- **Channels** with their videos, shorts, live streams and playlists.
- **Subscriptions, history, Watch later, liked videos and playlists of your own**, kept on this computer only.
  Channels you already follow can be brought in with the file `subscriptions.csv` of Google Takeout.
- The keys of the site: space or K, J and L, the arrows, F, M, / and Esc. The keys for play and pause and the
  player in the Control Center of astraOS work too.

There is **no sign-in**: the app has no account, writes no comments and sends no likes to YouTube.

## Good to know

- YouTube's own interface for other programs allows playing only inside its web player. This app does not use
  it: the pages and the addresses of the videos are read by [yt-dlp](https://github.com/yt-dlp/yt-dlp).
  YouTube's terms do not provide for that, and its advertising does not come along. Whoever wants the
  makers to earn from a view can open the video on the site with one press.
- Protected films, videos with an age check and those only for members do not play: the app gets around none of that.
- YouTube changes often. When videos stop playing, a new version of this app with a newer yt-dlp is needed.

## What it is made with

- `app/src`, the app in Lyra.
- `app/bin/engine.py`, which asks yt-dlp and hands the film on to the player, piece by piece, at an address that only this computer can reach.
- `app/bin/yt-dlp`, **[yt-dlp](https://github.com/yt-dlp/yt-dlp)** 2026.12.12, unchanged, as its makers publish it (The Unlicense).
- **[mpv](https://mpv.io)**, which astraOS brings along, plays the film.

## On phones

The phone version is written in Lyra too (`app/phone/src`): search with suggestions, topics, channels, shorts, playlists,
subscriptions and one's own lists. It has no yt-dlp in it: lists come from what the site gives to every visitor, and videos are
shown by **YouTube's own player for other sites and apps**, with its advertising and everything else that belongs to it.

Since 2.2 there are also Shorts, one after the other with the next one below; playlists of one's own; the chapters that a video
names in its words; comments with their answers, by the best or the newest; the last searches; and channels that are not to
be shown. All of it stays on the phone. The player is YouTube's own and is never covered: while one looks at something else,
the video waits, as the terms of that player want it.

## Building

    bash pack.sh OUT.apkg KEY

makes the package with the tool `apkg` of astraOS. There is nothing to compile.

## Links

Addresses of `youtube.com` and `youtu.be` that are tapped in another app open here, at the right place; links to other services open in
their app, when one is installed.

## Licence

GNU GPL, version 3 or later; yt-dlp under The Unlicense. The icon belongs to Google LLC and is not covered by it.
