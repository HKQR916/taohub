<div align="center">

# TaoHub

**Thou art the Light of the World**

Heya! Welcome to TaoHub — a self-hosted Tvheadend web client that brings your
live TV, radio, recordings, broadcast subtitles and interactive data pages
together in one cozy little player. Relax, it really *is* TV this time!

**English** · [繁體中文（香港）](README.zh-HK.md) · [日本語](README.ja.md)

[Features](#features) · [Screenshots](#screenshots) · [Installation](#download-and-install) · [Documentation](#documentation)

</div>

### Live TV

![TaoHub playing live television with a channel sidebar](docs/screenshots/01-live-tv.png)

Pull up your own Tvheadend server right in a browser on your computer, phone or
tablet — or kick back on the couch with the separate Android / Android TV app
and your remote. You can see what's on now, hop between channels, spin up a
radio station, or dive back into your recordings without ever leaving your own
home setup.

Just a quick heads-up before you wander in: TaoHub is a **client for your own
Tvheadend server**. You bring your own tuners, subscriptions and streams — the
channels and shows in these screenshots are just showing off how an existing setup
looks, not preloaded channels!

## Why TaoHub?

Have you ever thought, *"I just wish Tvheadend felt a bit like KonomiTV"*? That
tiny spark is what got this whole place built!

Whenever you watch interlaced TV from Tvheadend on a computer or phone, you
probably know the pain of poking at VLC deinterlacing settings over and over
just to get smooth motion. Watching Japanese TV on KonomiTV felt effortless
because the server's GPU did all the heavy lifting before sending the picture
over.

Wait a second — look at the Intel GPU sitting quietly inside a Tvheadend NUC.
Why let it nap when you can put it to work?! Have the server deinterlace the
broadcast cleanly and send smooth 50 / 59.94 / 60 fps video straight to
whatever screen you're holding. No fake frame interpolation on 30 fps clips
here — you're simply keeping the real field-by-field motion that was already in
the broadcast.

Oh, and if you also want an easy way to watch **Chinese AVS+ channels** — like
**DTMB broadcasts from China** — without installing weird decoders on every single
phone and laptop you own, you're in the right spot too.

A huge thank-you to [KonomiTV](https://github.com/tsukumijima/KonomiTV) and its
creators for sparking the idea! TaoHub is an independent Tvheadend-focused
project made for you to enjoy.

## Features

- **Live TV and radio, right at your fingertips:** Organize channels by tags,
  pin your favorites, search fast, jump back into recently watched streams, peek
  at what's playing now or next, and browse the Tvheadend program guide.
- **Recordings made easy:** Search finished Tvheadend recordings, seek smoothly,
  pick up right where you paused, trigger an **Instant record** or **Record program**
  straight from live TV, or download the original file whenever your account
  allows it.
- **Broadcast subtitles:** Read Japanese ARIB, DVB bitmap subtitles and ATSC
  closed captions right over your stream, depending on your broadcast source and
  installed media build.
- **Bilingual subtitles:** Put original Japanese ARIB or English ATSC captions
  right alongside a translation! With Qwen-MT China (including Qwen-MT-Flash),
  you can pick Simplified Chinese, Traditional Chinese or Cantonese. Just plug in
  your own provider credentials — keep in mind your provider may bill for API usage.
- **Interactive data broadcast:** Play around with Japanese BML and Hong Kong
  MHEG-5 data pages using on-screen color keys, arrows, numbers, OK and Back!
  For Japanese BML, you can even enable controlled server-bridged online
  functions for supported broadcaster checks and HTTP(S) calls — and as an
  admin, toggle **Always Allow** so you aren't pestered with prompts every
  minute. Support is partial and varies by broadcaster; MHEG-5 online
  interaction isn't implemented yet.
- **Play it the way you like:** Switch between H.264 and HEVC, dial in bitrate,
  resolution and frame rate, change audio tracks, switch to audio-only mode, or
  let Intel GPU acceleration handle things with automatic CPU fallback.
  Compatible deinterlacing paths keep 50 / 59.94 / 60 fps motion intact, within
  your server hardware and account limits.
- **AVS+ playback:** Flip on the optional `--avs-plus` media build if you watch
  AVS+ feeds — like a Zhongshan DTMB broadcast!
- **Cozy everyday conveniences:** Auto-reconnect when a stream stalls past your
  timeout, drift off with the sleep timer, or toss streams straight over to your
  local VLC player — defaulting to instant, no-wait **Original TS** (all tracks,
  no transcoding) for both live TV and recordings, with optional HLS fallback.
- **Dress up your screen:** Flip between classic and TV-style themes, mix and
  match separate fonts for Chinese, Japanese and English, set server defaults, or
  tweak your own personal look with bundled Noto, LXGW WenKai and Liberation fonts.
- **Multiple Tvheadend servers:** Give each backend a friendly nickname, hop
  between them from the sidebar, and choose which servers or channels each person
  can view. Every viewer switches independently without mixing channel lists!
- **Accounts and access control:** Set up admin and viewer roles, allow trusted
  guest networks, and keep per-account tabs on allowed channels, bitrate,
  resolution, frame rate and concurrent streams.
- **Web, PWA and TV:** Watch in any browser, add an optional HTTPS/PWA home-screen
  app, or use the dedicated Android TV interface built for remotes and tag filters.

### Retro CRT player

Feeling nostalgic for an old glass TV? Pop into Appearance and switch on the Retro
CRT player! You get a cozy rounded bezel, optional scanlines, and a classic green
channel-number badge. Tweak the color, size, corner and auto-hide timer, show the
channel name or current program if you fancy, or hit reset anytime. Your tweaks
stay saved on your device and work in both layouts (native fullscreen video and VLC
stick to their own screens, of course).

## Screenshots

### Find something good to watch

Flip through your channel groups, spy what's airing right now, keep the channel
drawer beside your video while you watch, or peek ahead in the guide.

![Channel home with tags, favorites and current programs](docs/screenshots/05-channel-home.png)

### Program guide

Filter the grid by channel tag, date and hour, search the current window, or
narrow it down to your favorites — and tap **Now** whenever you want to snap
right back to the present. Right now, the guide displays Hong Kong time (UTC+8)
across the board, even for overseas channels.

![Program guide with channel tags and a time-based grid](docs/screenshots/13-programme-guide.png)

### Recording library

Open **Recordings** to see all your Tvheadend server's recordings neatly sorted
into tabs starting with your finished library. Search by show or channel, check
times and durations, play right away, or download the original file when you're
authorized. All your recording files stay safely stored on Tvheadend.

![Completed recordings with search and original-file downloads](docs/screenshots/14-recordings.png)

### Recording management

You don't even have to leave TaoHub to manage your recordings! Sign in as an
administrator and hit **● Instant record** (using your configurable default
duration — 30 minutes out of the box — in **Recording settings**) or **● Record
program** right while watching live TV, or jump into **Recordings** to add,
edit, toggle, cancel, stop or delete timers and finished files. Pick your
Recording Profile and channel, tune Autorec or Time Record weekdays and schedules
(following your TVH server's timezone), and stay tidy without duplicate timers.

From any program in the EPG, tap **Record once** or **Create Autorec…** —
Autorec opens with the exact show title pre-filled so you can customize it before
saving. Every TVH server keeps its own separate DVR list, while viewers and
guests stay tucked safely inside their existing playback permissions.

### Recording playback

Your recording player gives you a timeline bar, handy 30-second skip buttons, and
automatic resume from where you left off. Scrub, resume, or tweak quality and
TaoHub spins up a fresh stream right from that spot using your live TV controls
and account limits. Want to hand it off to VLC instead? Go for it — just remember
your web resume point and VLC's playhead live separately. Signed-in admins can
manage timers and clean up recording files right inside the library.

![Recording playback with a seek bar and a recording sidebar](docs/screenshots/15-recording-player.png)

### Hong Kong MHEG-5 data broadcast

Pop open interactive broadcast apps right next to your live show and poke around
with the on-screen remote!

#### Stock quotations

Check market quotes without giving up your drama or news stream.

![MHEG-5 stock quotation application](docs/screenshots/03-mheg-stock.png)

#### TVBar

Open TVBar whenever you want quick weather, market updates and headlines.

![MHEG-5 TVBar application](docs/screenshots/04-mheg-tvbar.png)

### Japanese BML data broadcast and online functions

Japanese BML pages can shrink your video into a corner while showing you
broadcaster menus, forecasts and special info. Receiver region settings and
controlled online features depend on your setup and what each channel airs.

#### Menus and Weather

![Nippon TV BML page with weather and a smaller video plane](docs/screenshots/06-bml-ntv.png)

#### Online Function

Connect to supported online services safely through the controlled BML bridge.
Flip networking on in Receiver settings — and if prompts pop up too often, turn
on **Always Allow** so you can browse without interruption.

![NHK BML communication information page](docs/screenshots/10-bml-nhk.png)

Keep in mind that BML and MHEG-5 are partial receiver implementations rather than
certified TV set-tops, so some broadcaster apps, cross-channel hops or network
features may stay closed. Native video fullscreen and external players also skip
the web data-broadcast overlay.

### Bilingual subtitles

Turn on Bilingual mode and TaoHub spots the caption language automatically —
Japanese for ARIB, English for ATSC CC — placing the original lines and your
chosen translation neatly together! You can adjust font, size, background
opacity and where the translated subtitles sit, or reset back to default anytime.
Prefer plain broadcast rendering? You can switch back separately.

![Japanese and Cantonese bilingual subtitles with dark backgrounds](docs/screenshots/09-bilingual-captions.png)

#### Original Japanese subtitles

Want just the authentic Japanese ARIB broadcast captions? Keep them pure and
untranslated anytime you like.

![Japanese ARIB broadcast subtitles](docs/screenshots/07-arib-captions.png)

#### Japanese subtitle backgrounds

Add a cozy dark translucent backdrop so white text stays crisp over bright scenes.

![Japanese subtitles on a dark translucent background](docs/screenshots/08-arib-background.png)

### ATSC / North American TV

When Toronto is home, supporting North American ATSC broadcasts (especially
Closed Captions!) is pretty much non-negotiable — so any channel your Tvheadend
picks up, like CITY HD or NBC, plays right inside the same cozy interface!
Tvheadend handles the tuner signal, and TaoHub takes care of smooth browser
playback for you.

#### CITY HD

![CITY HD live playback showing Toronto](docs/screenshots/17-atsc-live.png)

#### NBC

![NBC live playback in TaoHub](docs/screenshots/19-atsc-nbc.png)

#### Original English closed captions

TaoHub unpacks embedded **CEA-608 and CEA-708 closed captions** using the
bundled CCExtractor engine. Head to **Playback settings → Subtitles**, pick your CC
track or 708 service, or hit **Detect tracks** to sniff out active captions. Just
remember the broadcast itself needs to carry caption data first!

![English closed captions on CITY HD](docs/screenshots/16-atsc-closed-captions.png)

#### Translated ATSC captions

Once you configure a translation provider, you can pair English closed captions
with Chinese or Cantonese translations right on screen! It translates the actual
caption text rather than running speech recognition on the audio, and your own
API credentials, limits and provider charges still apply.

![English closed captions with a Chinese translation](docs/screenshots/18-atsc-bilingual.png)

#### Closed Caption settings

Open **Closed captions** in your sidebar to customize CEA-608 / CEA-708
styling! Save once as an admin and everyone on the server shares your crisp look:

- Follow original broadcast positions or anchor cleanly to **Bottom centre**.
- Choose monospaced, sans-serif or serif fonts from 75% to 200% size.
- Keep broadcast colors or pick custom foreground and background shades.
- Dial background opacity from see-through to solid — spaces between words hold
  their background cleanly so your caption box never breaks apart.
- Pick no edge, drop shadow or outline while previewing live.

![Server-wide CEA-608 and CEA-708 closed-caption settings](docs/screenshots/20-closed-caption-settings.png)

Notice these Closed Caption settings stay separate from your ARIB / DVB subtitle
appearance, and native fullscreen video may still use your device's own system
caption style.

### Radio, with a view

Spin up a radio channel (or flip any TV station to audio-only mode!) and watch
real photographic backdrops while peeking at the schedule beside the player.

Most of the radio and loading-screen photos waiting for you here were taken right
within **Toronto, where home is**, in the **416 / 647** area — and nope, not the
GTA like Markham! Markham is York Region, never Toronto (isn't it always confusing
when someone says "Toronto" and actually means a **905** area? Hehe!). Enjoy a
little window of real Toronto scenery while you listen or wait for a channel to
tune in.

![Radio playback with a photographic background and program schedule](docs/screenshots/11-radio.png)

### Choose how you watch

Fine-tune quality, audio tracks, subtitles and stall reconnect timers whenever you
want, or fall back to your global defaults — available hardware modes depend on
your server and media build.

![Playback quality, reconnect, audio and subtitle settings](docs/screenshots/02-playback-settings.png)

### AVS+ playback (Experimental)

![CCTV-2 playback from a Zhongshan DTMB broadcast](docs/screenshots/12-avs-playback.png)

**Yes, you can watch AVS+ broadcasts too!** Install with the optional
`--avs-plus` media build (and yes, the CCTV-2 capture above used a real
**Zhongshan DTMB** broadcast source!). AVS+ decoding runs via the optional
software decoder, and compatible Intel GPUs can still encode your output stream
smoothly. AVS2 also ships an experimental CPU overlay, while the standard build
does not include AVS3 or DRA (GPU encoding doesn't mean hardware decoding for
those input codecs). Curious about the fine print? Check
[media capabilities](work/mheg-review/source/AVS-DRA.md).

## Download and install

Ready to set up your own Hu Tao corner? Grab the all-in-one **source installation
package** straight from
[GitHub Releases](https://github.com/HKQR916/taohub/releases/latest) — one
archive works for both Ubuntu and Synology, so you don't even have to clone the
repo! Everything you need is tucked inside: app code, fonts, photo backgrounds,
decoder sources and license notices. Since the Docker image builds right on your
server, give your machine internet access, disk space and a little patience on
first install.

Make sure your **Tvheadend server** is already up and running first. Then SSH
into your target machine, `cd` to the folder where you want TaoHub to live, and
run one of the commands below. Your system just needs Bash, `curl`, `tar` and
`sha256sum` — the script automatically verifies the release archive's embedded
SHA256 checksum before unpacking a single file.

### Ubuntu 22.04+

Copy, paste, and let it roll:

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform ubuntu --avs-plus
```

### Synology DSM

First install **Container Manager** (or Docker) from DSM Package Center, switch on
SSH, open a terminal in your target folder, and run:

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform synology --avs-plus
```

Both one-liners bring **AVS+ support** out of the box and pick Intel GPU or CPU
mode automatically for you. Want to choose yourself? Add `--intel` or `--cpu`.
Both x86-64 and ARM64 work, though hardware acceleration and real-time speed
depend on your chip. Already signed in as `root`? Skip `sudo`.

By default, files unpack into `./harbour-tv`. Want another new folder? Pass
`--directory /path/to/harbour-tv` (just make sure its parent folder already
exists). The downloader won't touch an existing directory — so if you're
upgrading a live setup, keep your settings, Compose files, overlays and data
safe and follow the [upgrade instructions](work/mheg-review/source/README.md)
instead of running the fresh-install command over it.

Prefer to inspect everything before installing? Add `--download-only` to either
command above to download, verify and extract without starting Docker yet. When
you're ready, `cd harbour-tv` and run `sudo bash install.sh --avs-plus` on
Ubuntu or `sudo bash install-synology.sh --avs-plus` on a fresh Synology box, or
grab the versioned archive and `SHA256SUMS` straight from the latest Release.
Inside the archive your app sits directly in `harbour-tv/`, whereas this Git
repo keeps it in `work/mheg-review/source/`.

### First launch

1. Open `http://<server-address>:8787` on your private network.
2. Pop into **Connection settings** and enter your Tvheadend address and login.
3. Set up your administrator account and access rules before exposing anything
   to the internet!
4. Pick a channel, tweak **Playback settings** if you feel like it, and enjoy!

Already running Tailscale? When your node meets the requirements, you can enable
an optional HTTPS/PWA address too while keeping HTTP right where it is — or
follow the guide below if you want direct public HTTPS.

## Clients and compatibility

| Client | Notes |
| --- | --- |
| Desktop / mobile browser | Playback depends on browser codec and fullscreen support. |
| PWA | Installation requires a trusted HTTPS origin and browser support. |
| Android / Android TV | Separate client source and build instructions; a TaoHub server is required. |
| VLC | Install VLC on the viewing device. Desktop launching needs a one-time protocol handler; playlist/link fallbacks are available. |

Notice the regular Android TV player relies on your server's transcoding
pipeline — on-device native decoding is an experimental admin-only option rather
than a drop-in replacement. Check the Android client guide for supported codecs
and remaining physical-device notes.

## Documentation

- [Application README and version history](work/mheg-review/source/README.md)
- [Android / Android TV client](work/mheg-review/source/android-client/README.md)
- [VLC / external-player setup](work/mheg-review/source/EXTERNAL-PLAYER.md)
- [Tailscale HTTPS / PWA](work/mheg-review/source/TAILSCALE-HTTPS.md)
- [Direct public HTTPS](work/mheg-review/source/PUBLIC-HTTPS.md)
- [Media capabilities and AVS limitations](work/mheg-review/source/AVS-DRA.md)
- [Validation and known limitations](work/mheg-review/source/VALIDATION.md)
- [Development rules](AGENTS.md) · [Public handoff](HANDOFF.md) · [GitHub synchronization](GITHUB-SYNC.md)

All application source, tests and Docker builds live inside
`work/mheg-review/source/` — please keep that directory structure intact! This
tour follows the v0.32.28 source snapshot (including 168 background photos, 480p 25/30 & 50/60 1 Mbps HQ presets, DVB subtitle auto-canvas and recording interleaving fixes, `1seg` & `High quality · H.264` presets, Simplified/Traditional cross-script Search, and red **REC** / **Recording now** & green **Scheduled** badges across Search and the Programme guide); the screenshots are from an example
setup, so your own channels and device behavior may vary.

## Credits and notices

TaoHub stands on the shoulders of Tvheadend, FFmpeg, libaribcaption, web-bml, the
MythTV FreeMHEG engine, Hls.js, CCExtractor and other wonderful open-source
projects. Keep their sources and license notices intact whenever you
redistribute TaoHub — check
[THIRD_PARTY.md](work/mheg-review/source/THIRD_PARTY.md) and the
[license notices](work/mheg-review/source/licenses/) for details.

Any broadcast programs, station logos and data-page screenshots shown here belong
to their respective rights holders and aren't covered by TaoHub's open-source
component licenses. See [screenshot notes](docs/screenshots/README.md).

The layout here was also inspired by
[KonomiTV's README](https://github.com/tsukumijima/KonomiTV); all copy and
screenshots describe TaoHub itself, with zero KonomiTV assets or claims reused.
