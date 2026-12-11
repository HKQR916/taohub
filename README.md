<div align="center">

# TaoHub

**Live TV. Your way.**

A self-hosted Tvheadend web client for live television, radio and recordings —
with broadcast subtitles and interactive data services in the same player.

**English** · [繁體中文（香港）](README.zh-HK.md) · [日本語](README.ja.md)

[Features](#features) · [Screenshots](#screenshots) · [Installation](#installation) · [Documentation](#documentation)

</div>

![TaoHub playing live television with a channel sidebar](docs/screenshots/01-live-tv.png)

TaoHub brings your existing Tvheadend server to a browser on your computer,
phone or tablet, with a separate Android / Android TV client for remote-control
viewing. Browse what is on, switch channels, listen to radio or watch recordings
without leaving your own server.

It is a **client for your own Tvheadend installation**. No channels, subscriptions,
tuners or broadcast streams are supplied. The channels and programs in these
screenshots illustrate an existing setup; they are not included with TaoHub.

## Why TaoHub?

TaoHub started with a simple wish: **a KonomiTV-like experience for Tvheadend**.

Streaming TV from Tvheadend to a computer or phone was already convenient, but
getting smooth interlaced broadcasts to look right in different players was not.
The creator was tired of adjusting VLC's deinterlacing settings. KonomiTV's
Japanese TV experience showed a more appealing approach: let the server's GPU
do the deinterlacing and deliver smooth video to the viewer.

There was already an Intel GPU inside the NUC running Tvheadend. Why not use it?
That question became TaoHub: process interlaced video on the server and preserve
its field-rate motion in 50 / 59.94 / 60 fps progressive output, where supported,
so the viewing device does not have to handle deinterlacing itself. This is
about preserving broadcast motion, rather than inventing frames for 30 fps video.

**TaoHub means “Hu Tao's Hub.”** The name and playful personality are a fan tribute
to Hu Tao, including a little nod to her Hilichurl song:

> 大丘丘病了，二丘丘瞧……

Many thanks to [KonomiTV](https://github.com/tsukumijima/KonomiTV) and its developers
for the inspiration and for showing how comfortable web-based TV can be. TaoHub
is an independent project centered on Tvheadend, with its own interface and
integration work. The Hu Tao references are unofficial fan references.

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
  the creator’s 554 MHz Zhongshan DTMB setup is one example.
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

## Screenshots

### Find something to watch

Browse channel groups and see what is on now. Open a channel to keep the video
and channel list together, or use the program guide to look ahead.

![Channel home with tags, favorites and current programs](docs/screenshots/05-channel-home.png)

### Program guide and recordings

Browse the guide by channel tag, date and time, search the selected time window,
or show only favorites. Use **Now** to return to the current schedule. The guide
currently displays Hong Kong time (UTC+8), including for overseas channels.

![Program guide with channel tags and a time-based grid](docs/screenshots/13-programme-guide.png)

The **Recordings** page is a read-only view of completed recordings on your
Tvheadend server. Search by program or channel, see the recording time and
duration, then play it in TaoHub or download its original file when your access
permissions allow it. The recordings remain stored on Tvheadend.

![Completed recordings with search and original-file downloads](docs/screenshots/14-recordings.png)

The recording player includes a timeline, 30-second skip buttons and resume
support. Seeking, resuming or changing playback settings prepares a new stream
from the selected position. Playback uses the same quality, audio/subtitle
controls and account limits as live TV. You can also hand off the stream to VLC;
TaoHub's saved web position is separate from VLC's playhead. Scheduling or deleting
recordings remains in Tvheadend.

![Recording playback with a seek bar and a recording sidebar](docs/screenshots/15-recording-player.png)

### Hong Kong MHEG-5 data broadcast

Open broadcast applications alongside the program and operate them with the
on-screen remote. These examples show TVB stock quotations and TVBar.

| Stock quotations | TVBar |
| --- | --- |
| ![MHEG-5 stock quotation application](docs/screenshots/03-mheg-stock.png) | ![MHEG-5 TVBar application](docs/screenshots/04-mheg-tvbar.png) |

### Japanese BML data broadcast and online functions

Japanese data pages can resize the video plane and show the broadcaster's menus,
weather and other information. Receiver region settings and optional, controlled
broadcaster communication depend on the service and your configuration.

| Nippon TV | NHK |
| --- | --- |
| ![Nippon TV BML page with weather and a smaller video plane](docs/screenshots/06-bml-ntv.png) | ![NHK BML communication information page](docs/screenshots/10-bml-nhk.png) |

BML and MHEG-5 are partial receiver implementations, not certified replacements
for a television receiver. Some network services, cross-channel actions or
broadcaster applications may remain unavailable. Native video fullscreen and
external players do not include the web data-broadcast interface.

### Subtitles you can read comfortably

Bilingual mode places the original and translated text together. Font, size,
background opacity and translated-subtitle position are configurable, with a
reset to the default position. Original broadcast rendering remains a separate
option.

![Japanese and Cantonese bilingual subtitles with dark backgrounds](docs/screenshots/09-bilingual-captions.png)

<details>
<summary>More Japanese subtitle examples</summary>

![Japanese ARIB broadcast subtitles](docs/screenshots/07-arib-captions.png)

![Japanese subtitles on a dark translucent background](docs/screenshots/08-arib-background.png)

</details>

### Radio, with a view

Listen with photographic backgrounds and keep the program schedule beside the
player. Audio-only mode is also available for television channels.

Most photos used on the radio and loading screens were taken by the creator
within the **City of Toronto**, in the familiar **416 / 647** area. They bring a
little of Toronto to the player while you listen or wait for a channel to load.

![Radio playback with a photographic background and program schedule](docs/screenshots/11-radio.png)

### Choose how you watch

Adjust quality, audio and subtitles, set a reconnect timeout or use your global
defaults. Available processing modes depend on your server and media build.

![Playback quality, reconnect, audio and subtitle settings](docs/screenshots/02-playback-settings.png)

<details>
<summary>AVS+ playback — Zhongshan DTMB example</summary>

![CCTV-2 playback from the creator’s Zhongshan DTMB setup](docs/screenshots/12-avs-playback.png)

**AVS+ playback is supported** with the optional `--avs-plus` media build.
The creator's **554 MHz Zhongshan DTMB** reception setup is one example, shown
above. This is an owner-supplied playback example, not a new reception test.
AVS+ input decoding uses the optional software decoder; compatible Intel GPU
output processing/encoding can still be used. AVS2 has a separate experimental
CPU overlay. The standard build does not provide AVS3 or DRA, and GPU encoding
does not imply hardware decoding of those input codecs. See
[media capabilities](work/mheg-review/source/AVS-DRA.md).

</details>

## Installation

### Before you start

You need a reachable, configured **Tvheadend server** with your channels and any
required access credentials. TaoHub runs separately and uses FFmpeg/media tools
for browser-compatible playback.

The source installers support Ubuntu 22.04+ and Synology DSM with Container
Manager / Docker already installed. CPU mode is available for x86-64 and ARM64;
Intel mode needs an exposed, supported Intel render device. Real-time transcoding
capacity depends on the source, processor, drivers and selected settings.

### Ubuntu / Linux

Clone the complete repository, then enter the application directory:

```bash
git clone https://github.com/HKQR916/taohub.git
cd taohub/work/mheg-review/source
sudo bash install.sh
```

The installer detects Intel or CPU mode. You can explicitly select one:

```bash
sudo bash install.sh --intel
# Or, on a machine without a supported Intel GPU:
sudo bash install.sh --cpu
```

To include the optional bundled AVS+ decoder, add `--avs-plus`, for example
`sudo bash install.sh --intel --avs-plus`. This does not add AVS2, AVS3 or DRA.
The first source build downloads dependencies and compiles media tools; allow
sufficient time and disk space. See the [application README](work/mheg-review/source/README.md)
for prerequisites, other Linux distributions and existing-installation upgrades.

### Synology DSM — new installation

Install Container Manager (or Docker) in DSM Package Center first. Copy or clone
the **complete repository** onto the NAS, enable SSH for setup, then run from the
application directory:

```bash
cd taohub/work/mheg-review/source
sudo bash install-synology.sh
```

Use `--intel` for a supported Intel NAS with a render device, or `--cpu` for
ARM64 / CPU-only systems. `--avs-plus` is optional here too. The Synology installer
is for **new installations** and refuses existing projects/configs; upgrade an
existing NAS while retaining its original Compose files, overlays and data.

### First launch

1. Open `http://<server-address>:8787` on your private network.
2. In **Connection settings**, enter your Tvheadend address and credentials.
3. Configure an administrator and access rules before exposing TaoHub publicly.
4. Choose a channel, then adjust **Playback settings** if needed.

The installer can detect an existing connected Tailscale setup and prepare an
optional HTTPS/PWA entry when the prerequisites are met. HTTP remains available.
Direct public HTTPS is a separate host configuration; it is not silently created
by the standard installer. See the HTTPS guides below.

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
The directory layout is intentional. This introduction describes the v0.32.7
source snapshot; screenshots are user-supplied examples, not a compatibility
certification for every channel or device.

## Credits and notices

TaoHub builds on Tvheadend, FFmpeg, libaribcaption, web-bml, the MythTV FreeMHEG
engine, Hls.js, CCExtractor and other open-source components. Preserve their
sources and individual license notices when redistributing; see
[THIRD_PARTY.md](work/mheg-review/source/THIRD_PARTY.md) and the
[license notices](work/mheg-review/source/licenses/).

Screenshots were supplied by the project owner for this introduction. Broadcast
programs, station logos and data-page content belong to their respective
rights holders and are not covered by the application's component licenses.
See [screenshot notes](docs/screenshots/README.md).

The presentation was inspired by the feature-led introduction in
[KonomiTV's README](https://github.com/tsukumijima/KonomiTV). The text and
screenshots here describe TaoHub; no KonomiTV assets or feature claims are reused.
