# Standalone MHEG-5 receiver

`taohub-mheg` combines the pinned MythTV FreeMHEG interpreter and DSM-CC object
carousel with a small Qt offscreen display context. It receives service-scoped
DSM-CC sections over JSON stdin and emits transparent PNG frames over JSON
stdout. Each TaoHub data receiver owns its own process and carousel cache.

The engine's source, license, original paths, local adaptations and checksums
are recorded in `vendor/`, `vendor/LICENSE` and `SOURCE.json`. No broadcaster
application, image or captured television stream is included in this source.

On a native Debian/Ubuntu system with a C++20 compiler, CMake, `qt6-base-dev`,
`zlib1g-dev`, `qt6-qpa-plugins` and a Traditional Chinese font installed:

```sh
cmake -S mheg-build -B /tmp/taohub-mheg-build -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/taohub-mheg-build -j4
sudo cmake --install /tmp/taohub-mheg-build
```

The default engine path is `/usr/local/bin/taohub-mheg`; `MHEG_ENGINE` can
override it. All three TaoHub Dockerfiles build and install the engine and its
Qt runtime. Their source copy at `/usr/local/share/taohub-mheg-source` contains
the complete standalone build inputs.

The Python transport (`mheg5.py`) learns the carousel PID, component tag and
carousel ID from the selected service's PAT/PMT. It only enables MHEG for
DSM-CC type B/D with data broadcast ID `0x0106`. Japanese ARIB BML stays on the
existing Node/web-bml path. The native carousel validates DSM-CC CRCs, assembles
modules, decompresses them, resolves BIOP files and processes version updates.
The adapter never resolves application file references outside the in-memory
carousel, and exposes no HTTP downloader, host files or browser script execution.

The context supports the selected live programme, text, PNG/JPEG bitmaps,
dynamic line art, timers, links and MHEG user actions. MPEG still pictures use
the existing `FFMPEG` executable. Broadcast requests to select another programme,
play external streams, use an interaction channel or store persistent receiver
data are not implemented. Such receiver features can therefore remain unavailable
inside otherwise working broadcast pages.

TaoHub's Red/Green/Yellow/Blue, arrows, numbers, OK and Back are converted to
MHEG user-action codes. The d key maps to the MHEG Text action; TVB's TVBar opens
on TVB Plus with **Red**, then **1 / 2 / 3** select weather / finance / news.
TVB News uses **Yellow** for stock quotations. Application
timers and object updates run on the server even when an iframe would be suspended.

### Duplicate tuner mappings

The channel/pass feed may rewrite the DVB identity. TaoHub resolves the original
service ID, network ID and transport ID through the saved backend connection.
Up to eight mappings are accepted for this identity lookup only when every
mapping supplies the same complete triplet; differing or incomplete identities
are rejected. This lookup opens no mux or second programme stream. Original-mux
recovery still requires exactly one mapped service, and existing account/channel
checks still apply. No Tvheadend mapping is changed automatically.
