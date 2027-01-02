# TaoHub — public development handoff

## Current snapshot — 2027-01-01

Application: `work/mheg-review/source/`, version v0.32.32. The layout is retained
from the transfer snapshot. Do not flatten it or use historical build directories.

This public snapshot includes source, required prebuilt BML/client assets, original
font/photo assets, MHEG vendor/compat/SOURCE records and license notices. It excludes
runtime credentials/settings, private broadcasts, SSH/TLS keys, host state,
recordings, release archives and build/dependency caches.

Local-only operational history and the originals of sanitized deployment documents
are retained at `work/github-sync-20261206/private-before/` (ignored, not part of
GitHub). Those notes contain real deployment details and are not needed to build
or test the software. Public deployment documentation uses example addresses.

## Features and recent verification

v0.32.32 integrates the unified Hong Kong TV National Anthem auto-mute guard
(`anthem_guard.py`, `build_anthem_fp.py`, bundled `anthem_fp.npz`, `requirements.txt`
adding `numpy>=1.26,<3`) across both Web HLS (`Session.feed`) and external raw TS
(`serve_raw_ts`), defaulting to unified visual recognition (`ANTHEM_MUTE_VISUAL=1`,
`ANTHEM_MUTE_VISUAL_INTRO=1`, `ANTHEM_MUTE_LOOKAHEAD_SEC=1.0`) with audio
fingerprint fallback and raw-PCM silent frame generation compatible with TaoHub's
`lavfi`-free custom FFmpeg. Also fixes lifecycle cleanup on `enter_passthrough()`.

v0.32.31 adds an admin-only live **Tvheadend status** monitor (`tvh_status.py`,
`GET /api/tvh-status`, `web/tvh-status.js`, `#/status`) displaying tuner/input signal
and SNR meters, error counters (`BER`/`UNC`/`TE`/`CC`), active input/output streams
(subscriptions), usernames, clients, client/server IP addresses, and server info, with
multi-TVH server routing (`/tvh/<id>/api/tvh-status`), configurable auto-refresh,
live filtering, mobile card layout, and graceful HTTP `403` partial error handling.
Host deployment is pending user authorization.

v0.32.30 adds a reusable searchable channel filter (`web/channel-picker.js`,
supporting number/name, NFKC, leading-zero stripping, and S/T Chinese folding) to
both Search (`#/search`) and Programme Guide (`#/guide`), and orders/selects
Tvheadend's built-in Default DVR profile automatically for new recordings and rules.

v0.32.29 fixes shrunken top-left DVB subtitles on Intel VAAPI when `-canvas_size` is
omitted and `sub2video` transitions dynamically from `1920×1080` to `720×576`: the
sparse subtitle stream is now scaled on CPU before `format=bgra,hwupload` while the
main video stays entirely on VAAPI GPU. Host deployment to active `8787` instances
is pending user authorization.

v0.32.7 adds optional host-managed Tailscale HTTPS alongside HTTP and the Default
Language label. The desktop/mobile VLC HLS handoff is in v0.32.6. Earlier changes
include multi-Tvheadend source selection/permissions, translation appearance,
Qwen-MT integration, sleep timer, TV client/native experiments, HLS reconnect and
DVB GPU/interleaving work. See the application README and VALIDATION for the
scope and limitations of each feature; historical tests are not current results.

A separate Caddy/DNS-01 host deployment can provide direct public HTTPS with
managed certificates; see PUBLIC-HTTPS.md. It is independent from the application
image and is not silently installed by the existing source installer.

Read AGENTS.md and the latest application README, VALIDATION and THIRD_PARTY
before work. Use isolated mock/CPU tests unless live/SSH/paid service testing is
explicitly within the current task. Keep account limits, source/channel ACL,
caption clocks/clear/positions, sandbox and receiver-storage boundaries.

## Import validation — 2026-12-06

Current isolated Python suite:385 run,377 pass /8 existing optional media/dependency
skips. All22 Node suites, web JavaScript syntax and both installer shell syntax
checks pass. The new synchronization guard has4 passing tests. Font/MHEG source
provenance67 hashes match;150 image assets have no GPS EXIF. Candidate review
found no known operational credentials, private keys or recognized token patterns.
Required vendor sources, notices, lockfiles and prebuilt assets are retained.

The full initial-import whitespace check reports historical vendor/patch/license
and a few existing source whitespace findings; these bytes are preserved rather
than rewriting upstream assets. The task-owned synchronization/docs diff passes
its whitespace check. No live service restart/deployment or paid API was needed
for the GitHub setup.

## v0.32.28 — 2026-12-24

- **Background library (`159.jpg`–`168.jpg`, total `168`)**: Added 10 individually cropped `1920×1080` progressive RGB JPEGs (EXIF/GPS stripped), visually inspected all 8 cropped 3:2 frames, and updated `web/backgrounds.js`, `photo-import.json`, READMEs, `tests/test_photo_backgrounds.py`, and `tests/test_backgrounds.cjs`.
- **Asset & SW bump**: `?v=sd1m-20261224b`, `taohub-public-sd1m-20261224b`, displayed version `v0.32.28` (includes `v0.32.27` 480p 25/30 & 50/60 1 Mbps HQ presets).
- **Verified & deployed**: Local `70/70` targeted Python tests (`1` skip), `28` Node suites, `35` `web/*.js`, `install.sh`, `20` `tools/tests` OK. All three active `8787` instances (`home`, `C`, `NAS`) passed candidate verification, backup, overlay activation (`compose.sd1m-photos-v03228.yaml`), `runtime_preserved=true`, `media_unchanged=true`, `data_preserved` (`14`/`13`/`4`), `others_unchanged=true`, `http=200`, `anon=401`, `bg168_anon=401`, and all 5 external endpoints.
- **Pending**: Real-broadcast 1 Mbps visual quality confirmation for `sd_smooth` / `sd_low` on physical devices.

## v0.32.27 — 2026-12-24

- **480p 25/30fps & 480p 50/60fps 1 Mbps HQ presets (`access.py`, `server.py`, `web/index.html`, `web/app.js`, `web/locales.js`, `web/sw.js`)**:
  - Added `sd_smooth` (`480p 50/60fps · 1 Mbps HQ`) and `sd_low` (`480p 25/30fps · 1 Mbps HQ`), both supporting H.264 (default) and H.265/HEVC, rejecting `copy`, capping `854×480` / `<=1000 kbps` / `96 kbps` AAC, and respecting account limits and explicit global presets.
  - Applied HQ scaling (`scale_vaapi=...:mode=hq` / CPU `lanczos`), VAAPI `-bf 2` (translation still forces `-bf 0`) + auto `h264_vaapi` `-quality 1`, CPU `fast`/`veryfast` auto presets + `-aq-mode 2` / `:aq-mode=2`, and 3s VBV buffer (`bufsize = bitrate_kbps * 3`).
  - Bumped asset tags to `?v=sd1m-20261224`, SW cache to `taohub-public-sd1m-20261224`, and displayed version to `v0.32.27`.
- **Verified locally**: `431` Python tests OK (`8` optional skips) in `94.808s`, `28` Node suites, `35` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK. VAAPI `h264_vaapi`/`hevc_vaapi` `-bf 2` + `mode=hq` probe passed on `home`, `C`, and `NAS` before implementation.
- **Pending**: Not deployed to `home`, `C`, or `NAS` yet.

## v0.32.26 — 2026-12-24

- **DVB subtitle timing & HD canvas fixes (`server.py`, `recordings.py`)**:
  - Audited friend's Windows `.bat`: `-pre_buffer_queue_size` and `-sync_start_time` do not exist in `ffmpeg 7.1.5-taohub-arib-clear-2` or FFmpeg `8.0.1`.
  - Fixed late HD DVB subtitle clipping/drops by accepting `0x20 0x00` PES prefixes, adding PCS (`0x10`) HD/SD coordinate fallback, keeping `canvas: None` when no DDS/PCS is seen, and omitting `-canvas_size:s:N` when `None` so FFmpeg auto-adapts.
  - Upgraded `dvb_interleave_command()` (`-thread_queue_size 512`, `-max_interleave_delta 4000000`, `-max_muxing_queue_size 4096`, `-muxing_queue_data_threshold 16777216`), added `-thread_queue_size 512` before piped DVB encoder inputs, and enabled seekable interleaving for DVB recordings (preserving `async=1` audio compensation).
- **1seg & High quality H.264 modes (`access.py`, `server.py`, `web/index.html`, `web/app.js`, `web/locales.js`, `web/sw.js`)**:
  - Added `hq` (`High quality · H.264`, High profile, Lanczos on CPU, `>=16 Mbps`, `256 kbps` AAC) and `oneseg` (`1seg`, H.264 Main Level `3.1`, `320×180`, `15 fps`, `350 kbps`, `64 kbps` AAC); both enforce account limits and reject `copy`.
  - Bumped asset tags to `?v=dvb-presets-20261224`, SW cache to `taohub-public-dvb-presets-20261224`, and displayed version to `v0.32.26`.
- **Verified & deployed**: Local `430` Python tests OK (`8` optional skips), `28` Node suites, `35` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK. All three port `8787` instances (`home`, `C`, `NAS`) passed candidate DVB/media tests, real Intel VAAPI `1seg`/`hq` encodes, backup/overlay rollout (`data_preserved`: `14`/`13`/`4`, `runtime_preserved=true`, `others_unchanged=true`, `http=200`, `anon=401`), and all 5 external endpoints. Real Host `C` recording interleaver slice reduced skew from `-0.434..-0.914s` to `-0.118..0.039s`.
- **Pending**: 5+ minute real-broadcast lip-sync / live-caption generation delay and physical-device playback verification of `1seg` / `hq`.

## v0.32.22 — 2026-12-23

- **Live upcoming preview inside `#search-suggest` (`web/search-ui.js`, `web/style.css`, `web/locales.js`, `web/index.html`, `web/sw.js`, `tests/test_service_worker.cjs`)**:
  - Typing a query in `#search` under **All** or **Upcoming** now runs a `250ms` debounced `GET /api/guide/search` request (bounded 20-entry `30s` cache, race protection, deduplication against **On now**, SERP cache priming) and shows up to `5` matching upcoming programmes directly inside `#search-suggest` with channel badges, `<mark>` highlights, local-timezone timestamps, and **See all {count} upcoming programmes →**. Clicking a row opens `#programme-dialog` with **Watch**, **Record once**, and **Create Autorec…**.
  - Bumped asset query tags to `?v=gsearch-20261223c`, SW cache to `taohub-public-gsearch-20261223c`, and version to `v0.32.22`.
- **Verified locally**: Visually inspected headless Chrome screenshots on desktop (`1280×800`) and mobile (`390×844`) typing `"聖誕"` against real `server.py` (3 rows, `<mark>` highlights, `overflowX=0`, clicking opened `#programme-dialog` with `Record once` and `Create Autorec…`); `28` Node suites, `34` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK; `424` Python tests OK (`8` optional skips) in `78.138s`.
- **Pending**: Not deployed to `home`, `C`, or `NAS` yet.

## v0.32.21 — 2026-12-23

- **Fixed `.global-search` CSS leak in `#search-suggest` (`web/style.css`, `web/index.html`, `web/sw.js`, `tests/test_service_worker.cjs`)**:
  - Changed `.global-search input` and `.global-search button` selectors to direct children (`.global-search>input`, `.global-search>button`, `.global-search>button:hover`) so scope pills and suggestion rows inside `#search-suggest` no longer inherit the topbar submit button's `54px` width, orange fill, or `26px` font size.
  - Updated `.search-suggest` border to `#3f3f3f` for classic dark theme contrast, bumped `/style.css?v=gsearch-20261223b`, SW cache `taohub-public-gsearch-20261223b`, and version `v0.32.21`.
- **Verified**: Visually inspected headless Chrome screenshots of `#search-suggest` and `#/search` on desktop (`1280×800`) and mobile (`390×844`) against real `server.py`; local `424` Python tests OK (`8` optional skips), `28` Node suites, `34` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK; deployed & verified across `home`, `C`, and `NAS` port `8787` instances (`payload_hashes=4`, `runtime_preserved=true`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`) and all 5 external endpoints.

## v0.32.20 — 2026-12-23

- **iOS guide time input overflow fix (`web/style.css`)**:
  - Applied `-webkit-appearance: none; appearance: none; display: block; width: 100%; min-width: 0; max-width: 100%; box-sizing: border-box;` and left-aligned `::-webkit-date-and-time-value` for date/time inputs, and switched `.guide-toolbar` at `<= 600px` to a strict 2-column CSS Grid (`minmax(0, 1fr) minmax(0, 1fr)`) so `#guide-time` fits cleanly inside `.guide-toolbar`.
- **Google-style search popover & Search Result Page (`epg.py`, `server.py`, `web/search.js`, `web/search-ui.js`, `web/guide-ui.js`, `web/index.html`, `web/app.js`, `web/locales.js`)**:
  - Extended `GET /api/guide/search` with `guide_search_params()` accepting optional `from`/`to` epoch bounds and filter-only queries (preserving `guide_search_query()`, ACL/revision re-checks, and `400` validation) and registered authenticated `/search.js` and `/search-ui.js`.
  - Topbar `#search` opens a floating Google-style suggestion panel with scope pills (`All`, `On now`, `Upcoming`, `Channels`), instant channel/live matches, and keyboard navigation.
  - Added dedicated `#/search` Search Result Page with category tabs, post-entry filters (`Channel number or name`, `Channel tag`, `Broadcast time` presets + `Custom time…`, `Favourites only`), safe `<mark>` highlights, pagination, **Watch live**, **Channel schedule**, **Show in guide**, and admin-only direct recording actions (**Instant record**, **Record once**, **Create Autorec…**).
  - Bumped asset query tags to `?v=gsearch-20261223`, SW cache to `taohub-public-gsearch-20261223`, and version to `v0.32.20`.
- **Verified locally**:
  - `424` Python unit tests OK (`8` optional skips) in `98.739s`, `28` Node suites (including new `tests/test_search.cjs`), `34` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK.
  - Headless Chrome against real `server.py` (mocked TVH upstream): `14/14` viewport × theme checks (`320×568`–`1280×800` × `classic`/`hello`) passed for `#guide-time` containment, `#search-suggest`, `#/search` SERP with `<mark>` highlights, and `Custom time…` inputs; admin view at `375×812` showed all `5` DVR buttons (`0` for non-admin).
- **Pending**:
  - Not deployed to `home`, `C`, or `NAS` yet; physical iPhone Safari verification remains pending after deployment.

## v0.32.19 — 2026-12-22

- **Mobile responsive layout fixes (`web/style.css`, `web/index.html`, `web/sw.js`, `tests/test_service_worker.cjs`)**:
  - Fixed mobile `.topbar` wrapping/clipping by sizing `#open-timezone-top` and `.language-control select` across `<= 760px`, `<= 599px`, `<= 400px` breakpoints (hiding `#open-timezone-top` at `<= 359px` and in `data-remote-open`; timezone stays accessible in the sidebar menu).
  - Fixed `.guide-toolbar .guide-scope-label` mobile cascade override (`min-width: 0; flex: 1 0 40%`), stacked `#recordings-view .browse-heading` and `.dvr-panel-toolbar` on `<= 600px`, raised mobile search inputs to `16px` against iOS auto-zoom, switched `#timezone-dialog` to `overflow: auto`, made `.dvr-channel-menu` inline (`position: static`) inside `#timezone-dialog` and on `<= 600px`, and removed a duplicate `.epg-search-badge.on-air` rule.
  - Bumped `/style.css?v=mobile-layout-20261222`, SW cache to `taohub-public-mobile-layout-20261222`, and displayed version to `v0.32.19` (`#tao-version` and `.about-version`).
- **Verified**:
  - Local: `16/16` headless Chrome checks (`320×568` to `1280×800` × `classic`/`hello` with admin controls), `422` Python unit tests OK (`8` optional skips) in `75.627s`, `27` Node suites, `32` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK.
  - Port `8787` instances on `home`, `C`, and `NAS`: candidate `test_service_worker.cjs` + `test_i18n.cjs` passed per host; post-activation checks (`payload_hashes=4`, `runtime_preserved=true`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`) and all 5 external endpoints passed.
- **Pending**:
  - Physical iPhone Safari / Android Chrome device verification (virtual keyboard, safe-area insets, touch feel) remains to be confirmed by the user.

## v0.32.18 — 2026-12-21

- **Linux IANA timezone switcher, admin defaults & timezone-aware DVR (`timezone_settings.py`, `web/timezone.js`, `server.py`, `epg.py`, `recordings.py`)**:
  - Uses standard-library Python `zoneinfo` (with 60s `list_timezones()` cache) and browser `Intl.DateTimeFormat` for automatic DST. BML (Tokyo), MHEG-5 (Hong Kong), UTC epochs, and `tao-gags.js` remain untouched.
  - Added `GET /api/timezone`, `POST /api/timezone` (signed-in account sync; guests save in browser), `POST /api/timezone/defaults` (admin `default_timezone` + `server_timezone`, revisioned `409`), topbar `#open-timezone-top`, sidebar `#open-timezone`, and searchable `#timezone-dialog`.
  - Integrated active timezone into clocks, EPG (`23h`/`25h` DST day boundaries), recordings lists, and added searchable **Timezone** selector with live DST/server-time preview and authoritative backend conversion in Recording, Autorec, and Time Record modals.
  - Added `timezone_settings.py` to `Dockerfile`, `Dockerfile.cpu`, and `Dockerfile.system-ffmpeg`; bumped SW cache to `taohub-public-tz-20261221`, asset tags to `?v=tz-20261221`, and displayed version to `v0.32.18`.
- **Verified**:
  - Local: `422` Python unit tests OK (`8` optional skips) in `74.534s`, `27` Node suites, `32` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK.
  - Port `8787` instances on `home`, `C`, and `NAS`: candidate `75` Python tests OK (`2` `lavfi` skips) + `5` Node suites per host; post-activation checks (`payload_hashes=19`, `runtime_preserved=true`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`) and all 5 external endpoints passed.
- **Pending**:
  - Interactive browser check of `#timezone-dialog` and real Tvheadend cross-timezone Autorec / Time Record creation.

## v0.32.17 — 2026-12-21

- **Full-schedule EPG programme search (`epg.py`, `server.py`, `web/guide.js`, `web/guide-ui.js`, `web/index.html`, `web/style.css`, `web/locales.js`)**:
  - Added `GET /api/guide/search` searching upcoming programmes across all available days (`stop > now`) with bounded caching, regex escaping, multi-token channel+title fallback, strict ACL/cache isolation, and post-read revision re-checks.
  - Added **Search scope** selector (default **All upcoming programmes**, optional **This time window**) with chronological results, tag/favourites filtering, **Show in timeline** jump, and existing programme detail/watch/record actions.
- **Background library (`146.jpg`–`158.jpg`, total `158`)**:
  - Added 13 individually cropped `1920×1080` progressive RGB JPEG photos (EXIF stripped) and updated `web/backgrounds.js`, `photo-import.json`, and background READMEs. Visually verified the 6 cropped 3:2 frames (`148.jpg` refined to `cy=0.455`).
  - Bumped SW cache to `taohub-public-epg-search-20261221`, asset query tags to `?v=epg-search-20261221`, and displayed version to `v0.32.17`.
- **Verified locally**:
  - Full Python suite (`416` run, `8` optional skips; 1 new test fixture restored `tags=['hk']` then `test_guide` + `test_photo_backgrounds` ran `16` OK in `2.852s`), `26` Node suites (`23` guide assertions + `158`-photo check), `31` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK.
- **Pending**:
  - Real Tvheadend multi-day search check, interactive browser verification, and deployment to `home`, `C`, `NAS` (not deployed in this turn).

## v0.32.16 — 2026-12-19

- **Fixed searchable DVR channel dropdown CSS (`web/style.css`, `web/index.html`, `web/sw.js`)**:
  - Replaced Flexbox on `.dvr-channel-options` with block scrolling (`display: block; max-height: 220px; overflow-y: auto; overflow-x: hidden`) and `min-height: 34px` on `.dvr-channel-option` so long channel lists never squish rows vertically.
  - Raised specificity to `dialog .dvr-channel-search:not([type=checkbox])` (including `html[data-theme=hello]`) to fix oversized search input padding/font and floating focus ring.
  - Aligned `.dvr-form>.dvr-field` / `>label` spacing with sibling dialog fields.
  - Bumped `/style.css?v=dvr-search-20261219b`, SW cache `taohub-public-dvr-search-20261219b`, and displayed version `v0.32.16`.
- **Verified**:
  - Local: `411` Python unit tests OK (`8` optional skips), `26` Node suites, `31` `web/*.js` syntax checks, `bash -n install.sh`.
  - Port `8787` instances on `home`, `C`, and `NAS`: candidate `69` Python tests OK (`2` `lavfi` skips) + `4` Node suites per host; post-activation checks (`payload_hashes=4`, `runtime_preserved=true`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`) and all 5 external endpoints passed.
- **Pending**:
  - Visual confirmation in the user's real browser after refresh.

## v0.32.15 — 2026-12-19

- **Searchable channel selector in recording forms (`web/recordings.js`, `web/style.css`, `web/locales.js`)**:
  - Added a searchable dropdown wrapper around the hidden `#dvr-channel` `<select>` in **Recording settings**, **Autorec settings**, and **Time Record settings**, supporting channel number (including leading-zero and `NFKC` full-width digit normalization), channel name, multi-token matching, exact/prefix ranking, `All channels` in Autorec, keyboard navigation (`ArrowDown` / `ArrowUp` / `Enter` / `Escape`), and safe plain-text rendering.
  - Fixed `openAddModal()` comparing `active()` to itself instead of `previousSource`, so switching Tvheadend servers reloads DVR channels/state properly.
  - Bumped SW cache to `taohub-public-dvr-search-20261219`, asset tags to `?v=dvr-search-20261219`, and displayed version to `v0.32.15`.
- **Verified locally**:
  - `411` Python unit tests OK (`8` optional media/dependency skips), `26` Node suites (including expanded `tests/test_dvr_ui.cjs`), `31` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK.
- **Pending**:
  - Interactive real-browser visual/touch check on `#dvr-manager` and deployment to active hosts (`home`, `C`, `NAS`, not deployed in this turn).

## v0.32.14 — 2026-12-17

- **Original TS default & instant VLC launch (`POST /api/vlc-session`, `PassthroughSession`)**:
  - Set `Original TS · No transcoding (all tracks · default)` (`ts`) as the default **Open in VLC** format across `web/vlc.js`, `web/index.html`, and `web/locales.js` (`en` / `zh-Hant` / `ja`), while preserving optional `Transcoded HLS` selection and automatic HLS restriction for limited accounts.
  - Added `PassthroughSession` + `POST /api/vlc-session` (`server.py`) and `adopt_passthrough` adoption (`server.py`, `recordings.py`) so clicking a live channel or recording in Original TS mode makes **Open in VLC** immediately clickable with zero `ffprobe` or FFmpeg startup, while allowing `/api/play` and `/api/recordings/play` to seamlessly adopt the unclaimed standby session (`replace`) if playback continues in TaoHub.
  - Bumped SW cache to `taohub-public-vlc-ts-20261217b`, asset tags to `?v=vlc-ts-20261217b`, and displayed version to `v0.32.14`.
- **Verified**:
  - Local: `411` Python unit tests OK (`8` optional media/dependency skips), `26` Node suites, `31` `web/*.js` syntax checks, `bash -n install.sh`, `20` `tools/tests` OK.
  - Port `8787` instances on `home`, `C`, and `NAS`: candidate `62` Python tests OK (`2` `lavfi` skips) + `4` Node suites per host; post-activation verification (`runtime_preserved=true`, `payload_hashes=10`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`) and all 5 external LAN/Tailscale endpoint checks passed.
- **Unverified**:
  - Real playback in physical desktop/mobile VLC apps with default instant Original TS handoff.

## v0.32.13 — 2026-12-17

- **Original TS / stream passthrough for Open in VLC (`server.py`, `recordings.py`, `tvh_profiles.py`, `web/*`)**:
  - Added per-device **Open in VLC** mode selector (`#vlc-stream-mode` in Playback settings + in-dialog `#vlc-dialog-mode`, stored under `taohub-vlc-stream-mode`): **Transcoded HLS (default)** or **Original TS · No transcoding (all tracks)**.
  - Added session-scoped `/ts/<session_id>/<media_token>/stream.ts` (and `/tvh/<profile>/ts/...` via `tvh_profiles.py`):
    - **Live TV**: relays Tvheadend `/stream/channel/<id>` with `profile=pass` (all video, audio, subtitle, and data tracks passed through).
    - **Recordings**: relays `/dvrfile/<recording_id>` with HTTP `Range` (`206`) / `HEAD` / `416` validation.
    - Calling `Playback.enter_passthrough()` stops server-side FFmpeg/interleaving immediately; `Playback.stop()` closes all active raw streams immediately on Stop, channel switch, logout, sleep timer, or revocation.
    - Enforces `raw_ts_principal_allowed()` (signed-in admins or unrestricted principals only; restricted viewers keep transcoded HLS only), redacts `/ts/` tokens in logs, and updates all three desktop VLC launcher scripts to accept `.ts` URLs alongside HLS playlists.
- **Local verification**:
  - `python3 -m unittest discover -s tests`: `410` tests OK (`8` optional-dependency skips).
  - All `26` `tests/*.cjs` Node suites, `31` `web/*.js` syntax checks, `bash -n install.sh`, and `20` `tools/tests` passed.
  - Not yet deployed to `home`, `C`, or `NAS` containers (awaiting user confirmation) and not tested interactively against physical desktop/mobile VLC clients.

## v0.32.12 — 2026-12-17

- **Recording playback fix (`recordings.py`)**:
  - Diagnosed live recording playback startup failure on Host `C` (`ValueError: Recording subtitle detection timed out.`) to the second `ffprobe` pass scanning an entire multi-GB recording over `SourceBridge` when early packets contained no DVB subtitles.
  - Added `dvb_subtitle_canvases()` reading a bounded 6 MB range (`Range: bytes=0-6291455`) via `ffprobe -i pipe:0` with graceful `(720, 576)` fallback on timeout, error, or empty packets.
- **Live instant/program recording & settings (`recordings.py`, `server.py`, `tvh_profiles.py`, `web/*`)**:
  - Added live playback actions (`● Instant record (Nm)` / `■ Stop recording` and `● Record program`) and Now & Next EPG row triggers for signed-in administrators, checking active timers to avoid duplicate recordings and toggling to `Stop recording` while active.
  - Added server-wide `DvrSettings` (`GET`/`POST /api/recordings/settings`, `dvr-settings.json` excluded in `.gitignore`, registered in `tvh_profiles.py`) with `instant_record_minutes` (default `30`, range `1`–`1440`) and admin-only writes (`403` for non-admin/guest, `409` on revision conflict).
- **Local verification**:
  - `python3 -m unittest discover -s tests` passed (`408` tests OK, `8` optional-dependency skips); all `26` `tests/*.cjs` suites, `web/*.js` syntax checks, and `bash -n install.sh` passed.
- **Host sync & live verification (`home`, `C`, `NAS` port `8787` only)**:
  - Offline candidate images built and passed (`120` Python tests OK with `5` skips including `2` non-`lavfi` production FFmpeg skips + `test_dvr_ui.cjs` + `test_service_worker.cjs`) on all three hosts.
  - Activated via per-host Compose overlays with pre-backup, invariant runtime/env/mount/media/setting checks (`settings_preserved`: `13` on `home`, `13` on `C`, `4` on `NAS`), and JSON `401` checks on `/api/recordings`, `/api/recordings/manage`, `/api/recordings/settings`. Unrelated instances (including `8788`) untouched.
  - Verified live `recordings.source_tracks(..., refresh=True)` completed cleanly (`0.72s` on `home`, `2.12s` on `C` `翡翠台` DVB recording with `3` subtitle tracks, `1.04s` on `NAS`) and `recordings.start` on `C` reached `ready=True, error=None` in `8.54s`.
  - Still unverified interactively in a real phone browser: end-to-end live-TV timer creation/cancellation UI against a live Tvheadend server (covered by `tests/test_dvr_management.py` and `tests/test_dvr_ui.cjs`).

## v0.32.11 — 2026-12-17

Refactored the **Recordings** page into Tvheadend-style tabs inside `#recordings-view`
following TaoHub's Classic and Hello themes: **Finished Recordings** (default first view),
**Upcoming / Current Recordings**, **Autorec**, **Time Record**, **Failed Recordings**, and
**Removed Recordings**, using `<dialog id="dvr-manager">` only for Add/Edit forms and EPG
editors. Added a read-only sign-in hint for unauthenticated LAN guests while keeping
backend DVR management restricted to signed-in administrators. Hardened frontend
`api()`/`request()` helpers to avoid raw `<!DOCTYPE ...>` JSON parse errors on HTML/401
responses, bounded `tvh_json()` reads, guarded malformed numeric fields in `catalogue()`,
and separated TVH `completedError`/`completedWarning` vs `File missing`/`fileremoved`
classification (`failed` vs `removed`).

Verification: 405 workspace Python tests OK / 8 existing optional skips, all 26 Node
`.cjs` suites, `web/*.js` syntax checks, and `install.sh` shell check pass. All three
active `8787` instances (home, C, NAS) passed 117 candidate Python tests (5 production-image
skips) plus Node UI/SW candidate tests, consistent `/data` backups, post-activation
runtime/settings/media/14-payload-hash checks, external HTTP/Tailscale HTTPS JSON-401
checks, and read-only live TVH category checks (home/NAS: 805 finished, 51 upcoming,
76 failed, 37 removed, 25 autorec, 3 timerec; C: 91 finished, 120 upcoming, 3 failed,
17 removed, 72 autorec, 1 timerec). Other containers including the secondary `8788`
instance remain unchanged. Physical phone/TV rendering remains unverified.

## v0.32.10 — 2026-12-17

Recording management is restricted to named administrators on the currently
selected TVH. It adds upcoming-entry creation/editing/enabling/disabling, stopping,
explicit destructive deletion, and Autorec/Time Record management with profile/
channel selectors and rule controls. EPG opens either a single-recording form or
an editable exact-title Autorec form before creation. Existing viewer playback,
source/channel ACL, account identity and recording transcode limits are retained.
No new dependency, vendor change, database format or upstream credential exposure.
TVH schedules/files remain authoritative. See current README and VALIDATION for
supported fields and deletion/time semantics.

Verification covers404 workspace Python tests /8 optional skips,26 Node suites,
syntax checks, HTTP authorization/CSRF/source rejection, synthetic UI/EPG/mobile
flows and live isolated TVH CRUD plus a short stop/file-delete test. Source response
reads and catalogue paging are bounded; stale writes require refresh. External
TVH edits can race after a revision check because TVH has no compare-and-swap API.
Only test-owned objects/files are changed by validation. Home and NAS configured
sources pass the three DVR CRUD round trips; the C source account reads channels
but returns403 for every DVR grid. Its permissions were retained, and the UI
explains that a DVR-capable TVH connection account is required. Native TV DVR
controls, physical phones and broad TVH-version coverage remain unverified.

All three current8787 apps are updated. Each candidate passed116 affected tests
with5 explicit production-image media/dependency skips. The final failed-entry
classification correction passed13 DVR tests per host. Runtime environment,
mounts/devices, all20 payload hashes and both media executable hashes match each
host's baseline. Saved JSON setting hashes match (home13, C13, NAS4); other
containers including the secondary instance remain unchanged. HTTP and strict
external Tailscale HTTPS checks pass on all three. The C health checker was
corrected to use its retained bound address rather than assuming loopback.
Consistent stopped-data backups, pinned rollback images and original Compose
files remain on each host. Deployment evidence and Release receipts stay local.

## v0.32.9 — 2026-12-14

Recording playback takes its timeline/seek bounds from the seekable file duration
when available. Newly prepared recording HLS starts at segment zero at normal
speed. Existing recording-only audio fill/trim remains; source/channel permission
checks and account limits are unchanged. Retro CRT is an optional device-only
player appearance in either site layout: number OSD, optional names/program title,
color/size/corner/timeout, rounded frame, optional scanlines, volume meter and reset.
Native video full screen/VLC cannot include DOM styling. No new media dependency.

The prior picture-corruption issue was traced upstream of TVH: simultaneous raw
RTP capture was clean internally while the relay's remux output had H.264 errors.
The affected relay channel now passes the original transport stream, with all other
channel configuration preserved and backed up. A post-change TVH capture and an
isolated new TVH recording decode cleanly in bounded checks. Old damaged recordings
are retained; missing source bytes cannot be recovered. Exact remux loss mechanism
and long-term physical-device playback remain unproven.

Verification: 389-test Python suite OK /8 optional skips, followed by all19 access
tests including the added authenticated/unauthenticated CRT asset check. All25 Node
suites, web syntax and installer syntax pass. Chromium 152 real recording playback,
60-second seek and 5,000-second seek beyond stale DVR metadata pass; the old file
measures14,287.528s rather than the DVR's4,110s. Desktop and390px CRT checks show no
horizontal overflow. These are headless-browser checks, not physical TV/iPhone
verification. Only the requested home8787 app is in this deployment batch; other
app instances are outside this task. Home8787 deployment passed runtime/mount/device/environment checks, all13 saved
JSON setting hashes, application payload hashes, HTTP200 and anonymous API401;
other containers were unchanged. A pinned previous image and consistent stopped
data backup are retained. Release receipts remain local; see VALIDATION.md for
test scope.

## v0.32.8 — 2026-12-11

Bilingual ARIB/ATSC captions share appearance and placement; the UI now says
Bilingual and explains automatic source selection (ARIB Japanese / ATSC English).
Recording audio fills/trims timestamp gaps to preserve pitch rather than applying
live soft compensation. Existing config keys, target language, ACL and caption
clear deadlines are retained. Locale cache rollover also clears the old owned
playback-engine cache; private responses remain uncached.

Current verification: workspace Python 386 OK /8 optional skips; all23 Node suites,
web syntax and both installer syntax checks pass. Chromium paired-caption render,
synthetic drift/pitch, authorized bounded CITY extraction with a fake translator,
and actual recording start/seek checks pass. Each of the three authorized current
8787 instances has a retained-image/data/settings backup and passes95 affected
candidate tests /5 skips; all55 runtime hashes, HTTP/auth entry checks and external
strict HTTPS checks pass. Existing media binaries, persistent settings and other
containers remain unchanged. Details and production-image test limitations are in
application VALIDATION.md; these are current results, not historical baselines.

Historical issue (upstream cause isolated in v0.32.9 above): the TVH-served original recording sample already has H.264 and MP2
decode errors with two independent FFmpeg builds; the Range bridge returns
identical bytes. Pitch compensation is improved, but the reported picture
corruption and long-run audio/video behavior are not claimed resolved. Investigate
the upstream recording/source path; do not delete or rewrite the user's recordings.
NAS self-HTTPS from inside its app container timed out; externally verified HTTPS
works. Paid translation and physical native-fullscreen/device playback were not
tested. Release publication follows the standing automatic workflow; local receipts
record the actual commit/tag/upload result rather than another completion commit.

## GitHub synchronization

The user authorized publishing reviewed source to HKQR916/taohub main and automatic
synchronization after each completed, verified batch of authorized work. This
replaces the earlier no-GitHub instruction, without adding deployment authority.
GITHUB-SYNC.md records checks and the connector-based workflow. No private runtime
state is eligible for publication. Preserve remote changes and initial history;
never force push. A filesystem watcher is not installed.

Native Git is used for bulk publication; authentication belongs to the workstation,
not this repository. The connector can write small blobs, but the first large
font transfer did not complete or move main. Check Git refs/log and the local
`.git/taohub-sync/receipt.json` for actual publication status; preparation is not
a successful push. No credential helper secrets are stored in source.

## GitHub introduction — 2026-12-11

Root README.md now introduces the v0.32.7 application in English; README.zh-HK.md
provides Traditional Chinese (Hong Kong), with reciprocal language links.
Both cover live TV/radio, recordings, captions/translation, BML/MHEG, playback,
accounts/multiple sources, client choices and Ubuntu/Synology setup. Claims remain
bounded by current source and existing validation; no new runtime capability or
production deployment is implied. KonomiTV's feature-led introduction was a layout
reference only, with original TaoHub text and owner-supplied screenshots.

Twelve screenshots are under docs/screenshots, with desktop title bars cropped,
metadata removed and the settings account name covered. The asset README records
preparation, final hashes and third-party content boundaries. No original desktop
captures, private settings or topology are published. Root ignore and the sync
guard explicitly admit only the two language READMEs and named screenshot files;
a regression check rejects arbitrary adjacent documentation/assets.

Verification: both READMEs' local links/images and section anchors resolve; all
12 PNGs decode with the expected crop dimensions and no EXIF/GPS. Pixel comparison
against each original crop matches, except the documented account-name rectangle.
The sync guard suite has 5 passing tests; publication audit and task diff whitespace
checks pass. Application runtime, dependencies, vendor and existing resources are
unchanged, so the media suite was not rerun for this documentation-only update.
Publication status must be checked from Git refs/receipt, not this preparation note.

## Introduction expansion / Japanese — 2026-12-11

All three root READMEs now include the creator's stated origin: a KonomiTV-like
experience for Tvheadend, motivated by VLC deinterlacing setup and the Intel GPU
in the Tvheadend NUC. The name means Hu Tao's Hub, with a short song excerpt and
explicit thanks to KonomiTV. This expands the initial layout-only acknowledgment
with the creator's newly supplied development history. English prose now uses
American English; actual UI labels and existing filenames are preserved.

Creator-provided facts are attributed as examples: most radio/loading photos are
from the City of Toronto (416/647 area), and the AVS+ example uses Zhongshan DTMB
554 MHz. These are not newly executed location/reception tests. Documentation
now explicitly describes implemented controlled BML online functions and Always
Allow, while retaining the MHEG network limitation and optional decoder bounds.
Read-only completed-recording search/playback, seek/30-second skip/resume and
original download are described; scheduling/deletion remain in Tvheadend.

README.ja.md is a complete Japanese introduction with reciprocal language links.
Three additional owner-supplied screenshots show the guide, completed recordings
and recording player. The same lossless title-bar crop and metadata removal are
used; the asset manifest now covers 15 images. Ignore/sync allowlists explicitly
admit the Japanese README and those three assets.

Validation for this follow-up: all three READMEs' local targets, anchors and 15
image references checked; three new PNGs match exact source crop pixels and have
no EXIF/GPS; all 15 manifest hashes match. Sync guard 5 tests, publication audit
and task diff whitespace check pass. No runtime/vendor/dependency changes, live
TVH/translation requests, host deployment or restart; full media suite not rerun.
Git refs and the sync receipt identify actual publication status.

## Release packaging and install shortcuts — 2026-12-11

The three introduction READMEs now use first-person, more conversational prose;
English remains American English. They explicitly mention Chinese AVS+ channels
(such as DTMB from China), Toronto as where the author lives, and separate feature
subsections for the provided examples. Ubuntu/Synology quick commands download
the latest release installer with --avs-plus; source-build requirements, existing
installation boundaries and the package/repository layout difference are explained.

New tools/build_release.py exports only an immutable committed application subtree
under harbour-tv/, with gzip-9 compression, a version/hash-pinned downloader,
SHA256SUMS and source metadata. tools/release-install.sh is the downloader template;
it validates HTTPS downloads, checksum and tar paths/types, refuses existing paths,
forwards installer arguments and supports --download-only. docs/RELEASING.md records
build/publication/verification. Root ignore/sync allowlists include only these
reviewed additions. Release archives remain outside Git in ignored work/.

Prepublication checks: tools suite 12 pass, including both platform dispatch paths,
checksum failure, traversal, existing directory/symlink preservation, download-only,
immutable source export, required artifacts and deterministic compression. Existing
Ubuntu/Synology installer suite: 40 pass, run from the application directory after
correcting an initial discovery invocation from repository root. All three shell
scripts pass bash -n; README local links, anchors, 15 image refs and six matching
one-command examples checked; diff/publication checks pass. No app runtime/media,
vendor, dependency or host configuration changes. No physical DSM/GPU install or
full media compilation is implied. Package/public release results must be verified
from release assets/metadata and Git refs; the preparation note alone is not proof
of publication. See the next release verification entry for actual results.

### Release downloader directory-entry correction

The first published v0.32.7 package's public --download-only test downloaded and
verified the archive but safely stopped at path validation: a trailing slash on
normal directory entries became a double slash in the validator's wrapper.
No installer/service started. The earlier miniature fixture had only regular files;
adding real root/nested directory entries reproduced three positive-path failures.
The fix removes one directory trailing slash before the same traversal checks;
malicious traversal remains rejected. The corrected tool suite passes all 12 tests.
A new packaging revision v0.32.7.1 replaces the latest download (app stays v0.32.7);
the initial tag/assets are retained, with a superseded notice instead of overwrite.
README manual asset names and the release procedure now use that packaging revision.

Tar member timestamps are explicitly pinned to the selected source commit, rather
than Git's default current time for subtree-tree archives. The packaging fixture
uses a historical commit time and asserts every member timestamp, in addition to
comparing repeated compressed hashes. Application version remains unchanged.

### Release publication verification — completed 2026-12-11

Published https://github.com/HKQR916/taohub/releases/tag/v0.32.7.1 as latest,
with four assets: source tar.gz, install-taohub.sh, SHA256SUMS and release.json.
The tag resolves to source commit c3540f5e0966b2cf2995c33d7ea69de2da1fee05.
Archive size: 143848283 bytes; SHA256: 72e129244e7861051f3597cdb33e7d753ffcca40a1d4db83ec9ba3800ee9afe3.
The application subtree remains unchanged (v0.32.7); this is an installer/package
revision. All 465 committed application file blobs/modes and every tar timestamp
match the selected source commit. Required vendor, fonts, photos, notices and
prebuilt web assets remain; runtime settings/secrets/caches are absent.

Before publication, draft asset sizes and GitHub-provided SHA256 digests matched
all four local outputs. After publication, the unauthenticated public latest
installer download matched the generated script byte-for-byte. Its --platform
synology --download-only path downloaded the versioned archive, passed SHA256 and
extracted successfully without starting an installer/service. All 465 extracted
files match the committed application bytes; no .env was created. Ubuntu and
Synology dispatch/argument preservation are covered by isolated shell fixtures;
40 existing installer tests also passed from the initial extracted application
(the application tree is identical). Physical DSM/GPU installation and full Docker
media compilation were not performed. No existing host was contacted or restarted.

The original v0.32.7 release is retained with a superseded notice for the initial
directory-entry validation failure; its tag/assets were not overwritten. Latest
now resolves to the corrected v0.32.7.1 release. README one-command links use the
stable latest downloader; each downloaded script pins its own release and hash.

## Automatic Releases and ATSC introduction — 2026-12-11

The user now authorizes a source package and GitHub Release after each completed,
verified update batch, including documentation. AGENTS.md, GITHUB-SYNC.md and
RELEASING.md record this standing scope without expanding deployment authority.
tools/github_sync.py publish now invokes tools/publish_release.py after source push.
The publisher derives the current application series from the committed README,
reserves existing release/draft/orphan-tag revisions, and builds the same immutable
main commit. It validates every archived source blob/mode/timestamp and all four
GitHub asset sizes/SHA256 digests before publication. Published tag/latest URL,
public installer bytes, hash-checked download-only extraction and extracted source
are checked afterward. No existing tag/asset is forced or clobbered.

Retries reuse the same commit's draft/published release and upload only missing
assets; mismatches stop for review. Source-push success and Release failure remain
separate states. Source and drafts are retained after failure. Receipts/evidence
stay under .git/taohub-sync and .git/taohub-releases; final reports use those actual
results rather than creating a recursive stream of completion-only doc releases.
This is a completed-batch workflow, with no watcher, scheduled monitor or host task.

The three READMEs retain stable latest-download commands for Ubuntu and Synology;
manual instructions no longer pin an old package filename. New first-person ATSC
sections introduce CITY/NBC playback, embedded CEA-608/708, track detection,
existing-provider translation, and administrator-saved shared CC appearance
(position, font/size, foreground/background/opacity and text edge). Native full-
screen appearance and retained source-caption data requirements are described.
This documents existing runtime capabilities, not new ATSC/receiver code.

Five owner-supplied screenshots are added to the explicit publication allowlist:
four desktop title-bar crops and an already-framed CC dialog kept on its original
canvas. Exact source pixels are preserved, metadata stripped, and final hashes
recorded in docs/screenshots/README.md. All 20 assets' manifest hashes and all
three READMEs' links/anchors/20 image refs/two latest commands pass local checks.

Tool tests: 18 pass, including automatic release invocation, post-push failure and
same-commit retry without losing unrelated edits, tag allocation/reservation,
asset mismatch/duplicate rejection, and refusing to execute a mismatched public
installer. Shell syntax and publication diff checks pass. App/media/vendor/assets
already in the application subtree are unchanged; full media/physical TV/DSM/GPU
installation testing is not rerun. No TVH/paid translation or production deployment
is part of this task. The first actual automated publication of this batch must
be checked from GitHub and .git/taohub-sync/release.json before claiming completion.

### First automatic-publication consistency fix

The first source push succeeded, but the initial gh release create followed by
an immediate paginated release-list read did not yet see the newly created draft.
It stopped before uploading assets. The draft v0.32.7.2 (target 7272fc9) is retained;
no published Release or tag was overwritten. The publisher now uses the REST POST
creation response directly, without depending on immediate list consistency. A
regression test enforces that no list read follows create; all 19 tool tests pass.
This correction is included in the same user task; the next package number reserves
the retained draft. Actual final publication remains subject to receipt verification.

Asset upload also has three bounded attempts, re-reading the draft by ID and
resending only missing files after a partial upload. A synthetic first-file-success /
remaining-upload-failure test confirms an existing file is not re-uploaded. All 20
tool tests pass after this resilience change; old draft reservations are preserved.
