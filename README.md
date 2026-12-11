<div align="center">

# TaoHub

**Live TV. Your way.**

A self-hosted Tvheadend web client for live television, radio and recordings —
with broadcast subtitles and interactive data services in the same player.

**English** · [繁體中文（香港）](README.zh-HK.md)

[Features](#features) · [Screenshots](#screenshots) · [Installation](#installation) · [Documentation](#documentation)

</div>

![TaoHub playing live television with a channel sidebar](docs/screenshots/01-live-tv.png)

TaoHub brings your existing Tvheadend server to a browser on your computer,
phone or tablet, with a separate Android / Android TV client for remote-control
viewing. Browse what is on, switch channels, listen to radio or watch recordings
without leaving your own server.

It is a **client for your own Tvheadend installation**. No channels, subscriptions,
tuners or broadcast streams are supplied. The channels and programmes in these
screenshots illustrate an existing setup; they are not included with TaoHub.

## Features

- **Live TV and radio:** channel tags, favourites, search, recently watched,
  current/upcoming programme information and a programme guide backed by Tvheadend.
- **Recordings:** browse and play your Tvheadend recordings, with resume support.
- **Broadcast subtitles:** Japanese ARIB, DVB bitmap subtitles and ATSC closed
  captions, subject to the source and installed media tools.
- **Bilingual subtitles:** display original Japanese ARIB or English ATSC text
  alongside a translation. Qwen-MT China, including Qwen-MT-Flash, supports
  Simplified Chinese, Traditional Chinese and Cantonese targets. Translation
  requires your own configured provider credentials and may incur provider fees.
- **Interactive data broadcast:** Japanese BML and Hong Kong MHEG-5, with colour
  keys, arrows, numbers, OK and Back. Support is partial and broadcaster-dependent.
- **Flexible playback:** H.264 / HEVC output, bitrate/resolution/frame-rate
  controls, audio-track selection, audio-only listening and optional Intel GPU
  processing with CPU fallback. Compatible deinterlacing paths retain 50 / 59.94 /
  60 fps output; hardware capabilities and account limits still apply.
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
and channel list together, or use the programme guide to look ahead.

![Channel home with tags, favourites and current programmes](docs/screenshots/05-channel-home.png)

### Hong Kong MHEG-5 data broadcast

Open broadcast applications alongside the programme and operate them with the
on-screen remote. These examples show TVB stock quotations and TVBar.

| Stock quotations | TVBar |
| --- | --- |
| ![MHEG-5 stock quotation application](docs/screenshots/03-mheg-stock.png) | ![MHEG-5 TVBar application](docs/screenshots/04-mheg-tvbar.png) |

### Japanese BML data broadcast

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

Listen with photographic backgrounds and keep the programme schedule beside the
player. Audio-only mode is also available for television channels.

![Radio playback with a photographic background and programme schedule](docs/screenshots/11-radio.png)

### Choose how you watch

Adjust quality, audio and subtitles, set a reconnect timeout or use your global
defaults. Available processing modes depend on your server and media build.

![Playback quality, reconnect, audio and subtitle settings](docs/screenshots/02-playback-settings.png)

<details>
<summary>Optional AVS playback example</summary>

![CCTV-2 playing through an AVS-enabled media setup](docs/screenshots/12-avs-playback.png)

This example uses a suitable decoder build. Optional AVS+ is a separate install
choice; AVS2 has an experimental CPU overlay. The standard build does not provide
AVS3 or DRA, and Intel GPU output encoding does not imply hardware decoding of
these input codecs. See [media capabilities](work/mheg-review/source/AVS-DRA.md).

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
programmes, station logos and data-page content belong to their respective
rights holders and are not covered by the application's component licenses.
See [screenshot notes](docs/screenshots/README.md).

The presentation was inspired by the feature-led introduction in
[KonomiTV's README](https://github.com/tsukumijima/KonomiTV). The text and
screenshots here describe TaoHub; no KonomiTV assets or feature claims are reused.
