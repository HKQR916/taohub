<div align="center">

# TaoHub

**Live TV. Your way.**

A self-hosted Tvheadend web client for live television, radio and recordings —
with broadcast subtitles and interactive data services in the same player.

**English** · [繁體中文（香港）](README.zh-HK.md) · [日本語](README.ja.md)

[Features](#features) · [Screenshots](#screenshots) · [Installation](#download-and-install) · [Documentation](#documentation)

</div>

### Live TV

![TaoHub playing live television with a channel sidebar](docs/screenshots/01-live-tv.png)

TaoHub brings your existing Tvheadend server to a browser on your computer,
phone or tablet, with a separate Android / Android TV client for remote-control
viewing. Browse what is on, switch channels, listen to radio or watch recordings
without leaving your own server.

It is a **client for your own Tvheadend installation**. No channels, subscriptions,
tuners or broadcast streams are supplied. The channels and programs in these
screenshots illustrate an existing setup; they are not included with TaoHub.

## Why TaoHub?

I started TaoHub because I wanted **something like KonomiTV, but for Tvheadend**.

I already used Tvheadend to watch TV on my computer and phone, but interlaced
channels could be a hassle. I got tired of fiddling with VLC's deinterlacing
settings just to get smooth playback. I loved using KonomiTV for Japanese TV:
it let the server's GPU handle deinterlacing, and the result looked great.

Then I looked at the NUC running my Tvheadend server. It already had an Intel
GPU inside — why not put it to work? Let the server do the deinterlacing and send
smooth 50 / 59.94 / 60 fps video to whatever device I'm watching on. That's how
TaoHub started. The idea is to keep the motion already in an interlaced broadcast;
it isn't frame interpolation for video that was originally 30 fps.

I also wanted an easier way to watch **Chinese AVS+ TV channels**, such as
**DTMB broadcasts from China**, on my everyday devices.

**TaoHub means “Hu Tao's Hub.”** I like Hu Tao, so I gave the project a little
of her personality — including a nod to her Hilichurl song:

> 大丘丘病了，二丘丘瞧……

A big thank-you to [KonomiTV](https://github.com/tsukumijima/KonomiTV) and its
developers for the inspiration. TaoHub is my own Tvheadend-focused project;
the Hu Tao references are an unofficial fan tribute.

## Features

- **Live TV and radio:** channel tags, favorites, search, recently watched,
  current/upcoming program information and a program guide backed by Tvheadend.
- **Recordings:** search completed Tvheadend recordings, stream them with seeking
  and resume support, or download the original file when authorized.
- **Broadcast subtitles:** Japanese ARIB, DVB bitmap subtitles and ATSC closed
  captions, subject to the source and installed media tools.
- **Bilingual subtitles:** display original Japanese ARIB or English ATSC text
  alongside a translation. Qwen-MT China, including Qwen-MT-Flash, supports
  Simplified Chinese, Traditional Chinese and Cantonese targets. Translation
  requires your own configured provider credentials and may incur provider fees.
- **Interactive data broadcast:** Japanese BML and Hong Kong MHEG-5, with color
  keys, arrows, numbers, OK and Back. Japanese BML also supports online functions
  through a controlled server bridge, including supported broadcaster connection
  checks and HTTP(S) requests. Administrators can enable **Always Allow** to avoid
  repeated approval prompts. Support is partial and broadcaster-dependent;
  MHEG-5 online interaction is not implemented.
- **Flexible playback:** H.264 / HEVC output, bitrate/resolution/frame-rate
  controls, audio-track selection, audio-only listening and optional Intel GPU
  processing with CPU fallback. Compatible deinterlacing paths retain 50 / 59.94 /
  60 fps output; hardware capabilities and account limits still apply.
- **AVS+ playback:** available through the optional `--avs-plus` media build;
  my 554 MHz Zhongshan DTMB setup is one example.
- **Everyday controls:** automatic reconnect after a configurable stall timeout,
  an optional sleep timer and HLS handoff to a locally installed VLC player.
- **Your own interface:** classic and TV-style themes, separate Chinese/Japanese/
  English font choices, server defaults and personal preferences. Bundled open
  fonts include Noto, LXGW WenKai and Liberation.
- **Multiple Tvheadend servers:** name your sources, switch between them in the
  sidebar and grant users access to specific servers/channels. Each viewer
  switches independently; channel lists from different sources stay separate.
- **Accounts and access control:** administrator/user roles, guest network access,
  channel permissions and bitrate, resolution, frame-rate and concurrent-stream
  limits.
- **Web, PWA and TV:** browser viewing, an optional HTTPS/PWA entry and an independent
  Android TV interface with remote navigation and channel-tag filtering.

### Retro CRT player

Want an old TV look? Turn on Retro CRT player in Appearance. Pick a rounded frame, optional scanlines and a green channel-number overlay. Change its color, size, corner and timeout, show the channel name or current program if you want, or reset the settings. It is saved on your device and works with either site layout. Native video full screen and VLC use their own display.

## Screenshots

### Find something to watch

Browse channel groups and see what is on now. Open a channel to keep the video
and channel list together, or use the program guide to look ahead.

![Channel home with tags, favorites and current programs](docs/screenshots/05-channel-home.png)

### Program guide

Browse the guide by channel tag, date and time, search the selected time window,
or show only favorites. Use **Now** to return to the current schedule. The guide
currently displays Hong Kong time (UTC+8), including for overseas channels.

![Program guide with channel tags and a time-based grid](docs/screenshots/13-programme-guide.png)

### Recording library

The **Recordings** page shows completed recordings on your
Tvheadend server. Search by program or channel, see the recording time and
duration, then play it in TaoHub or download its original file when your access
permissions allow it. The recordings remain stored on Tvheadend.

![Completed recordings with search and original-file downloads](docs/screenshots/14-recordings.png)

### Recording management

I can schedule and manage recordings without leaving TaoHub. Sign in as an
administrator and choose **Recordings → Manage recordings** to add, edit, enable,
disable or cancel schedules, stop a recording, or delete a finished entry/file.
Pick a Recording Profile and channel, and manage Autorec and Time Record rules
with weekday and time settings. Rule times follow the TVH server's timezone.

From a program in the EPG, choose **Record once** or **Create Autorec…**. Autorec
opens its settings first, with the program title filled in as an exact-match
pattern, so you can customize it before saving. Each TVH server stays separate;
viewers and guests keep their existing playback permissions.

### Recording playback

The recording player includes a timeline, 30-second skip buttons and resume
support. Seeking, resuming or changing playback settings prepares a new stream
from the selected position. Playback uses the same quality, audio/subtitle
controls and account limits as live TV. You can also hand off the stream to VLC;
TaoHub's saved web position is separate from VLC's playhead. Signed-in administrators
can manage schedules and recording files in the recording manager.

![Recording playback with a seek bar and a recording sidebar](docs/screenshots/15-recording-player.png)

### Hong Kong MHEG-5 data broadcast

Open broadcast applications alongside the program and operate them with the
on-screen remote.

#### Stock quotations

Look up stock information while the program keeps playing.

![MHEG-5 stock quotation application](docs/screenshots/03-mheg-stock.png)

#### TVBar

Open TVBar for weather, market information and news.

![MHEG-5 TVBar application](docs/screenshots/04-mheg-tvbar.png)


### Japanese BML data broadcast and online functions

Japanese data pages can resize the video plane and show the broadcaster's menus,
weather and other information. Receiver region settings and optional, controlled
broadcaster communication depend on the service and your configuration.

#### Nippon TV: menus and weather

![Nippon TV BML page with weather and a smaller video plane](docs/screenshots/06-bml-ntv.png)

#### NHK: online functions

Use supported online services through the controlled BML bridge. Enable networking
in Receiver settings; **Always Allow** can save you from approving each request.

![NHK BML communication information page](docs/screenshots/10-bml-nhk.png)

BML and MHEG-5 are partial receiver implementations, not certified replacements
for a television receiver. Some network services, cross-channel actions or
broadcaster applications may remain unavailable. Native video fullscreen and
external players do not include the web data-broadcast interface.

### Bilingual subtitles

Bilingual mode places the original and translated text together. The source language is detected from the selected subtitle track: Japanese for ARIB, English for ATSC CC. Both use the same translation appearance settings. Font, size,
background opacity and translated-subtitle position are configurable, with a
reset to the default position. Original broadcast rendering remains a separate
option.

![Japanese and Cantonese bilingual subtitles with dark backgrounds](docs/screenshots/09-bilingual-captions.png)

#### Original Japanese subtitles

Keep the original ARIB broadcast captions when that is how you prefer to watch.

![Japanese ARIB broadcast subtitles](docs/screenshots/07-arib-captions.png)

#### Japanese subtitle backgrounds

Add a dark, translucent background to make the text easier to read.

![Japanese subtitles on a dark translucent background](docs/screenshots/08-arib-background.png)

### ATSC / North American TV

I also use TaoHub for North American TV. Channels that my Tvheadend receives,
such as CITY HD and NBC, play in the same interface as my other channels.
Reception stays with Tvheadend; TaoHub handles the browser playback.

#### CITY HD

![CITY HD live playback showing Toronto](docs/screenshots/17-atsc-live.png)

#### NBC

![NBC live playback in TaoHub](docs/screenshots/19-atsc-nbc.png)

#### Original English closed captions

TaoHub supports embedded **CEA-608 and CEA-708 closed captions** through the
bundled CCExtractor engine. In **Playback settings → Subtitles**, select a CC
track or 708 service. **Detect tracks** can help find active services. The source
needs to retain its caption data; a channel without that data has nothing to show.

![English closed captions on CITY HD](docs/screenshots/16-atsc-closed-captions.png)

#### Translated ATSC captions

With my translation provider configured, I can watch the English captions with
a Chinese or Cantonese translation. It uses the existing caption text, rather
than listening to the audio or generating a transcript. Translation credentials,
usage limits and provider fees still apply.

![English closed captions with a Chinese translation](docs/screenshots/18-atsc-bilingual.png)

#### Closed Caption settings

Open **Closed captions** in the sidebar to adjust how CEA-608 / CEA-708 captions
look. An administrator can save these settings for everyone on the server:

- Follow the broadcast positions, or use **Bottom centre**.
- Pick monospaced, sans-serif or serif text, and a text size from 75% to 200%.
- Follow the broadcast text color or choose your own; set a background color too.
- Adjust background opacity from transparent to solid. Spaces between words keep
  the same background, so a black caption box stays continuous.
- Choose no text edge, a drop shadow or an outline, with a live preview.

![Server-wide CEA-608 and CEA-708 closed-caption settings](docs/screenshots/20-closed-caption-settings.png)

These are shared CC settings, separate from ARIB / DVB subtitle appearance.
Native video fullscreen may use the viewing device's own caption preferences.

### Radio, with a view

Listen with photographic backgrounds and keep the program schedule beside the
player. Audio-only mode is also available for television channels.

I took most of the radio and loading-screen photos in **Toronto, where I live**
— within the City of Toronto, in the **416 / 647** area. I wanted to bring a little
of home into the player while you listen or wait for a channel to load.

![Radio playback with a photographic background and program schedule](docs/screenshots/11-radio.png)

### Choose how you watch

Adjust quality, audio and subtitles, set a reconnect timeout or use your global
defaults. Available processing modes depend on your server and media build.

![Playback quality, reconnect, audio and subtitle settings](docs/screenshots/02-playback-settings.png)

### AVS+ playback — Zhongshan DTMB

![CCTV-2 playback from my Zhongshan DTMB setup](docs/screenshots/12-avs-playback.png)

**AVS+ playback is supported** with the optional `--avs-plus` media build.
The screenshot above is from my **554 MHz Zhongshan DTMB** setup.
AVS+ input decoding uses the optional software decoder; compatible Intel GPU
output processing/encoding can still be used. AVS2 has a separate experimental
CPU overlay. The standard build does not provide AVS3 or DRA, and GPU encoding
does not imply hardware decoding of those input codecs. See
[media capabilities](work/mheg-review/source/AVS-DRA.md).

## Download and install

Grab the ready-to-download **source installation package** from
[GitHub Releases](https://github.com/HKQR916/taohub/releases/latest). The same
package works on Ubuntu and Synology; you don't need to clone the repository.
It includes the application, fonts, photo backgrounds, decoder source and license
notices. It builds the Docker image on your server, so the first install needs
internet access, disk space and some patience.

You still need your own working **Tvheadend server**. Run these commands over SSH
on the server where you want to install TaoHub, from the folder where you want to
keep it. The downloader needs Bash, curl, tar and sha256sum. It checks the archive
against the SHA256 embedded in the release installer before extracting anything.

### Ubuntu 22.04+

Copy and paste this one command:

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform ubuntu --avs-plus
```

### Synology DSM

Install **Container Manager** (or Docker) in DSM Package Center first, enable SSH,
and open a terminal in the folder where you want to keep TaoHub. Then run:

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform synology --avs-plus
```

Both commands include **AVS+ support** and automatically choose Intel GPU or CPU
mode. Add `--intel` or `--cpu` if you want to choose explicitly. x86-64 and ARM64
are supported, but available hardware acceleration and real-time performance vary.
If you're already root, leave out `sudo`.

The default destination is `./harbour-tv`. To choose another new folder, add
`--directory /path/to/harbour-tv` (its parent folder must already exist).
Use `--download-only` to download, verify and extract without starting installation.
The downloader refuses existing directories. For an upgrade, keep your existing
settings, Compose files, overlays and data, and follow the
[upgrade instructions](work/mheg-review/source/README.md). Don't use the new-install
command to replace an existing setup.

Want to unpack it first? Add `--download-only` to either command above. You'll
get the latest verified package without starting installation. Then `cd harbour-tv`
and run `sudo bash install.sh --avs-plus` on Ubuntu or
`sudo bash install-synology.sh --avs-plus` on a new Synology install. You can also
pick the versioned archive and SHA256SUMS directly from the latest Release.
The archive puts the application directly in `harbour-tv/`; the Git repository
keeps it under `work/mheg-review/source/`.

### First launch

1. Open `http://<server-address>:8787` on your private network.
2. In **Connection settings**, enter your Tvheadend address and credentials.
3. Set up an administrator and access rules before making TaoHub public.
4. Pick a channel and adjust **Playback settings** if you need to.

An existing, connected Tailscale setup can also provide an optional HTTPS/PWA
entry when its requirements are met. HTTP stays available. Direct public HTTPS
has its own setup guide below.

## Clients and compatibility

| Client | Notes |
| --- | --- |
| Desktop / mobile browser | Playback depends on browser codec and fullscreen support. |
| PWA | Installation requires a trusted HTTPS origin and browser support. |
| Android / Android TV | Separate client source and build instructions; a TaoHub server is required. |
| VLC | Install VLC on the viewing device. Desktop launching needs a one-time protocol handler; playlist/link fallbacks are available. |

The regular Android TV player uses the server playback pipeline. On-device native
decoding is a limited administrator experiment, not a general replacement for
server transcoding. See the client documentation for its supported formats and
remaining physical-device checks.

## Documentation

- [Application README and version history](work/mheg-review/source/README.md)
- [Android / Android TV client](work/mheg-review/source/android-client/README.md)
- [VLC / external-player setup](work/mheg-review/source/EXTERNAL-PLAYER.md)
- [Tailscale HTTPS / PWA](work/mheg-review/source/TAILSCALE-HTTPS.md)
- [Direct public HTTPS](work/mheg-review/source/PUBLIC-HTTPS.md)
- [Media capabilities and AVS limitations](work/mheg-review/source/AVS-DRA.md)
- [Validation and known limitations](work/mheg-review/source/VALIDATION.md)
- [Development rules](AGENTS.md) · [Public handoff](HANDOFF.md) · [GitHub synchronization](GITHUB-SYNC.md)

Application source, tests and Docker builds live in `work/mheg-review/source/`.
The directory layout is intentional. This introduction describes the v0.32.12
source snapshot; screenshots show my setup, so your available channels and device support may differ.

## Credits and notices

TaoHub builds on Tvheadend, FFmpeg, libaribcaption, web-bml, the MythTV FreeMHEG
engine, Hls.js, CCExtractor and other open-source components. Preserve their
sources and individual license notices when redistributing; see
[THIRD_PARTY.md](work/mheg-review/source/THIRD_PARTY.md) and the
[license notices](work/mheg-review/source/licenses/).

These screenshots show my setup. Broadcast
programs, station logos and data-page content belong to their respective
rights holders and are not covered by the application's component licenses.
See [screenshot notes](docs/screenshots/README.md).

The presentation was inspired by the feature-led introduction in
[KonomiTV's README](https://github.com/tsukumijima/KonomiTV). The text and
screenshots here describe TaoHub; no KonomiTV assets or feature claims are reused.
