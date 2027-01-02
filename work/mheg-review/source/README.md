### v0.32.32 — Unified HK TV National Anthem auto-mute guard (AnthemGuard)

- **Visual-primary detection with audio fingerprint fallback (`anthem_guard.py`, `build_anthem_fp.py`, `anthem_fp.npz`)**:
  - Based on issue `#1` / community contribution `Urayahaha/5fb6f92b235c7cda8741e91a0c011c1f`, added a unified Hong Kong TV National Anthem auto-mute guard enabled by default for Hong Kong TV channels (`香港地面` tag and HK station names, excluding radio).
  - Enables unified visual recognition by default (`ANTHEM_MUTE_VISUAL=1`, `ANTHEM_MUTE_VISUAL_INTRO=1`, `ANTHEM_MUTE_LOOKAHEAD_SEC=1.0`): matches the unified intro frame (`fig-1`) to mute immediately and the bilingual 《心連心》 end card (`fig-2`, bottom text strip masked) to restore audio on the next frame, with `8 kHz` 24-band audio fingerprint fallback for mid-song tune-ins.
  - Bundled `anthem_fp.npz` (`310 KB`, built and validated from a real HK broadcast recording with zero false triggers on a separate negative broadcast clip and `-140 dBFS` digital silence across all 3 AC-3 audio PIDs).
- **Minimal-FFmpeg compatibility fix (`SilentFrameBank._generate`)**:
  - Replaced `-f lavfi -i anullsrc=...` with raw zero PCM (`-f s16le -i pipe:0`) so silent frames for **ADTS AAC, LATM AAC, AC-3 2.0 & 5.1, E-AC-3, and MP2** generate cleanly on TaoHub's custom `/usr/local/bin/ffmpeg` build without the `lavfi` input device.
- **TaoHub integration (`server.py`, `requirements.txt`, `Dockerfile`, `Dockerfile.cpu`, `Dockerfile.system-ffmpeg`)**:
  - Hooked `guard.process(block)` into both `Session.feed()` (web HLS / audio / copy, keeping original TS passed to `datacast.push`) and `serve_raw_ts()` (external VLC raw TS), exposed `anthem_mute` in `Session.status()`, and ensured sidecar FFmpeg processes close cleanly in `enter_passthrough()` and `stop()`.
  - Default `fp_path` checks `${DATA_DIR}/anthem_fp.npz` first for hot-reload overrides before falling back to the bundled `/app/anthem_fp.npz`. Added `numpy>=1.26,<3` to `requirements.txt` and copied `anthem_guard.py`, `build_anthem_fp.py`, and `anthem_fp.npz` in all Dockerfiles.
- Bumped SW cache to `taohub-public-anthem-20270102` (`web/sw.js`, `tests/test_service_worker.cjs`) and displayed version to `v0.32.32` (`web/index.html`).

### v0.32.31 — Live Tvheadend status monitor (tuners, signal, streams, users & IPs)

- **Admin-only backend status API (`tvh_status.py`, `server.py`)**:
  - Added `GET /api/tvh-status` (also routed per server via `/tvh/<id>/api/tvh-status`) enforcing administrator access **before** any upstream Tvheadend call and returning normalized data from `/api/serverinfo`, `/api/status/inputs`, `/api/status/subscriptions`, and `/api/status/connections`.
  - Normalizes relative (`0–65535`) and decibel (`dBm` / `dB`) signal and SNR readings, converts subscription `in`/`out` bytes/sec into `bps`, aggregates deduplicated user/IP counts, keeps active items sorted first, and sanitizes upstream errors without leaking credentials or addresses (including graceful partial responses when an upstream account returns HTTP `403` on `/api/status/*`).
- **Live Status view (`web/tvh-status.js`, `web/index.html`, `web/app.js`, `web/access-ui.js`, `web/style.css`, `web/locales.js`)**:
  - Added an admin-only `#/status` page with KPI summary cards, tabs (`All`, `Streams`, `Tuners & Signal`, `Connections`), live search filtering (channel, tuner, username, client, IP), active-tuner filter, configurable auto-refresh (`Off / 2s / 5s / 10s`), color-coded signal/SNR meters, error counters (`BER`/`UNC`/`TE`/`CC`), mobile card layout, `hello` light theme support, and Traditional Chinese / Japanese translations.
- Bumped asset query tags to `?v=tvhstatus-20270101` (`locales.js`, `style.css`, `access-ui.js`, `tvh-status.js`, `app.js`), SW cache to `taohub-public-tvhstatus-20270101` (`web/sw.js`, `tests/test_service_worker.cjs`), and displayed version to `v0.32.31` (`web/index.html`).

### v0.32.30 — Searchable channel filter in Search & EPG and Default recording profile

- **Reusable searchable channel filter (`web/channel-picker.js`, `web/style.css`, `server.py`, `web/locales.js`)**:
  - Added an authenticated `channel-picker.js` widget supporting channel number matching (with leading-zero stripping and NFKC full-width digits), channel name search, Simplified/Traditional Chinese cross-script folding (reusing `web/zh-variants.js`), keyboard navigation (`ArrowDown`/`ArrowUp`/`Enter`/`Escape`), clear button, safe outside-click dismissal (`composedPath()`), XSS-safe DOM rendering (`textContent`), dark/`hello` theme styling, and inline mobile dropdown layout.
- **Search Page & Programme Guide integration (`web/search.js`, `web/search-ui.js`, `web/guide.js`, `web/guide-ui.js`, `web/index.html`)**:
  - Replaced the free-text channel filter input on `#/search` and added a channel filter control on `#/guide` using the searchable channel picker. Options dynamically follow tag, favourites, and visibility filters (resetting automatically if the selected channel leaves the filtered set).
  - Both pages apply exact `channelId` filtering client-side and pass `channel=<id>` to `/api/guide/search` (with `#/search` preserving legacy `?ch=` bookmark compatibility).
- **Default DVR recording profile (`recordings.py`, `web/recordings.js`)**:
  - Added `order_dvr_profiles()` to move Tvheadend's built-in Default profile (blank name, or named fallback `Default` / `(default profile)` / `Default Profile`) to index `0` while keeping the relative order of all other profiles.
  - Added `defaultProfileUuid()` in `web/recordings.js` so Instant record, Record program, new/EPG-seeded recordings, Autorec, and Time Record default to the Default profile even if upstream reorders profiles. Added S/T Chinese folding to the DVR modal channel search.
- Bumped asset query tags to `?v=chfilter-20261229` (`locales.js`, `style.css`, `channel-picker.js`, `guide.js`, `guide-ui.js`, `search.js`, `search-ui.js`, `recordings.js`), SW cache to `taohub-public-chfilter-20261229` (`web/sw.js`, `tests/test_service_worker.cjs`), and displayed version to `v0.32.30` (`web/index.html`).

### v0.32.29 — Fix Intel VAAPI DVB subtitle scaling on dynamic SD/HD canvas transitions

- **Fixed shrunken top-left DVB subtitles on Intel VAAPI (`server.py`, `tests/test_dvb_gpu.py`, `tests/test_dvb_interleave_media.py`)**:
  - When opening probe packets contain no DVB subtitle packet (`track['canvas']` is `None`), `command()` omits `-canvas_size:s:N` so late-arriving HD subtitles are not clipped at `y=576`. However, FFmpeg's `sub2video` starts emitting empty transparent frames at the main video resolution (`1920×1080`) and switches to `720×576` when an SD no-DDS DVB subtitle arrives (for example, Hong Kong broadcast feeds).
  - On the Intel VAAPI Bob + GPU `overlay_vaapi` path, feeding `[0:s:N]format=bgra,hwupload` directly into `hwupload` kept the initial `1920×1080` VAAPI surface pool and copied the `720×576` frame unscaled into the top-left corner.
  - Now scales the sparse subtitle stream on CPU before upload (`[0:s:N]scale={out_w}:{out_h}:flags=bilinear,setsar=1,format=bgra,hwupload`) so `hwupload` always receives fixed `{out_w}×{out_h}` BGRA frames while keeping the main video entirely on VAAPI GPU and preserving late HD DVB subtitle adaptation.
- Bumped SW cache to `taohub-public-dvb-vaapi-20261228` (`web/sw.js`, `tests/test_service_worker.cjs`) and displayed version to `v0.32.29` (`web/index.html`).

### v0.32.28 — 10 new cropped 1920×1080 backgrounds (`159.jpg`–`168.jpg`, total 168)

- Added 10 user-supplied owned photographs (`159.jpg`–`168.jpg`, total `168` backgrounds) cropped individually to `16:9` and Lanczos-resized to `1920×1080` progressive RGB JPEGs (quality `92`, EXIF/GPS stripped). Updated `web/backgrounds.js`, `web/backgrounds/photo-import.json`, `web/backgrounds/README.md`, `photo-build/README.md`, `tests/test_photo_backgrounds.py`, and `tests/test_backgrounds.cjs`.
- Bumped asset query tags to `?v=sd1m-20261224b` (`backgrounds.js`, `locales.js`, `app.js`), SW cache to `taohub-public-sd1m-20261224b` (`tests/test_service_worker.cjs`), and displayed version to `v0.32.28` (carrying the `v0.32.27` 480p 25/30 & 50/60 1 Mbps HQ presets).

### v0.32.27 — 480p 25/30fps and 480p 50/60fps 1 Mbps HQ playback presets

- **Two new quality-tuned 1 Mbps presets (`access.py`, `server.py`, `web/index.html`, `web/app.js`, `web/locales.js`)**:
  - **`sd_smooth` (`480p 50/60fps · 1 Mbps HQ`)**: Scales cleanly to `854×480`, preserves field-rate `50 / 59.94 / 60 fps` motion (capped at `60 fps`), caps video at `1000 kbps`, and encodes audio at `96 kbps` AAC.
  - **`sd_low` (`480p 25/30fps · 1 Mbps HQ`)**: Scales cleanly to `854×480`, runs at single-frame `25 / 29.97 / 30 fps` (`send_frame` for interlaced, `none` for progressive), caps video at `1000 kbps`, and encodes audio at `96 kbps` AAC.
- **Higher efficiency at 1 Mbps (supports H.264 default & H.265/HEVC)**:
  - **Intel VAAPI**: Uses `scale_vaapi=...:mode=hq`, `-bf 2` (bilingual translation still overrides to `-bf 0`), `-quality 1` when `h264` quality is `auto` (explicit global `vaapi_quality` honored), and a 3-second VBV buffer (`bufsize = bitrate_kbps * 3`).
  - **CPU (`libx264` / `libx265`)**: Uses Lanczos scaling, adaptive quantization (`-aq-mode 2` / `:aq-mode=2`), `fast` (`h264`) or `veryfast` (`h265`) when global `cpu_preset` is `auto` (explicit global preset honored), and a 3-second VBV buffer.
  - Both modes reject `Original video (copy)` and continue enforcing account limits (`max_bitrate_kbps`, `max_height`, `max_fps`, allowed codecs).
- Bumped asset query tags to `?v=sd1m-20261224` (`locales.js`, `app.js`), SW cache to `taohub-public-sd1m-20261224` (`tests/test_service_worker.cjs`), and displayed version to `v0.32.27`.

### v0.32.26 — DVB subtitle timing/canvas fixes, 1seg mode & High quality H.264 preset

- **Friend `.bat` audit**: Confirmed `-pre_buffer_queue_size` and `-sync_start_time` do not exist in TaoHub's `ffmpeg 7.1.5-taohub-arib-clear-2` or upstream FFmpeg 8.0.1 and are never passed. Real broadcast diagnostics showed DVB subtitle PES packets arriving `0.43s–0.91s` late behind video (previously bypassing interleaving on recordings), and forcing `-canvas_size 720x576` when opening packets lacked subtitles clipped/dropped `1920×1080` HD DVB subtitles below `y=576`.
- **DVB subtitle auto-canvas & recording interleaving (`server.py`, `recordings.py`)**:
  - `subtitle_canvases()` now accepts the optional ETSI EN 300 743 `0x20 0x00` PES prefix, prioritizes DDS (`0x14`) dimensions, and infers HD (`1920×1080`) vs SD (`720×576`) from PCS (`0x10`, `size >= 8`) region bounds when DDS is absent.
  - Tracks with neither DDS nor valid PCS stay `canvas: None` so `command()` omits `-canvas_size:s:N` and lets FFmpeg auto-adapt from the first subtitle packet (fixing late HD subtitle drops while keeping real no-DDS SD geometry identical).
  - Upgraded `dvb_interleave_command()` with `-thread_queue_size 512`, `-max_interleave_delta 4000000`, `-max_muxing_queue_size 4096`, and `-muxing_queue_data_threshold 16777216` (16 MB for HD broadcasts), added `-thread_queue_size 512` before piped DVB encoder inputs, and enabled seekable `-readrate 1 -ss <offset>` interleaving for DVB **recordings** (preserving `aresample=48000:async=1:first_pts=0` and direct input for non-DVB recordings).
- **1seg & High quality H.264 playback modes (`access.py`, `server.py`, `web/index.html`, `web/app.js`, `web/locales.js`)**:
  - **High quality · H.264 (`hq`)**: Locks H.264 High profile, Lanczos scaling (CPU path), minimum `16 Mbps` video target, and `256 kbps` AAC (still capped by account limits).
  - **1seg (`oneseg`)**: Ultra-low-data H.264 Main (`Level 3.1`, verified on Intel `h264_vaapi` and CPU `libx264`), `320×180`, `15 fps`, `350 kbps` video, and `64 kbps` AAC with DVB/ARIB subtitle support.
  - Both modes reject `Original video (copy)` and enforce `h264` account permission checks.
- Bumped asset query tags to `?v=dvb-presets-20261224` (`locales.js`, `app.js`), SW cache to `taohub-public-dvb-presets-20261224` (`tests/test_service_worker.cjs`), and displayed version to `v0.32.26`.

### v0.32.25 — Fix search suggestion popover closing when clicking scope pills

- **Fix detached-target click dismissal (`web/search-ui.js`)**: Stopped click propagation on scope pills (`All`, `On now`, `Upcoming`, `Channels`) and suggestion rows inside `#search-suggest`, and guarded the `document` outside-click listener with `composedPath()` and `form.contains(e.target)` so re-rendering `#search-suggest` on a scope click no longer causes the popover to disappear.
- **Sharper recording bar inside rounded suggestion rows (`web/style.css`)**: Replaced curved `border-left` on `.search-suggest-row.rec-recording` / `.rec-scheduled` with crisp `box-shadow: inset 3px 0 0` plus subtle red/green tints.
- Bumped asset query tags to `?v=suggest-fix-20261223` (`style.css`, `search-ui.js`), SW cache to `taohub-public-suggest-fix-20261223` (`tests/test_service_worker.cjs`), and displayed version to `v0.32.25`.

### v0.32.24 — Simplified / Traditional Chinese cross-script search

- **Single-source canonical folding table (`web/zh-variants.js`, `zh_search.py`)**: Derived a 2,981-entry BMP canonical folding table from the already-pinned `opencc-python-reimplemented==0.1.7` (Apache-2.0; see `licenses/OpenCC-Apache-2.0.txt` and `THIRD_PARTY.md`) covering Simplified/Traditional Chinese and HK/TW variants (such as `台/臺`, `衛/衞/卫`, `線/綫/线`, `裡/裏/里`, `鍾/鐘/钟`, `發/髮/发`, `啟/啓/启`, `強/强`, `溫/温`, `黃/黄`). Both frontend (`web/zh-variants.js`) and backend (`zh_search.py`) read the exact same table.
- **Backend search expansion (`epg.py`, `server.py`, `Dockerfile`)**: Expanded CJK characters in `GET /api/guide/search` into bounded POSIX ERE alternation groups (`zh_search.build_tvh_regex()`, preserving exact `escape_tvh_regex()` for non-CJK queries and enforcing a `40`-group / `512`-char guard rail), normalized `GuideCache.search()` keys across scripts, folded `filter_search_events()` and channel-name fallback checks (including multi-token non-channel fallback), registered authenticated `/zh-variants.js`, and added `zh_search.py` to `Dockerfile`, `Dockerfile.cpu`, and `Dockerfile.system-ffmpeg`.
- **Frontend search & highlighting (`web/search.js`, `web/index.html`, `web/sw.js`)**: Updated `normalize()` and Unicode-code-point-mapped `highlightParts()` so Search Page (`#/search`), channel filter input, and `#search-suggest` match bidirectionally across scripts while highlighting the original characters (pure DOM `<mark>` nodes, no `innerHTML`).
- **Scope boundary**: Recording creation/editing, Autorec rules, Time Record, and DVR channel pickers (`recordings.py`, `web/recordings.js`) are intentionally unchanged.
- Bumped asset query tags to `?v=zh-search-20261223` (`zh-variants.js`, `search.js`), SW cache to `taohub-public-zh-search-20261223` (`tests/test_service_worker.cjs`), displayed version to `v0.32.24`, and added cross-script tests in `tests/test_guide.py` and `tests/test_search.cjs`.

### v0.32.23 — Recording and Scheduled status indicators across Search and EPG

- **Backend DVR state & cache invalidation (`server.py`, `recordings.py`)**: Normalized Tvheadend EPG `dvrState` (`recording`, `scheduled`, `completed`, `failed`) and 32-hex `dvrUuid` in `server.event()` (omitted when absent/invalid for full backward compatibility), preserved positive `broadcast` event IDs in `recordings.management()` `entry` rows, and cleared `GUIDE_CACHE` after successful `POST /api/recordings/manage` mutations so EPG and search responses reflect recording changes immediately.
- **Authoritative live DVR matching (`web/recordings.js`)**: Added `matchEventStatus()`, `matchChannelRecording()`, `statusForEvent()`, and `statusForChannel()` on `window.TaoDvr`. Admins load DVR entries after channel init so active/scheduled badges update immediately on create/stop/cancel (overriding stale `event.dvrState`, distinguishing active live recordings from future programmes spanned by a running timer, and ignoring disabled entries); viewers and guests fall back cleanly to `event.dvrState`.
- **Distinct visual badges across Search, EPG & Watch (`web/guide-ui.js`, `web/search-ui.js`, `web/app.js`, `web/style.css`, `web/locales.js`)**: Added color-coded red pulsing `● REC` / `● Recording now` (`錄影中` / `録画中`) and emerald green `● Scheduled` / `● Scheduled to record` (`已預約錄影` / `録画予約済`) pill badges and left accent borders/tints in both **Classic** and **Hello** themes across `#guide-view` timeline cells, EPG search rows, `#watch-guide-events` sidebar daily schedule, `#programme-dialog` details, `#programmes` Now & Next, `#search-suggest` popover rows (channels, On now, Upcoming), and `#search-view` channel & programme cards.
- Bumped asset query tags to `?v=rec-badge-20261223`, SW cache to `taohub-public-rec-badge-20261223` (`tests/test_service_worker.cjs`), displayed version to `v0.32.23` (`#tao-version` and `.about-version`), and added tests in `tests/test_guide.py` and `tests/test_dvr_ui.cjs`.

### v0.32.22 — Live debounced upcoming programme preview inside top search suggestions

- **Live upcoming results in `#search-suggest` (`web/search-ui.js`)**: Typing a query with **All** or **Upcoming** selected now runs a `250ms` debounced `GET /api/guide/search` request with a 30-second bounded suggestion cache (`20` entries max), race protection, duplicate filtering against **On now** rows, and SERP cache priming so pressing Enter opens `#/search` without double-fetching.
- Displays up to `5` matching upcoming programmes directly inside the popover with amber-bordered channel badges (`.search-suggest-badge.upcoming`), `<mark>` keyword highlighting, channel & local-timezone broadcast times, and a **See all {count} upcoming programmes →** link when more exist; clicking any row opens `#programme-dialog` with **Watch**, **Record once**, and **Create Autorec…**.
- Added theme-aware `.search-suggest-badge.upcoming` / `.search-suggest-status` styles in `web/style.css`, `zh-Hant` / `ja` labels in `web/locales.js`, bumped asset query tags to `?v=gsearch-20261223c`, SW cache to `taohub-public-gsearch-20261223c` (`tests/test_service_worker.cjs`), and displayed version to `v0.32.22`.

### v0.32.21 — Fix `.global-search` CSS selector leak inside search suggestion popover

- Scoped `.global-search input` and `.global-search button` rules in `web/style.css` to direct children (`.global-search>input`, `.global-search>button`, `.global-search>button:hover`) so the topbar search button styling (`width: 54px`, orange background, `font-size: 26px`) no longer leaks onto scope pills or suggestion rows inside `#search-suggest`.
- Strengthened the `.search-suggest` border (`#3f3f3f`) in classic dark theme for clearer separation over dark backgrounds.
- Bumped stylesheet query tag to `/style.css?v=gsearch-20261223b`, SW cache to `taohub-public-gsearch-20261223b` (`tests/test_service_worker.cjs`), and displayed version to `v0.32.21` (`#tao-version` and `.about-version`).

### v0.32.20 — Fix iOS guide time input overflow and add Google-style search bar & Search Result Page

- **iOS Safari date/time input sizing fix (`web/style.css`)**: Added `-webkit-appearance: none; appearance: none; display: block; width: 100%; min-width: 0; max-width: 100%; box-sizing: border-box;` and left-aligned `::-webkit-date-and-time-value` for `time`, `date`, and `datetime-local` inputs, and converted `.guide-toolbar` at `<= 600px` into a strict two-column CSS Grid (`minmax(0, 1fr) minmax(0, 1fr)`) so `#guide-time` no longer overflows past the right border on iPhone Safari.
- **Google-style top search bar popover (`web/search.js`, `web/search-ui.js`, `web/index.html`)**: Focusing or typing in `#search` opens a floating suggestion panel with quick scope pills (**All**, **On now**, **Upcoming**, **Channels**), instant channel & live-programme matches, keyboard navigation (`ArrowDown` / `ArrowUp` / `Enter` / `Escape`), and a direct link into the Search Result Page.
- **Dedicated Search Result Page (`#/search`, `web/search-ui.js`, `web/app.js`, `web/guide-ui.js`)**: Submitting a query or opening **Search** from the menu navigates to a Google-style SERP with an inline query bar, category tabs (**All**, **On now**, **Upcoming**, **Channels**), post-entry filters (**Channel number or name**, **Channel tag**, **Broadcast time** presets including **Custom time…** date/from/to range, and **Favourites only**), safe `<mark>` keyword highlighting (pure DOM, no `innerHTML`), pagination, **Watch live**, **Show in guide**, **Channel schedule**, and administrator-only direct recording actions (**Instant record**, **Record once**, **Create Autorec…**).
- **Time-bounded search backend (`epg.py`, `server.py`)**: Added `guide_search_params()` and optional `from`/`to` epoch bounds in `GET /api/guide/search` (allowing filter-only searches by channel or time window, rejecting invalid ranges with `400`, keeping ACL/revision re-checks and cache isolation), and registered `/search.js` and `/search-ui.js` under authenticated static routes.
- Added `zh-Hant` / `ja` labels in `web/locales.js`, bumped asset query tags to `?v=gsearch-20261223`, SW cache to `taohub-public-gsearch-20261223` (`tests/test_service_worker.cjs`), displayed version to `v0.32.20`, and added `tests/test_search.cjs` + new `/api/guide/search` and script auth tests in `tests/test_guide.py`.

### v0.32.19 — Mobile responsive layout fixes for topbar, EPG toolbar, recordings heading, and inline pickers

- **Topbar mobile overflow & wrapping fix (`web/style.css`)**: Tightened mobile `.topbar` padding/gaps, bounded `#open-timezone-top` and `.language-control select` widths across `<= 760px`, `<= 599px`, and `<= 400px` breakpoints (hiding `#open-timezone-top` on `<= 359px` and inside `data-remote-open`, where timezone remains accessible from the menu drawer), so admin controls (`#account-button`, `#open-settings`) stay cleanly on the first row with zero wrapping or clipping.
- **EPG toolbar & recordings heading responsiveness (`web/style.css`)**: Restored mobile wrapping precedence for `.guide-toolbar .guide-scope-label` at `<= 600px` (`min-width: 0; flex: 1 0 40%`), stacked `#recordings-view .browse-heading` vertically with flexible action buttons, stacked `.dvr-panel-toolbar` fields full width, and bumped mobile search inputs to `16px` to prevent iOS Safari focus auto-zoom.
- **Scrollable `#timezone-dialog` & inline mobile pickers (`web/style.css`)**: Changed `#timezone-dialog` from `overflow: visible` to `overflow: auto` and switched `.dvr-channel-menu` inside `#timezone-dialog` (and globally at `<= 600px`) to `position: static` with bounded scroll height so dropdowns never clip off short mobile viewports. Removed a duplicate `html[data-theme=hello] .epg-search-badge.on-air` rule.
- Bumped stylesheet query tag to `/style.css?v=mobile-layout-20261222`, SW cache to `taohub-public-mobile-layout-20261222` (`tests/test_service_worker.cjs`), and displayed version to `v0.32.19` in both `#tao-version` and `.about-version`.

### v0.32.18 — Linux IANA timezone switcher, admin default, and timezone-aware recordings/rules

- **Linux IANA timezone engine (`timezone_settings.py`, `web/timezone.js`)**: Uses standard-library Python `zoneinfo` and browser `Intl.DateTimeFormat` with automatic Daylight Saving Time (DST) offsets and a 60-second bucket cache for `list_timezones()`. Preserves BML Tokyo time, MHEG-5 Hong Kong time, UTC epochs, and `tao-gags.js` unchanged.
- **Timezone switcher & admin defaults (`GET /api/timezone`, `POST /api/timezone`, `POST /api/timezone/defaults`)**: Added a compact topbar badge (`#open-timezone-top`), sidebar menu entry (`#open-timezone`), and searchable `#timezone-dialog` picker. Signed-in accounts sync their timezone across devices; guests store it in this browser. Administrators can configure both the **Default display timezone** and the **Tvheadend server timezone (for Autorec / Time Record)** with revision conflict checks (`409`).
- **Live timezone-aware UI**: Updated `web/app.js`, `web/guide.js`, `web/guide-ui.js` (including 23h/25h DST calendar day support in `epg.py`), and `web/recordings.js` to format clocks, guides, recordings, and DVR schedules in the active timezone and refresh live without stopping playback.
- **Per-recording & per-rule timezone selection**: Added a searchable **Timezone** field in Recording, Autorec, and Time Record modals (`web/recordings.js`). One-time recordings submit `timezone`, `start_local`, and `stop_local` for authoritative Linux `zoneinfo` DST conversion; Autorec and Time Record rules convert clock times and weekdays automatically between the chosen timezone and the configured Tvheadend server timezone with live preview.
- Added `timezone_settings.py` to `Dockerfile`, `Dockerfile.cpu`, and `Dockerfile.system-ffmpeg`; added `zh-Hant` / `ja` labels in `web/locales.js`; bumped SW cache to `taohub-public-tz-20261221`, asset tags to `?v=tz-20261221`, and displayed version to `v0.32.18`.

### v0.32.17 — Full-schedule EPG programme search and 13 new 1920×1080 backgrounds

- **Full-schedule EPG programme search (`GET /api/guide/search`)**: Added a search scope selector in the Programme guide toolbar defaulting to **All upcoming programmes** (with **This time window** preserved as an option). Searches all upcoming EPG entries across future days (`stop > now`) with bounded caching, regex-escaping (`escape_tvh_regex`), smart multi-token channel+title fallback (`filter_search_events`), strict post-read ACL and connection-revision re-checks, chronological list results with tag/favourites filtering, **Show in timeline** jump button (for events within the 7-day timeline), and existing programme detail / **Watch** / **Record once** / **Create Autorec…** actions.
- **Background library expansion (`146.jpg`–`158.jpg`, total `158`)**: Added 13 user-supplied owned photographs cropped individually to 16:9 and exported with Lanczos resize to `1920×1080` progressive RGB JPEG without EXIF/GPS metadata. Updated `web/backgrounds.js`, `web/backgrounds/photo-import.json`, `web/backgrounds/README.md`, and `photo-build/README.md`.
- Added `zh-Hant` / `ja` translations in `web/locales.js`, responsive theme-aware styles in `web/style.css`, bumped SW cache to `taohub-public-epg-search-20261221`, asset query tags to `?v=epg-search-20261221`, and displayed version to `v0.32.17`.

### v0.32.16 — Fix searchable DVR channel dropdown CSS layout and scroll clipping

- **Fixed vertical option squishing**: Changed `.dvr-channel-options` in `web/style.css` from Flexbox (`display: flex; flex-direction: column`) to `display: block; overflow-y: auto; overflow-x: hidden` and gave `.dvr-channel-option` `display: block; min-height: 34px; line-height: 1.4; padding: 8px 10px` so long channel lists scroll cleanly instead of compressing option rows.
- **Fixed search box sizing & focus ring**: Raised selector specificity to `dialog .dvr-channel-search:not([type=checkbox])` so `dialog input:not([type=checkbox])` no longer overrides its padding/font size, and tightened `outline-offset` inside `.dvr-channel-menu`.
- **Aligned field label spacing**: Added `.dvr-form>.dvr-field{margin:14px 0 6px;min-width:0}` and `.dvr-form>.dvr-field>label{margin:0;font-size:12px}` so the `Channel` label lines up with sibling fields.
- Bumped stylesheet query tag to `/style.css?v=dvr-search-20261219b`, SW cache to `taohub-public-dvr-search-20261219b`, and displayed version to `v0.32.16`.

### v0.32.15 — Searchable channel selector (number or name) in recording forms

- **Searchable channel dropdown in recording modals**: Upgraded the channel selector inside **Recording settings**, **Autorec settings**, and **Time Record settings** (`web/recordings.js`) with a custom searchable picker backed by the hidden `#dvr-channel` `<select>`. Supports searching by channel number (including leading-zero stripping and full-width digit normalization via `NFKC`), channel name, multi-token queries, exact/prefix ranking, `All channels` in Autorec, keyboard navigation (`ArrowDown` / `ArrowUp` / `Enter` / `Escape`), and safe plain-text rendering.
- **TVH source switch reload fix**: Fixed `openAddModal()` comparing `active()` against itself after updating `source`, so switching Tvheadend servers now reloads the channel list and DVR state before opening the recording modal.
- Added `zh-Hant` / `ja` labels for `"Search by channel number or name"` in `web/locales.js`, added responsive theme-aware styles in `web/style.css`, bumped SW cache to `taohub-public-dvr-search-20261219`, asset query strings to `?v=dvr-search-20261219`, and displayed version to `v0.32.15`.

### v0.32.14 — Original TS default and instant standby VLC launch (no transcode wait)

- **Original TS default for Open in VLC**: Changed the **Open in VLC** stream format selector default in Playback settings (`#vlc-stream-mode`) and the VLC dialog (`#vlc-dialog-mode`) from transcoded HLS to **Original TS · No transcoding (all tracks · default)** (`ts`), while keeping **Transcoded HLS** (`hls`) selectable. Restricted accounts stay on transcoded HLS automatically.
- **Instant standby passthrough session (`POST /api/vlc-session`)**: When Original TS mode is active for live TV or a recording, TaoHub now opens a lightweight `PassthroughSession` via `POST /api/vlc-session` (enforcing login, `raw_ts_principal_allowed`, channel/recording ACL, settings revision, and concurrency limits with zero `ffprobe` or FFmpeg startup), making **Open in VLC** clickable immediately without waiting for transcoding or probing.
- **Seamless browser adoption**: If the user keeps watching in TaoHub instead of launching VLC, `POST /api/play` and `POST /api/recordings/play` accept `replace` to atomically swap the unclaimed standby session for browser transcoding, or return `passthrough: true` cleanly if VLC already claimed the raw stream.
- Updated trilingual `en` / `zh-Hant` / `ja` labels in `web/locales.js`, bumped asset query tags to `?v=vlc-ts-20261217b`, service worker cache to `taohub-public-vlc-ts-20261217b`, and displayed version to `v0.32.14`.

### v0.32.13 — Direct original TS / stream passthrough for Open in VLC (live TV & recordings)

- Added an **Open in VLC** stream format selector (`#vlc-stream-mode` in Playback settings, plus an in-dialog `#vlc-dialog-mode` selector synced per device in `localStorage` under `taohub-vlc-stream-mode`): **Transcoded HLS (default)** keeps the existing HLS export, while **Original TS · No transcoding (all tracks)** switches VLC handoff to direct session-scoped passthrough (`/ts/<session_id>/<media_token>/stream.ts`).
- When **Original TS** is active for an unrestricted live TV or recording session, `/api/play` and `/api/recordings/play` expose `external.raw_url` immediately so VLC can launch before HLS segments finish building; opening the `/ts/.../stream.ts` stream calls `enter_passthrough()` to stop FFmpeg transcoding/interleaving immediately and relays either Tvheadend's `/stream/channel/<id>?profile=pass` (all video, audio, subtitle and data tracks untouched) or `/dvrfile/<recording_id>` with HTTP `Range` (`206`) seeking support.
- Preserved security boundaries: `raw_ts_principal_allowed()` restricts passthrough to unrestricted principals (`role == 'admin'` with named username, or `max_bitrate_kbps >= 40000`, `max_height >= 2160`, `max_fps >= 60`, `h264`+`h265`), restricted viewers automatically fall back to transcoded HLS, `tvh_profiles.py` rewrites and isolates `/tvh/<profile>/ts/...` routes, logs redact `/ts/` tokens, and all three desktop VLC launcher scripts accept both HLS and `.ts` URLs (re-run desktop setup once if updating from an older launcher).

### v0.32.12 — Bounded DVB subtitle probing for recordings and live instant/program recording

- Fixed a recording playback startup timeout (`Recording subtitle detection timed out.`) on large DVB recordings that do not contain subtitle packets in the opening seconds: `dvb_subtitle_canvases()` in `recordings.py` now reads a bounded 6 MB HTTP byte range (`Range: bytes=0-6291455`) via `SourceBridge` piped to `ffprobe -i pipe:0` and falls back cleanly to `(720, 576)` if probing times out, errors, or yields empty packets.
- Added live playback recording controls in `#watch-view` (`● Instant record (Nm)` / `■ Stop recording` and `● Record program`) plus Now & Next EPG row triggers (`● Record program` / `Record once`) for signed-in administrators, preventing duplicate timer creation when a channel is already actively recording.
- Added server-wide **Recording settings** (`GET` / `POST /api/recordings/settings`, persisted in `dvr-settings.json` with revision conflict checking and shared across runtime profiles via `tvh_profiles.py`) allowing signed-in administrators to configure **Default instant record time** (default `30` minutes, valid range `1`–`1440`).

### v0.32.11 — Tvheadend-style tabbed Recordings page and API hardening

- **Tvheadend-style tabs under Recordings**: Signed-in administrators see six tabs inside the main **Recordings** page — **Finished Recordings** (default first view with playback, download, pagination, and inline file/entry delete), **Upcoming / Current Recordings**, **Autorec**, **Time Record**, **Failed Recordings**, and **Removed Recordings** — styled in TaoHub's Classic and Hello layouts. The modal dialog is used solely for Add/Edit forms and EPG **Record once** / **Create Autorec…** editors.
- **Guest and viewer clarity**: Viewers retain read-only Finished Recordings playback and download. Unauthenticated LAN guests also see a subtle sign-in notice explaining that administrator sign-in unlocks schedule, rule, and deletion management; backend enforcement remains restricted to signed-in administrators.
- **API & TVH classification hardening**: Frontend fetch helpers read text before JSON parsing and handle HTTP 401/HTML/non-JSON responses without raw `JSON.parse` crashes. `recordings.py` safely coerces malformed/null numeric fields, maps TVH `completedError`/`completedWarning` and `File missing`/`fileremoved` entries into `failed` vs `removed` categories, and translates upstream 401/403 DVR responses cleanly.

### v0.32.10 — Tvheadend recording management

Signed-in administrators can open **Recordings → Manage recordings** on the selected
TVH server. Search/filter/paginate entries, add or edit upcoming recordings, enable
or disable schedules/rules, stop a running recording, and delete entries, files,
Autorec or Time Record rules. Destructive actions ask for confirmation. Canceling
an upcoming entry differs from deleting a finished entry and its file; deleting
only its file leaves the removed-recording log as supported by TVH.

Recording Profile and channel are selectable. Autorec supports an editable title
expression, optional all-channel matching, weekdays, start-time window, duration
limits, duplicate handling, priority, counts and padding. Time Record uses server
local clock times, weekdays and overnight intervals. Single recordings use the
viewer's local datetime and preserve EPG seconds. From EPG details, **Record once**
opens a one-off form; **Create Autorec…** opens the Autorec editor with an escaped
exact-title pattern before anything is created.

Management requires a named administrator plus existing TVH recording permissions;
viewers and network guests retain playback/download access only. Source/profile
selection, channel ACL, bounded responses, revision conflicts and account-change
checks apply. Recording files and schedules remain on TVH. Native TV clients do
not gain a separate native DVR editor in this update. See VALIDATION.md for scope.

### v0.32.9 — recording playback and optional Retro CRT player

Recording playback now uses the seekable file’s measured duration when available,
rather than stale DVR schedule metadata. The recording timeline and seek bounds
follow that duration; Hls.js starts a newly prepared recording stream at its first
segment and retains normal-speed playback. Recording-only audio gap correction
from v0.32.8 remains enabled. Damaged bytes in existing recordings cannot be repaired
by transcoding. See VALIDATION.md for source-relay investigation and playback checks.

Appearance now offers an independent **Retro CRT player** option alongside either
site layout. It starts off and is saved on this device. Green channel numbers are
shown on channel changes or interaction; channel names and current program / recording
titles are optional. Adjust OSD color, size, corner, display duration, rounded TV
frame and scanline strength, or reset everything. Volume changes show a retro meter.
These are CSS/DOM effects: no extra server transcoding, video cropping or artificial
stereo labels. Page full screen includes them; native video full screen and VLC do not.

### v0.32.8 — shared bilingual captions and recording audio pitch

ARIB and ATSC bilingual captions now share translation font, size, dark background,
position and reset controls. Original-only ATSC captions retain their broadcast
layout and Closed Caption settings. The translation choice is **Bilingual**;
source language is detected from the selected subtitle track (ARIB: Japanese,
ATSC CC: English), with the saved translation target retained.

Recording playback fills/trims audio timestamp gaps instead of stretching samples,
so clock correction does not bend the pitch. This does not repair damaged source
video/audio. The TVH-served original recording sample already contains H.264 and
MP2 decode errors, reproduced before transcoding with two independent FFmpeg builds.
See VALIDATION.md for the tested scope and remaining playback checks.

### v0.32.7 — optional Tailscale HTTPS / PWA entry

Standard and Synology source installers detect an existing connected Tailscale
installation and enabled HTTPS certificate capability. They prepare a private
Serve entry alongside HTTP, preserving other services. A separate loopback
listener retains actual client IP and secure-cookie boundaries. The sidebar and
sign-in page offer Tailscale HTTPS · PWA; HTTP remains available, with no forced
redirect. Missing prerequisites leave HTTP working and print the required step.
Language selectors now say Default Language (預設語言 / 既定の言語).
See [TAILSCALE-HTTPS.md](TAILSCALE-HTTPS.md) for prerequisites and rollback.
Physical mobile PWA installation needs device verification.
For the separate direct public Caddy/DNS-01 host deployment, see
[PUBLIC-HTTPS.md](PUBLIC-HTTPS.md).

# TaoHub v0.32.6 · 多語言介面及可選 AVS+ 解碼

### v0.32.6 — open the current HLS stream in VLC

The player now has **Open in VLC** (HLS Playback). iOS uses VLC's x-callback
stream action; Android browsers use an explicit VLC Intent. Windows/macOS/Linux
use the downloadable per-user desktop launcher, installed once on the viewing
computer, or reuse a pre-registered EPGStation cvlc handler through the desktop
launcher selector. Playlist download and copy-link fallbacks are included. See
[EXTERNAL-PLAYER.md](EXTERNAL-PLAYER.md) for setup and platform limitations.

Handoff pauses/detaches the web player without creating or stopping a server
session. VLC's HLS requests keep that same session active even after the page is
closed. Stop, reconnect/channel change, sleep timer and permission revocation
still apply. Recording resume in TaoHub uses its last web position, not VLC's
independent playhead. Android/TV client0.5.1 adds the native remote menu and
narrow same-origin VLC Intent handling. Local tests are not physical-OS launch
verification. Deployed to the three authorized8787 instances on2026-12-04; see HANDOFF for
backup/post-check results. Physical-OS VLC launch still needs confirmation.

### v0.32.5 — live DVB subtitle packet ordering

Live playback with DVB subtitles now stream-copies video/audio/subtitle packets
through bounded interleaving before decoding. This prevents late subtitle PES
from being drawn after their intended timestamps by FFmpeg sub2video. The existing
GPU compositor remains enabled; no fixed caption/audio offset is applied. Data
broadcast receives the original stream. ARIB/ATSC, audio-only and seekable
recording inputs keep their existing paths. Startup may need additional buffering.
Status reports subtitle_clock=interleaved; TAOHUB_DVB_INTERLEAVE=0 opts out.

### v0.32.4 — probed Intel DVB subtitle composition

With Intel Bob and a compatible driver, DVB bitmap subtitles are now resized and
composited on VAAPI while the main video remains on the GPU. Only the subtitle
surface is uploaded. The server first checks opaque/half-transparent/clear/redraw
pixels and scaling with a bounded synthetic probe; an unsupported driver keeps
the existing CPU composition path. ARIB bitmaps and other processing modes retain
their previous pipelines. Source caption timestamps, placement and clear behaviour
are preserved. Status output reports subtitle_compositor for DVB playback.
Set TAOHUB_DVB_GPU_OVERLAY=0 only to force the old fallback path. No new codec,
provider call, subtitle preference or account limit is introduced.

### v0.32.3 — matching Japanese subtitle background

Japanese originals and translated rows in the bilingual ARIB text renderer now
share the same dark background opacity setting and relative text padding.
The settings preview and native WebVTT class styling match both rows; changing
opacity also updates originals while a translation is late/unavailable.
Caption timing, line order, fonts, translation provider/key and original bitmap
broadcast rendering remain unchanged. OS fullscreen may override cue styling.

### v0.32.2 — Qwen-MT China subtitle translation

Subtitle translation adds Qwen-MT · China (Beijing), using a China DashScope
API key instead of an Alibaba AccessKey ID/Secret. The model defaults to
qwen-mt-flash; qwen-mt-plus / qwen-mt-lite can also be entered. The default
endpoint is https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions;
official https://<workspace>.cn-beijing.maas.aliyuncs.com/compatible-mode/v1
endpoints are accepted too. Other hosts/regions and redirects are refused.
Enter credentials in the administrator UI, enable, save and reconnect playback.
Saving/preview never calls the provider. Existing TranslateGeneral remains.
Provider or workspace changes require a newly entered key; blank retains a
saved key only for the same service and normalized endpoint. Japanese ARIB /
English ATSC captions use one user message with translation_options to Chinese;
The three targets are Simplified Chinese, Traditional Chinese and Cantonese
(Traditional script). Cantonese uses native target_lang=Cantonese, not a dialect
rewrite of Mandarin. Local OpenCC normalizes simplified/traditional characters. Caption deadlines,
original fallback, source permissions, cache/budget and appearance controls remain.
No ASR, automatic retries, cross-provider failover or paid probe is introduced.
See the [official API](https://help.aliyun.com/zh/model-studio/qwen-mt-api).

### Source installation package — Ubuntu and Synology DSM

The v0.32.1 source archive includes `install.sh` (Ubuntu22.04+) and
`install-synology.sh` (DSM with Container Manager / Docker already installed).
After extracting, Synology users can run:

```bash
sudo bash install-synology.sh --intel --avs-plus
```

Use `--cpu` on an ARM64 NAS or a machine without an exposed Intel render device.
Optional `--port 8788 --project taohub-second` creates a separate new instance;
`--check` performs read-only checks. The Synology installer uses the local Docker
daemon and Compose plugin or docker-compose; it does not install host packages
or require host Python. Initial source compilation downloads dependencies and
can take substantial CPU/RAM/time. An already loaded compatible image can be
selected with `--image NAME` to skip compilation. No prebuilt image is included.
Existing projects/configurations or occupied ports are refused; upgrading an
existing installation requires retaining its own Compose overlays and data.
Named volume `<project>_taohub-data` stores persistent settings. Create an admin
before public access. AVS+ does not imply AVS2/AVS3/DRA support; experimental NAS
AVS2 source remains a separate media overlay. Physical first-build verification
is separate from the mock/preflight tests recorded in VALIDATION.md.


### v0.32.1 — sidebar TVH selection and display names

Open the side menu to switch TVH servers. Administrators can use Rename server
there to save a shared display name, including for Default TVH. Renaming keeps
connection credentials, source IDs, permissions and current playback unchanged.
Names appear in every user's selector on its next metadata refresh. The header
no longer contains TVH controls; long names fit the mobile drawer.


### v0.32.0 — independent TVH sources, caption positioning and live EPG

The header TVH selector shows one server at a time. Administrators can add up to
8 servers and assign each account / guests their permitted servers. Selection
is independent per tab/device; switching stops only that player's session.
The original connection remains Default TVH, without rewriting existing data.
With authentication disabled, open clients use the guest source grants.
Credentials stay on the server. Source ACLs also protect media, recordings,
logos, captions and data broadcast; global/account stream limits are shared.
The Android 0.5.0 native laboratory remains limited to the original source.

Subtitle translation settings add a 65% dark background by default, opacity,
horizontal / vertical position and an immediately saved Reset position button
(50% horizontal, 5% above the bottom). These affect bilingual ARIB presentation;
original bitmap subtitles keep broadcast geometry. Native fullscreen may apply
OS caption rules. EPG refreshes every 15 seconds and at programme boundaries /
page focus; it can only show the current information supplied by Tvheadend.


### v0.31.2 — ARIB translation appearance and single caption renderer

Subtitle translation offers a shared translated-font choice and 50–200% size
with preview. Desktop ARIB bilingual captions use the same sized DOM renderer
as inline mobile playback; HLS native rendering is disabled for this text path.
Original and Chinese rows wrap in independent flow blocks without overlapping.
Original bitmap ARIB / DVB presentation and caption deadlines remain unchanged.
Font/size changes update active ARIB captions; translation-service changes still
require reconnecting. Native video fullscreen may apply OS caption preferences.

### Android TV client 0.5.0 — opt-in native live experiment

An explicit two-minute TV test can relay one MPEG-2/AAC service to Android's
MediaExtractor/MediaCodec while ARIB and BML decode locally. It requires the
new backend, TAOHUB_NATIVE_TEST=1 and a signed-in administrator;
normal playback and account limits are unchanged. The experimental BML receiver
is offline and memory-only. Sony live playback / deinterlacing / synchronization
are not yet verified. See [client instructions](android-client/README.md).

### Android TV client 0.4.0 — offline decoder experiment

An optional On-device decoder test locally demuxes a synthetic TS, reconstructs
and renders its BML page, and decodes/renders/clears ARIB Japanese captions.
It also lists Android's available decoder names/hardware flags. No live decoding
path or server is changed; DVB/MHEG remain on their original paths. Physical-TV
results are still required. See android-client/decoder-lab/README.md.

### Android TV client 0.3.1 — channel tags

TV Tags filters Live/Favourites by the existing channel tags, with All tags
and Untagged choices. Hardware channel stepping respects the selected tag.
This client-only update retains the existing media pipeline and server settings.

### Android TV client 0.3.0 — native TV interface

The independent TV edition now has native Android channel/favourite/recording
lists, search, sign-in, playback controls and settings, replacing the 0.2.0
web-toolbar navigation. The existing protected video/caption/data runtime is
retained as its full-screen renderer. The ordinary phone/browser UI is unchanged.
No server deployment is needed. See [Android client instructions](android-client/README.md)
for sideloading, Data remote mode, build details and device-testing limitations.

### Sleep timer — source update

A Sleep timer button beside Stop playback opens a default-off countdown.
Choose 1–1440 whole minutes (initially 30), save the preferred duration on this
device, then explicitly start the timer. Saving does not enable it. The button
shows the remaining time; cancellation and manual Stop disable the countdown.
Channel changes, playback-setting changes and automatic reconnects carry the
remaining time, rather than starting the full duration again. Reload/sign-out
does not automatically enable a new timer.

TV, radio/audio-only and recording sessions use the existing stop/cleanup
path. An owner-checked server deadline also releases the session if browser
timers are throttled in the background. A suspended server or network failure
can still delay the browser's visible update. No server/account preferences
or media transcoding defaults are changed. Deployment and release-package
status are recorded in HANDOFF.md; older archives are not silently rewritten.

### v0.31.1 — automatic live-stream reconnection

Live playback now reconnects automatically after a fatal HLS/native playback
error, an unexpected live-stream end, a failed session heartbeat, or a stalled
playhead. It is enabled by default with a 15-second threshold; Playback settings
offers 10, 15, 30, 60 or 120 seconds and an off switch. This preference is
saved on the current device. Manual pause, hidden-page stall sampling, initial
startup failure and completed recordings keep their existing behaviour.

Recovery reopens the selected live channel through the normal authenticated
play path, so account limits, ACLs, transcoding defaults and session cleanup
still apply. It does not retry a stale channel generation or a recording.

### v0.31.0 — optional compact television theme

Menu → Appearance switches between the existing TaoHub layout and a compact
layout inspired by Hello TV's left channel list and wide player. The choice is
saved in this browser and applies without restarting playback. Desktop watch
pages keep the same live, guide, data remote and recording controls; narrow
screens keep the player above the channel list. No stream, account, font,
subtitle or data-broadcast setting changes. The reference appearance is a
layout inspiration only; no Hello TV assets or code are included.

### v0.30.9 — Chrome live-playback engine compatibility

Chrome and other MSE browsers now prefer Hls.js even when canPlayType reports
native HLS support. This keeps the existing live-sync, 20-second target buffer
and 30-second back-buffer settings active. Safari and iOS WebKit retain native
HLS for fullscreen and caption compatibility; native-only browsers retain their
fallback. No encoder, codec, account limit, stream token or media dependency changes.

The old native-first choice can select an incompatible Chrome native pipeline.
An isolated same-stream comparison produces a native demuxer error while Hls.js
plays normally. This establishes an engine-compatibility fault; the user's exact
10–15-minute rewind still requires verification in their Chrome version.
See VALIDATION.md for the measured long-play results and remaining limits.

### v0.30.8 — reliable sign-in and enforced site fonts

A malformed JSON cookie from another application on the same host could make
Python's general cookie parser ignore the login token. TaoHub now reads only its
bounded token format and separates new cookie names by port and HTTP/HTTPS.
Existing valid legacy tokens remain accepted; logout revokes both tokens and
prevents fallback. Proxy trust, session expiry and guest permissions are unchanged.
The login form confirms the new identity before returning to the home page.

Administrators can select “Apply to every user, including guests” in Site
defaults. The saved site profile then takes precedence over account and device
preferences without deleting them; disabling enforcement restores those choices.
Open pages check policy on focus and every 30 seconds. Personal data stays private.
Language tagging, subtitle settings, brand and broadcast typography remain as before.
Fresh installs still start with system fonts until the administrator saves a profile.

### v0.30.7 — English fonts and clear installed-font names

English / Latin now offers Arial and Times New Roman (installed on the visitor's
device), with bundled Liberation Sans / Serif fallbacks. Choose Liberation
explicitly to use the same bundled font across devices. All regular, bold,
italic and bold-italic styles are included under OFL; no Arial, Times New Roman
or proprietary macOS binary is distributed. These choices are Latin-only.

Installed-font options name PingFang TC, Hiragino Sans, Helvetica Neue and the
corresponding Linux fonts for each language. Installing a font on the TaoHub
server alone does not install it in visitors' browsers.

Save to Site defaults as administrator for other users of the same TaoHub
instance to inherit it; personal account or guest-device overrides remain in
force until changed to Follow site defaults. Global settings do not propagate
to a different host or port. No existing choices are reset by this update.

### v0.30.6 — interface typography and explicit sign-in priority

Menu → Interface fonts offers site defaults (administrator), signed-in account
overrides shared across devices, and local guest overrides. Choose one font for
all text or separate Chinese / Han, Japanese and English / Latin faces. Noto TC,
Noto JP and LXGW WenKai are bundled with OFL notices; macOS / Linux choices use
installed fonts with fallbacks. Language-tagged Japanese, including kanji, uses
the Japanese face. Untagged text follows the interface language. Existing brand,
closed-caption settings and BML / MHEG font layout remain independent.

Defaults remain the existing system typography until explicitly changed.
Defaults and account choices are independent for each TaoHub instance.
Selected font files are served with versioned immutable caching; no font CDN
is contacted, and scripts / CSS / APIs remain no-store.
Revision checks prevent stale edits; reads do not create preference files.
A valid explicit sign-in cookie now outranks browser-cached Basic credentials,
including inside trusted networks. Explicit account switching still validates
new credentials; anonymous trusted-network users retain guest permissions.

### v0.30.5 — complete BML resource loading

Online data pages can request multiple images, scripts and binary tables at
once. The old frame sent them concurrently while the parent accepted one;
additional requests were silently dropped and a missing table could stop page
initialization, leaving a white or partly drawn page. A bounded FIFO now sends
one request at a time and completes every accepted request. Disabling networking
cancels queued work; malformed replies and failed downloads release the queue.

Public broadcaster resources can be reused in web-bml's in-frame memory cache.
The application's HTTP responses remain no-store; nothing is added to browser
storage or a shared server cache. Queue capacity is 64; the existing 128-request,
8 MiB receiver budget, backend rate limit, ownership/ACL/generation, policy and
private-address protections remain. No dependency or media binary changed.

A real NHK ONE page reproduced the missing-table initialization error with the
old bridge; the same page renders its text, images and navigation with the fix.
No NHK account was created or linked. The user's exact original click path was
not yet confirmed, so this does not establish that every possible white-screen
cause has been eliminated.

### v0.30.4 — NHK and commercial broadcaster networking

Always Allow now includes compatibility for NHK's legacy empty connectivity
probe. Only an HTTP POST to `http://beacon.nhk.jp/`, without a query, containing
exactly `Denbun=`, with upstream HTTP 470 and the exact one-byte response `1`,
is presented to BML as HTTP 200. The response body remains unchanged, and the API
retains `upstream_status: 470` and `compatibility: nhk-empty-beacon` for diagnosis.
All other requests and HTTP errors retain their actual status. This does not
mark votes or receiver-data submissions as successful.

The comparison was KonomiTV 0.14.1: its NHK page visibly reported connected on the
user's non-Japanese exit. The public KonomiTV proxy wraps upstream bytes in a
StreamingResponse without forwarding the upstream HTTP status; TaoHub adopts
only the specific observed empty-probe case, rather than changing all responses.
Ownership, ACL, generation/revocation, DNS pinning, private-address restrictions,
limits and TLS certificate verification remain in place. This connection check
does not establish that every subsequent online or Hybridcast service works.

ARIB `confirmIPNetwork` TCP mode is now available through the same controlled
bridge (public TCP/80 only, 100–5000 ms). This supports TV Asahi's actual
`d.tv-asahi.co.jp` / type 0 / 3000 ms check. ICMP is not simulated. The frame was
rebuilt with the existing lockfile; decoder, dependencies and license output
remain unchanged.

For DNS environments that return only proxy fake addresses in `198.18.0.0/15`,
public broadcaster hostnames are resolved through Cloudflare HTTPS DNS, pinned
to 1.1.1.1 with verified `cloudflare-dns.com` TLS. The result still passes all
public-address restrictions. Direct special IPs, mixed public/private results,
private DNS results, redirects and invalid certificates remain blocked. This
fallback sends only the requested hostname, without application credentials or
receiver details, and does not change the host's system DNS.

Read-only tests cover NHK, NTV, TV Asahi, TBS, TV Tokyo and Fuji: bounded original
carousel decoding and their public online BML entry pages (HTTP 200). All three
runtime candidates also pass the actual NHK empty probe and Asahi TCP check.
Prize entries, voting, account login and every Hybridcast service are outside
this validation; third-party service availability can still vary.

### v0.30.3 — photo text follows controls; saved Always Allow

- Loading, buffering, failed playback and radio photo text all align to the lower
  left. While playback controls are visible, the text clears the buttons; when
  controls hide, it moves down to the player's lower edge. The existing control
  visibility state also drives the text in mobile and rotated page fullscreen.
- **Data broadcast settings → Always Allow · No confirmation prompts** is a
  saved administrator setting shared across accounts/devices. Selecting it also
  enables broadcaster networking. Public HTTP(S) reads and submissions then work
  without an origin list or per-submission confirmation, including HTTP beacon
  endpoints. Turning networking off also turns this option off in the editor.
- With Always Allow off, the exact-origin lists and one-use submission approvals
  remain. Existing saved settings default to off without rewriting their file.
  Playback ownership/ACL/generation, private-address rejection, DNS pinning,
  request limits and the sandbox remain active in both modes.

### v0.30.2 — audio-only TV, continuous CC backgrounds and 30-second photos

- **Video codec → Audio only · AAC** plays the selected TV channel or recording
  without an output video stream. The bitrate field becomes **Audio bitrate**:
  32/48/64/96/128/160/192/256 kbps. Video encoding, deinterlacing, subtitles and
  data broadcast are inactive in this mode; account/channel/session limits remain.
  This reduces video processing and traffic delivered to your device. The server
  still receives the original upstream Tvheadend transport.
- Radio/photo playback now shows **廣播電台** and **堂主陪你聽多陣** at the lower
  left, above the controls, without displaying the station name over the photo.
- A failed or stopped player retains its photo. Whenever the photo layer is
  visible, it changes to a different random photo every **30 seconds**, using the
  existing two-second crossfade. Video playback hides it and stops that timer.
- ATSC CEA-608/708 internal word-space cells share the caption background.
  Menu → **Closed captions → Background opacity (%)** now provides a 0–100 slider:
  0 is transparent, 100 is solid. New installations default to solid black;
  existing saved appearance settings remain. Native fullscreen may use device
  caption preferences. ARIB/DVB timing/layout and caption expiry are unchanged.

Release packages retain the familiar harbour-tv/ layout and install.sh. See the
included INSTALL.txt for a one-line new-host install. Source installation requires
network access and a first Docker/media build; it is not an offline container image.


### 2026-11-05: quiet photo player and expanded photo collection

Loading and radio overlays now use compact text in the bottom-right corner above
the playback controls. Decorative ghosts are removed from the player; the radio
message is exactly **堂主陪你聽多陣**, below the station name. Buffering uses a
single status overlay, so radio text does not overlap it. Other optional app
illustrations are unchanged.

The user supplied Photo.zip with 138 additional photographs. After reviewing all
originals and crops, they are exported as 8.jpg–145.jpg; original 1.jpg–7.jpg remain.
Each crop uses selected framing to preserve the photographic subject, horizon and
leading lines. All exports are 1920×1080 with no original EXIF/GPS. Reproducible
crop positions are in photo-build/crops.json. Loading randomly chooses from all
145 photos; radio still changes every 120 seconds with a two-second crossfade.



### 2026-11-05: saved sign-in, account BML data and photo backgrounds

- The sign-in checkbox saves a revocable 30-day session. Reopening TaoHub signs in
  automatically; passwords are never written to localStorage. Sign out revokes it,
  account access changes revoke saved sessions, and passwords/disabled accounts
  are checked on every request. 8788 uses a separate cookie from 8787.
- Japanese postcode/region now save per signed-in account on this instance.
  Previous shared settings are the initial fallback; old device location can be
  explicitly copied using **Use previous location from this device**, then saved.
  Broadcaster network permissions remain administrator-only and server-wide.
- Supported BML NVRAM cells save on the server per account, upstream and channel.
  Reopening d Data on another device restores the last saved cells. Anonymous
  receivers remain memory-only. Existing unsaved in-memory broadcast data cannot
  be recovered after its original receiver closed. BML sandbox, quotas, current
  playback owner/ACL/generation checks and offline defaults remain in force.
- Seven user-owned photographs are cropped to 1920×1080 as `backgrounds/1.jpg`
  through `7.jpg`, in original archive order. Loading chooses a random image;
  radio changes to a different random image every 120 seconds with a two-second
  crossfade. Reduced-motion devices change without animation. Native audio-only
  fullscreen is controlled by the browser; page fullscreen retains the pictures.


### 2026-11-05: TV closed captions and shared BML receiver

- Menu → **Closed captions**: server-wide CEA-608/708 broadcast positioning or
  bottom placement, font/size, text colour, background/opacity and text edge.
  Page playback uses a positioned screen grid; native video fullscreen receives
  positioned WebVTT and may apply the device's caption appearance preferences.
- Menu → **Data broadcast settings**: shared Japanese postcode/residence area,
  optional broadcaster reads and individually confirmed interactive submissions.
  Networking starts disabled; configure exact read/HTTPS submission origins.
- Existing device receiver settings are retained without automatic migration.
  ARIB/DVB timing/layout, Tokyo BML clock, MHEG isolation and media paths remain.

Deployed with explicit approval to both main 8787 instances after separate
backups and candidate tests; 8788 is unchanged. Networking remains disabled
until an administrator configures it. Refresh Safari/PWA to load the updated
interface. See `cc-build/README.md` / `bml-build/README.md` for compatibility
and network bounds; physical mobile appearance and real voting remain unverified.


接駁現有 Tvheadend，喺 iPhone Safari 同電腦瀏覽器收睇。伺服器部署喺可連到 Tvheadend 嘅 Linux 主機。

啟動後按 **Connection settings**，自行填寫 Tvheadend 地址，例如 `http://192.0.2.12:9981`，以及你現有嘅帳戶及密碼。先按 **Test connection** 測試 API 存取，再按 **Save and connect**。唔會更改 Tvheadend 設定、放寬訪問規則或建立錄影。

介面、按鈕、設定及錯誤提示已改成英文；頻道名稱同節目資料保留 Tvheadend 原文。唔需要喺 Tvheadend 開放 `127.0.0.1` 匿名訪問。新版 Linux Compose 使用主機網絡；後端會向你手動指定嘅 LAN 地址連線，唔經 Docker bridge。Tvheadend 見到嘅來源仍由 Linux 路由決定，亦仍受現有帳戶／網絡存取規則限制。瀏覽器唔會直接向 Tvheadend 登入。


## 2026-11-05 iOS雙擊及Now新聞台修正

- iOS Safari／PWA的主頁、播放器、彈出遙控器與獨立BML頁面都停用雙擊放大。除touch-action外，再於第二次觸控開始時攔截放大手勢，補回該次按鍵的mouse activation，連按兩次仍執行兩次。單指拖動與初始多指手勢不被全面禁止，沒有把全頁設成禁止滾動。更新後請關閉PWA／Safari分頁再開，取得新版頁面及service worker。
- Now新聞台原來源有效，舊2秒／3MB探測在四條AAC音軌的串流上未解出影片尺寸／場率，Auto因而拒絕播放。直播與錄影的探測改為4秒／6MB，仍保留原有輸入／輸出與wall-time上限。實測此台為1920x1080 progressive50fps，轉碼保持50fps。
- 依使用者新要求，同批更新192.0.2.11及192.0.2.12（Tailscale192.0.2.12）的8787，各自備份並保留原設定／媒體；不是將一台的完整設定覆蓋另一台。此次沒有更新192.0.2.11的8788。
- 詳細實播、測試及實體iOS待確認範圍見VALIDATION.md與根HANDOFF.md。

## 2026-11-04 ATSC／Sling Closed Captions（已部署指定主機，未重包發行）

- 支援保留 A/53 資料的 MPEG-2／H.264／HEVC 來源之 CEA-608（CC1–CC4）與 CEA-708 文字字幕。按 **Detect tracks** 後，在 **Subtitles** 選 CC1 或 708 service；自動字幕會優先使用偵測到的服務。未保留字幕資料的來源不會自行產生字幕，沒有 ASR／OCR。
- 原文顯示與既有日文 ARIB 相同的頁面／原生 HLS 文字字幕機制共用。選 **Original / Translation off** 不呼叫翻譯；選雙語會沿用已啟用的阿里設定、繁簡中文選項及額度，以英文作來源語言。原文換行只在翻譯模式折成一行；翻譯遲到不延長字幕結束時間。
- 直播與錄影共用參數、帳戶上限及授權。從同一 FFmpeg 輸入額外 copy 壓縮影片給獨立字幕引擎，保留 Intel Bob／CPU、codec、bitrate及50／59.94／60fps處理。字幕已獨立輸出，因此轉碼影片不再重複內嵌 A/53，避免 Intel SEI buffer overflow。
- Docker 新增固定版本 CCExtractor C／Rust 引擎，重建時需要 Rust／GPAC 編譯空間。來源、hash、對應來源及 licenses 見 [cc-build/README.md](cc-build/README.md)、[cc-build/SOURCE.json](cc-build/SOURCE.json) 和 THIRD_PARTY.md。舊映像缺引擎時不會假裝已支援。
- 已通過實際合成 608／708 解碼、清屏、59.94fps copy-clock及模擬英中雙語 WebVTT；192.0.2.11:8787已授權部署，ABC／CNN正式短播收到字幕；範圍見 VALIDATION.md 與根 HANDOFF.md。CCExtractor 在字幕更新／清除後輸出完成文字；長時間不變的字幕可能較遲到達，不宣稱廣播完整樣式／所有708服務或手機實機認證。

## 2026-11-02 播放器手勢／MHEG服務映射

- 網頁播放器停用雙擊縮放，保留滑動及雙指縮放；實體iPad效果仍待確認，重新載入頁面取得更新。
- MHEG-5容許同一頻道的多個tuner映射具有相同完整廣播身分，最多8個；不同身分會拒絕，不自動改Tvheadend服務或開額外mux。原始mux後備仍需單一服務。TVB Plus按 **d Data → 赤** 開啟TVBar；無綫新聞台按 **d Data → 黄** 開啟股票報價。
- 已授權部署到192.0.2.12:8787，保留該機AVS+／ARIB媒體工具；候選及正式MHEG接收／按鍵短測通過。詳細範圍與待驗項目見VALIDATION.md及根HANDOFF.md。

## 2026-10-31 字幕／錄影資料放送修正（本地開發結果）

- 已有 host AVS+／DRA FFmpeg 但缺少 ARIB 時，可選 `bash install.sh --intel --arib-fallback`：保留舊解碼器，ARIB 字幕另用原有 bundled libaribcaption。一般新安裝仍使用原本預設，不需要此選項；詳細條件見 [AVS-DRA.md](AVS-DRA.md)。
- 錄影播放在完成 seek 並產生可播放分段後，從同一條 FFmpeg HTTP 輸入將原始 TS 資料交給資料放送接收器，沒有另開直播 mux 或重下載整段檔案。檔案需要實際保留 BML；關閉／換錄影／跳轉仍使用各自的播放工作階段，不沿用舊資料頁。
- 接收輸入固定分成 32 KiB，最多 16 MiB 排隊，處理錄影讀取的突發資料；carousel 原有大小上限、opaque sandbox、帳戶／頻道限制保持。ARIB 時序／翻譯 API／場率沒有改動。實際部署狀態與未驗項目見 HANDOFF.md 和 VALIDATION.md。

## Android 客戶端 0.1.0（獨立 APK）

新增輕量 WebView 客戶端：首次輸入 TaoHub 網址並保存，之後直接載入；⋮ 選單可更改地址、重新載入或用瀏覽器開啟。登入及網站設定保存在此 app 的 WebView，與 Chrome 分開。載入失敗提供重試／更改地址，並接上全屏容器和橫向請求；實體 Android 播放／全屏仍待確認。Android 8.0+，只需網絡權限，沒有內置伺服器或轉碼器；錄影下載暫交外部瀏覽器。源碼、建置及驗證範圍見 [android-client/README.md](android-client/README.md)。伺服器仍是 v0.30.1，毋須為 APK 重建 Docker。

## v0.30.1：可選 AVS+／Guangdian 解碼

- 新增 bundled AVS+ decoder，可與原有 libaribcaption／ARIB 清屏 patch 同時編入，毋須依賴舊主機 `/usr/local/bin` 的解碼器。這是明確選用的建置；普通 build 保持原來 JiZhun decoder。
- 完整解壓新版後，Intel 主機執行 `sudo bash install.sh --intel --avs-plus`；CPU 用 `sudo bash install.sh --cpu --avs-plus`。首次需重新編譯 FFmpeg。安裝腳本更新時保留已使用的 compose.avs.yaml，`--check`／`--prepare-only` 不會啟動服務。
- 既有 Compose project 亦可執行 `docker compose -p harbour-tv -f compose.yaml -f compose.avs.yaml up -d --build`。保留原 project、`.env`、資料卷及需要的 HTTPS／第二實例 overlay。不要與 compose.system-ffmpeg.yaml 混用；後者選用另一套主機工具。
- AVS+ 由 CPU 解碼／BWDIF 反交錯，再由 Intel 或 CPU 編碼為 H.264／HEVC；25i 來源保留 50p。其他可用來源仍沿用原 Intel Bob 設定。沒有新增 DRA、AVS2 或 AVS3 decoder。
- 原始 patch 固定來源 commit，保留完整 AVS core／wrapper、原 notice 及 FFmpeg 7.1 相容性差異；來源與 hash 見 patches/avs-plus-SOURCE.json 和 THIRD_PARTY.md。這不是完整廣播解碼認證。實際驗證範圍見 VALIDATION.md。

## v0.30.0：英文／繁體中文／日本語介面

- 首次安裝仍預設英文。頁首選擇器可切換 English、繁體中文或日本語；側邊選單 **Interface language／介面語言／表示言語** 開啟完整設定。
- 管理員可分別設定 **Global default language**（全局預設）、**New account language**（建立帳戶時的初始語言）和 **Language for all users**（全員統一語言）。選 **Allow individual choice** 不強制統一，恢復原來個人選項。指定統一語言時，登入頁及免登入裝置亦跟隨。
- 已登入帳戶的個人語言跨裝置共用；免登入裝置／登入頁的自行選項保存在此瀏覽器。新帳戶語言在建立時套用，更改新帳戶預設不會重設既有帳戶。
- 語言政策採獨立 revision，沿用既有 access.json 原子保存；修改語言不更改認證 revision、頻道 ACL、帳戶上限或登出其他帳戶。舊存取設定頁儲存會保留較新的語言政策及個人設定。
- 切換會重新載入目前頁面，先釋放此頁自己的播放工作階段；其他裝置每 30 秒或回到頁面時檢查新政策。全員語言改變可令正在收看的頁面重新連線。
- 僅翻譯應用標示的介面及可辨識提示，未知伺服器／驅動診斷保留原文。頻道名、Channel Tag、EPG、錄影描述、廣播 BML／MHEG、原文字幕、品牌標語及指定胡桃彩蛋保持原文。介面語言不會改變字幕翻譯的目標語言。
- 全局轉碼增加 AVS+ 解碼能力提示。**普通 Docker build 仍沒有 AVS+ Guangdian/P16／DRA 解碼器**，一般 CAVS/JiZhun 不等於 AVS+。v0.30.1 的 `--avs-plus` 是另一個可選 bundled build；舊 system-ffmpeg overlay 仍依賴已準備好的主機工具。見 [AVS-DRA.md](AVS-DRA.md)。

## v0.29.0：香港 MHEG-5 互動電視

- 支援 TVB Plus、無綫新聞台現有廣播的 MHEG-5／TVBar。開台後進入 **TV remote → d Data broadcast**。TVB Plus 按紅鍵開啟 TVBar，按 1／2／3 進入天氣、財經及新聞；無綫新聞台按黃鍵開啟股票報價。方向、OK、Back 和四色鍵依各台廣播頁面的提示操作。
- 由實際 DSM-CC object carousel 執行廣播應用，顯示原有中文字、圖像及版面；不把新聞或天氣改成另外抓取的網頁。首次開啟需等待 carousel 收齊，可能需要數十秒。
- 自動按 PMT 區分日本 BML 與香港 MHEG-5。MHEG-5 在每個播放工作階段的獨立引擎執行，以透明 PNG 圖層疊在原有直播影片上；原有日本 BML 引擎、AVS／DRA 及編碼設定保留。
- 支援目前頻道的廣播應用及遙控按鍵，沒有啟用 MHEG 網絡回傳、付款、跨頻道調諧或外部串流播放。客戶端不會直接存取 Tvheadend 憑證。
- Tvheadend 的 channel/pass 必須保留 MHEG-5 PID 及 PMT descriptors；現場已使用加入 `0x0B` DSM-CC 透傳的自訂 Tvheadend。若需原始 mux 後備，沿用既有帳戶的 API／mux 權限與單一 mapped service 限制。
- **所有 Dockerfile 均需重新 build**，加入 Qt 及隨附的獨立 MHEG-5 引擎。主機原生部署的建置和來源記錄見 [mheg-build/README.md](mheg-build/README.md)。詳細驗證見 [MHEG5-VALIDATION.md](MHEG5-VALIDATION.md)。

## v0.28.0：全局編碼 preset、Intel Bob 預設及 AVS 整合

- 新安裝預設 **Prefer Intel GPU + Intel GPU Bob**。沒有可用 GPU 會用 CPU BWDIF；只有 Bob 失敗則保留 Intel 編碼配 CPU BWDIF。字幕預設開啟，既有全局與逐台設定不會被讀取操作覆蓋。
- **Global transcoding → CPU encoding preset** 新增 ultrafast、superfast、veryfast、faster、fast、medium；同時適用 CPU H.264／HEVC。Auto 保留伺服器既有 H.264 CPU_PRESET 與 HEVC ultrafast 行為。
- **Global transcoding → Intel encoding quality / speed** 提供 Auto 與 1–7，1 偏向品質、7 偏向速度，實際範圍由驅動決定。這些是 Intel 的等級，不是 x264 preset。CPU 與 Intel 設定只在全局管理介面顯示，直播／錄影共用，下一次開始或重連時生效。
- 舊版九欄全局 JSON 會在讀取時補上新欄位，保留原值及 revision；管理員才能修改。舊頁面送出的全局儲存亦會保留新增 preset 值。播放請求不能逐台覆蓋 preset。
- 保留現場新增的 AVS／DRA codec metadata、AVS sequence 場率判斷、AVS CPU 解碼／反交錯 + Intel GPU 編碼後備，以及 iOS 模式手動 fps。已知 AVS+ Guangdian 來源會檢查 FFmpeg 是否宣告 P16 支援。
- 包內 **Dockerfile.system-ffmpeg**、**compose.system-ffmpeg.yaml** 及 wrappers 可沿用現有 x86_64 Linux 自訂 FFmpeg。安裝腳本會保留運行中既有 overlay，亦可明確使用 `bash install.sh --intel --system-ffmpeg`。腳本不安裝 AVS+／DRA 解碼器；普通映像仍使用原有支援 ARIB 的 FFmpeg。
- AVS+ 需要真正支援 P16／Guangdian 的外部 FFmpeg；單有普通 cavs／JiZhun 不代表 AVS+。目前現場自訂 FFmpeg 沒有 libaribcaption；包內不包含該主機二進位／共享庫，因此這個 overlay 不是可直接搬往任意新主機的完整媒體工具包。詳細部署及限制見 **AVS-DRA.md**。

## v0.27.1：播放器控制列自動隱藏

- 移除播放器左上角固定的 LIVE 標記，避免遮住原台時間或台標。播放器下方及首頁的節目狀態保留。
- 直播及錄影播放時，控制列在 3.5 秒沒有操作後淡出；輕觸畫面、移動滑鼠或鍵盤操作可重新顯示。暫停／播放結束保持顯示。
- 修正點完全屏或音量後，殘留的觸控／滑鼠焦點令控制列永久顯示。鍵盤選中控制項或拖動音量時仍保持可用，離開後重新計時。

## v0.27.0：錄影下載及介面調整

- 頻道 logo 卡片移除固定白底，保留來源 PNG 的透明通道，配合暗色卡片；沒有 logo 的頻道繼續顯示頻道名稱。圖片成功載入後隱藏文字後備，避免從透明區域透出重疊文字。
- 首頁預設按 **Channel number** 排序；Programme guide first 與 Ending soon 仍可手動選擇。
- 錄影使用與直播相同的 Playback settings，進入錄影時會直接展開。Intel／CPU、codec、bitrate、解像度、fps、反交錯與字幕選項受相同帳戶限制及裝置能力約束。
- 錄影清單、播放器右側清單及播放頁加入 **Download original**。下載 Tvheadend 原始錄影，不另行轉碼；支援單一 HTTP byte range／HEAD，分塊傳送，不把整段錄影載入記憶體。下載前檢查登入及錄影所屬頻道權限，Tvheadend 憑證與原始檔案路徑不會外洩。
- 載入、緩衝、電台、About 及七次點擊彩蛋統一使用用戶提供圖片的透明背景版本，保留浮動動畫及減少動態效果選項。

## v0.26.0：錄影與直播共用播放器

- Recordings 改成垂直清單，支援節目／頻道搜尋。按錄影會進入與直播相同的播放畫面，右側換成可搜尋的錄影清單，可以直接切換另一段錄影。
- 共用 Intel／CPU、H.264／HEVC、bitrate、最高解像度、fps、BWDIF／YADIF／bob、音軌、DVB／ARIB 字幕、日中翻譯、全屏及畫中畫設定。伺服器以同一個參數解析器檢查直播與錄影，帳戶限制同樣生效。
- 修改設定、跳轉或續播會由原本位置準備新串流；切換錄影由開頭播放。暫停會停止轉碼，避免有限 HLS 窗口持續移走。完整錄影時間軸在畫面下方；iPhone 原生全屏的時間軸仍只代表當前 HLS 窗口。
- 已登入帳戶的逐錄影參數保存在伺服器，跨裝置共用；免登入裝置各自保存。全局轉碼預設仍由伺服器共用。錄影頁提供節目描述，直播的節目表與 d Data 控制不會套用到錄影。
- 首頁封面優先使用 Tvheadend 頻道 logo，不再將 EPG 節目名稱放大成封面。圖片下方為頻道名稱，再顯示目前節目與時間。Tvheadend 的 imagecache 圖片及線上 raster 圖標均透過已登入且受頻道權限控制的 TaoHub 代理讀取；圖片不存在、404 或不支援時以頻道名稱後備，不會補圖或修改 Tvheadend。
- 線上圖標只採用 Tvheadend 已配置來源，限制公開 HTTP(S) 80／443、每張 2 MiB、PNG／JPEG／WebP／GIF／AVIF。每次重新導向重新驗證公開 IP，連線固定至已驗證位址，HTTPS 保留 SNI 及憑證驗證。原始圖標 URL 與查詢參數不會回傳瀏覽器。
- About 文案已依指定內容更新；緩衝彩蛋改成「這串流一停一走的，比七七還難找。」

## v0.25.0：TBS、日式遙控器及錄影播放

- TBS 啟動頁會先隱藏畫面，幾秒後才訂閱 DataButtonPressed。舊版過早送出 d，指令被忽略；現在會等到廣播文件準備好才送出，亦會暫存用戶提早按下的 d。沒有放寬 BML 檔案大小或沙箱限制。
- 手機彈出遙控器及桌面遙控器加入 **d データ**，四色鍵顯示 **青／赤／緑／黄**。
- 修正載入頻道偏好後 Full screen 下拉選單一直被停用的問題。此項為裝置設定，可以獨立選取 Landscape page full screen；不代表可改變 iOS 系統方向鎖定。
- 登入頁標語改成 **Thou art the Light of the World**。
- 頂部及側邊菜單新增 **Recordings**。讀取 Tvheadend 的已完成錄影，可搜尋、播放、暫停／續播，以及用 Recording position 時間軸或 ±30 seconds 跳轉。需要現有 Tvheadend 帳戶具備錄影列表及檔案讀取權限。
- 錄影沿用全局轉碼設定和帳戶 codec、bitrate、解像度、fps、同時播放上限；Auto 在 iPhone／iPad 使用 H.264 兼容模式。字幕按全局語言偏好選取並燒錄；此版錄影未提供字幕翻譯或資料廣播操作。
- 不允許觀看的頻道，其錄影亦不會列出，直接請求播放同樣拒絕。錄影所屬頻道已刪除時，受頻道限制的帳戶不會看到該錄影。僅讀取現有錄影，不建立、修改或刪除 Tvheadend 錄影。
- 錄影按需轉碼，維持有限 HLS 緩衝。跳轉／續播會由新位置準備串流，需等候數秒；暫停會停止轉碼。完整錄影時間軸在影片下方，原生影片控制列顯示目前串流窗口。

## v0.24.1：側邊遙控器、Tvheadend 原始 mux 後備

- 收看畫面右邊新增 **Remote** 分頁，位於 Programme guide 旁邊。開啟分頁會啟動資料廣播，提供 d、方向鍵、OK、Back、四色鍵及數字鍵；播放資訊的 Remote 按鈕亦可直接打開。Close data broadcast 會停止資料解碼；d 鍵可隱藏／顯示頁面。
- 部分 Tvheadend 的 channel/pass 輸出會省略 DSM-CC，即使同一輸入的原始 mux 有完整資料。TaoHub 先嘗試原頻道串流，再按需從原始 mux 另外讀取資料；影片播放及轉碼參數保持原流程。
- 後備讀取需要伺服器既有 Tvheadend 帳戶具備 idnode API 及 mux 串流權限，並要求頻道只有一個 mapped service。解碼器會指定該 service ID；多重服務映射不會任選其他節目。無需修改 Tvheadend 全局 pass profile。後備期間會多一條原始 TS 連線，關閉資料廣播即停止。
- 已在實際日テレ驗證：channel/pass 沒有 DSM-CC，原始 mux 有 137 個 BML 模組；自動切換後只解碼 service ID 1040。狀態會顯示 Original mux · BML data received。

## v0.24：iPhone 原生全屏、日本 BML 資料廣播

- iPhone 預設使用原生影片全屏；Playback settings → Full screen 可選 Auto、Native video 或 TaoHub page。選擇保存在當前裝置。系統方向仍由 iOS 處理；請關閉 Portrait Orientation Lock，再橫放手機。網頁不能替系統解除方向鎖。原生播放器的控制列由 iOS 管理。
- 原文 ARIB／DVB 繼續依原流程燒入影片；翻譯模式增加 HLS WebVTT 日中字幕軌，並預載 URL-backed WebVTT 後備軌，供原生影片全屏使用。頁內仍使用既有文字圖層，避免重複字幕。未進行實機 iPhone 驗證，請在裝置上確認字幕及方向行為。
- 開始收看日本頻道後，按 **d Data broadcast**；等候 DSM-CC 輪播資料，使用 d、方向鍵、OK、Back、四色鍵及數字鍵。預設資料來自正在播放的 Tvheadend pass 串流；v0.24.1 可在資料被省略時按需改讀原始 mux。沒有資料廣播的頻道會顯示等待提示。
- BML 屬實驗性支援，採用 [web-bml 1.0.1](https://github.com/otya128/web-bml)。提供廣播內頁面，部分互動服務、跨台跳轉、網路提交及特定接收機功能不支援。資料頁在沒有應用程式儲存或登入憑證權限的 sandbox 內執行；郵政區號等接收機資料只保存在當次頁面記憶體。
- 資料頁可指定電視畫面的位置；保持資料頁可見請選 TaoHub page 全屏。原生影片全屏只能顯示影片及其字幕。
- Docker 已內置 Node.js 22；一般 TV 播放不依賴 Node。直接執行 Python 版時，需要在 PATH 安裝 Node.js 22，或用 BML_NODE 指定可執行檔。
- BML bundle 已隨包提供，部署不需要 npm。重新編譯：`cd bml-build && npm ci && node build.cjs`。字體及相依授權見 bml-build/fonts/LICENSE.txt、licenses/BML-THIRD-PARTY.txt；技術修改見 bml-build/README.md。

## v0.23.3：iOS 字幕、HEVC 清單及側邊標語

- iPhone／iPad 或選擇 iOS 兼容模式時，雙語字幕改由 TaoHub 播放器內的文字層顯示，依影片 currentTime 同步、清屏及處理遲到譯文，避免依賴 Safari 的動態文字軌選擇。TaoHub 的全屏與旋轉會包含這個字幕層；其他裝置的 Standard 模式繼續使用原生文字軌。頁內字幕不會包含在原生 PiP、AirPlay 或直接 HLS URL 中，這些方式仍待另外驗證。
- 關閉翻譯時，原生 ARIB／DVB 仍由伺服器燒入影片；沒有改動廣播版面或字幕選擇預設。更新後先重新整理頁面，再按 Reconnect。
- 修正 FFmpeg 7.1 的 HEVC HLS codec 標示：從 init.mp4 的 hvcC 讀取實際 profile、compatibility、tier、level 及 constraints，再回傳正確主清單。原輸出例如錯誤的 `hvc1.1.4.L120.B01`，對測試片應為 `hvc1.1.6.L120.90`。WebKit 在前者只播音訊、影片尺寸為 0×0，後者可正常顯示 1280×720、50fps 測試片。轉碼本身及帳戶限制不變，iOS 兼容模式仍使用 H.264；HEVC 使用 Standard 模式。
- 側邊欄標語改為 **Thou art the Light of the World**。

HLS 清單修正只發生在已獲授權的播放路徑內，保留原有音訊 codec 及媒體存取檢查，不會重寫 FFmpeg 的檔案。新版不需要重新編譯媒體工具，但仍需 `docker compose up -d --build` 更新程式映像。CPU／ARM 主機沿用原 CPU Compose。

## v0.23.2：翻譯模式合併字幕換行

開啟雙語翻譯時，日文及中文各自的原有換行會合併為空格，保留兩種語言之間的分行。日文／中文顯示順序仍按設定；譯文未返回時，日文亦會先合併顯示。長句仍由播放器按畫面寬度自動折行。

只調整翻譯模式的瀏覽器文字字幕顯示，不修改送往翻譯服務的內容、時序或計量。關閉翻譯時保留原有廣播字幕的換行及版面。更新後重新整理頁面即可載入新版字幕顯示程式。

## v0.23.1：翻譯診斷

播放器下方現在會直接顯示翻譯錯誤；管理員的 **Subtitle translation** 同時顯示最近錯誤及成功請求耗時。只回傳安全的錯誤代碼與固定說明，不顯示阿里回覆內的帳戶資料、密鑰或原文內容。權限錯誤後的 30 秒暫停期間會保留具體原因。

若顯示 `HTTP 403 / NoPermission`，請在 RAM → 用戶 → 專用翻譯用戶 → 添加權限，把允許 `alimt:TranslateGeneral`、`Resource: "*"` 的策略**附加到用戶**，範圍為整個雲帳號。只建立策略並未完成授權。授權生效後按 **Reconnect**；增加播放延遲不能修復權限拒絕。

已在實際 Linux 主機完成阿里真實請求及 NHK 直播測試：7 段字幕均取得譯文，請求耗時約 578–770 ms，50p HLS 正常產生。這是該次測試結果，其他節目、網絡及服務負載仍可能不同；未增加額外播放延遲。

## v0.23：阿里中國站即時文字翻譯

只翻譯直播內已有的 ARIB 字幕文字，不做語音辨識或 OCR。沒有字幕的廣告不會送出翻譯請求。DVB 字幕及電台維持原有處理。

### 設定

1. 更新整個程式資料夾，保留原有 `.env` 及 Docker 資料卷。Intel 主機用 `bash install.sh --intel`；CPU / ARM 主機用 `bash install.sh --cpu`。或沿用原 Compose 命令加上 `up -d --build`。新依賴及 ARIB 修補需要重建映像。
2. 管理員開啟 **Menu → Subtitle translation**，Provider 選 **Alibaba Cloud · China · TranslateGeneral**。
3. 在專用 RAM 用戶建立 AccessKey，填入 **AccessKey ID** 及 **AccessKey Secret**。只需 `alimt:TranslateGeneral` 權限，策略須附加到該 RAM 用戶。不要將 Secret 放進頻道 URL、前端程式碼或聊天。
4. 選 Traditional Chinese / Simplified Chinese、日中排列次序，設定 monthly character limit（預設 **900,000**；0 表示停止新請求），勾選 **Enable live ARIB translation**，再按 Save。
5. 選一個 ARIB 頻道，開啟字幕，播放設定的 **ARIB translation** 選 **Japanese + Chinese** 或跟隨伺服器設定。已在播放的裝置需 **Reconnect**。每頻道偏好沿用原有帳戶跨裝置／免登入裝置儲存機制。

儲存設定不會呼叫 API。開始啟用雙語字幕的播放後，才會把 ARIB 原文送往固定 HTTPS 端點 `mt.cn-hangzhou.aliyuncs.com`，使用 `TranslateGeneral`（2018-10-12）及 ACS3-HMAC-SHA256 簽名。日文先翻譯為簡中，繁中選項再以本地 OpenCC `s2t` 轉字形，不額外呼叫翻譯 API，也不保證所有詞彙均轉成香港用語。

### 顯示與用量

- 雙語模式為畫面下方的瀏覽器文字字幕軌，會隨播放器全屏顯示；與原廣播字型、位置、顏色不同。HLS 音畫不會等待翻譯。雙語文字軌由 TaoHub 頁面加入，不包含在直接 HLS URL 中；外部播放器／投放裝置需另作驗證。翻譯遲到、超時、額度用盡時先顯示日文；關閉翻譯並重連可恢復廣播版面字幕燒入。
- ASS 字幕與 HLS 共用同一個 FFmpeg 輸入、同一個起始時鐘，沒有第二條 TVH 連線。明確 CS 清屏及有限顯示時間均保留；沒有結束時間的字幕最多顯示 15 秒，或在下一個字幕／清屏事件提早結束。翻譯回覆不會延長原字幕時間。
- 共用記憶體快取及正在處理的同句請求，避免多裝置重複翻譯；快取最多 512 句，重啟或修改設定後會重新計算。最多 2 個翻譯工作、16 個待處理工作，避免追不上直播時累積無限佇列。
- 每月上限按香港時間換月，請求發出前原子保存本機保守預留字數；失敗及超時亦計入，沒有自動重試，服務錯誤後暫停新請求 30 秒。頁面顯示本機預留用量，**不是阿里帳單／剩餘免費額度**，不涵蓋其他應用或其他 TaoHub 主機。資料卷需持久保存，不要刪除 usage JSON 來重設計量。
- Secret 和 ID 只儲存在伺服器 `data/subtitle-translation.json`（0600），API 不會回傳原值。空白保留已儲存值；更換時填入新值。先停用翻譯再勾 Clear 可移除 Secret。使用既有 HTTPS 部署方式保護管理員輸入憑證的連線。
- 尚未接入其他供應商。Copy original video／電台／DVB 不啟動 ARIB 翻譯。這是現有字幕的翻譯，不會產生廣告內原本不存在的字幕。

本機直接執行需先 `python3 -m pip install -r requirements.txt`，Docker 會自動安裝固定版本。字幕翻譯資料及使用量在既有資料卷內，更新不需要提供密鑰給開發者。

驗證範圍與限制見 `VALIDATION.md`。已在使用者授權的 Linux 主機測試真實阿里翻譯；憑證只留在伺服器內，未複製到本機或輸出到日誌；實際收費及免費額度仍以阿里後台為準。

## v0.21.2：修正 Docker FFmpeg 檢測輸入

已在實際 Intel 主機確認 v0.21／v0.21.1 的檢測失敗原因：Docker 的自訂 FFmpeg 使用 `--disable-avdevice`，因此沒有 lavfi input device，但 GPU smoke test 使用 `-f lavfi`。這會在真正測試 GPU 之前報 `Unknown input format: lavfi`。裝置映射、讀寫權限及驅動在該主機均正常。

v0.21.2 改由 Python 產生四幀 720×576 黑色 NV12 rawvideo，經 stdin 交給 FFmpeg；不需要 lavfi、外部測試片或額外套件。編碼與 Bob 獨立檢測、五秒上限、結果快取、手動 GPU 選擇及診斷維持不變。實際容器、原 UID 10001／render group 下，新的 Intel H.264 編碼及 VAAPI Bob 檢查均通過。

升級需要重建及重新啟動服務，清除舊程序的檢測快取，再重新整理頁面／Reconnect。已部署 v0.21.1 的 Intel 主機可以使用原來 `compose.yaml` 更新；不用修改 GPU 權限或重新安裝驅動。新機仍可執行 `bash install.sh --intel`。

## v0.21.1：GPU 編碼與 Bob 分開檢測

v0.21 將「GPU 編碼＋Bob」一個測試的結果用作整個 Intel GPU 選項的開關，因此 Bob 測試一失敗，原本可用的 GPU 編碼亦會被停用。v0.21.1 修正此回歸問題；此問題不代表 GPU 或驅動一定損壞。舊版丟棄了測試 stderr，不能只憑舊提示還原各主機實際失敗原因。

新版先測 Intel H.264 編碼，再分開測 VAAPI Bob；測試畫面由 64×64 改為 720×576，Bob 輸入標示 top-field-first，使用與正式流程相同的 `auto=1`。每項最多 5 秒，結果快取約一分鐘。結果與操作如下：

| 檢測結果 | Auto 預設流程 | 手動選擇 |
| --- | --- | --- |
| 編碼及 Bob 成功 | Intel VAAPI Bob＋Intel 編碼 | 可選 GPU／CPU 及其他反交錯 |
| 編碼成功、Bob 失敗 | CPU BWDIF＋Intel 編碼，保留來源場率 | GPU 與 Bob 仍可手動試用 |
| render device 可存取、但編碼檢測失敗 | CPU BWDIF＋CPU 編碼 | GPU 仍可手動試用，顯示 Check failed 提示 |
| 裝置未映射／無讀寫權限／確認為非 Intel | CPU BWDIF＋CPU 編碼 | 先修正裝置映射／權限，GPU 才可選 |

**Global transcoding → GPU check details** 會顯示實際 FFmpeg 編碼或 Bob 檢測錯誤（亦寫入伺服器 stderr）。登入 viewer 亦可讀取診斷，仍無法更改全局設定。這些只是不含 Tvheadend 連線資料的本機合成檢查；通過不保證所有來源 codec 或 HEVC 支援。手動試用不會忽略真實 FFmpeg 播放錯誤，也不會修改 GPU／系統權限。

播放資訊新增 **Intel GPU encoding／CPU encoding**，可以分辨「BWDIF＋GPU 編碼」與全 CPU。原有每台設定、字幕預設、50／59.94／60p、帳戶權限及資料卷保留。升級後重新整理頁面；曾手動保存 CPU 覆蓋的台，可按 **Use global defaults for this channel** 重新跟隨 Auto。

在原有資料夾更新整個程式包後，Intel 主機執行 `bash install.sh --intel`，會檢查並映射 Intel render node、重新建置映像及啟動。若根本沒映射 GPU、或使用 CPU Compose，單靠換反交錯設定無法存取硬體；可用 `bash install.sh --check` 檢查主機配置。

## v0.21：全局轉碼設定

在 **Menu → Global transcoding**，或播放頁展開 **Playback settings → Global transcoding**。管理員可以設定 Video processing、Deinterlacing、H.264／H.265、bitrate（500–40000 kbps）、最高解像度、fps、播放兼容模式、字幕開關及偏好語言。設定保存於現有資料卷的 `transcoding-defaults.json`，所有帳戶、免登入訪客及裝置共用；觀看帳戶可查看，不能修改。未啟用 Access control 的原有開放管理模式亦可儲存。兩個管理端同時修改會檢查 revision，後儲存者要重新開啟設定再核對。

新安裝／未設定全局預設的升級會使用：

- **Video processing: Auto；Deinterlacing: Auto**：優先 Intel GPU Bob，包含 VAAPI 解碼、反交錯及編碼。Bob 不可用但編碼可用時使用 **CPU BWDIF＋Intel 編碼**；Intel 編碼亦不可用時使用 **CPU BWDIF＋CPU 編碼**。可另外指定 CPU、CPU Bob、YADIF 2× 或 BWDIF；CPU 反交錯亦可配 Intel GPU 編碼。明確選擇 CPU 時不會改回 GPU。
- **Default subtitles: On · First supported track**：預設開啟第一條支援的 DVB／ARIB 字幕，亦可指定偏好中文、日文或英文；冇該語言就用第一條支援軌，沒有支援字幕／電台則繼續播放。ARIB 仍需既有 libaribcaption FFmpeg 映像。
- **H.264、8000 kbps、Source / account maximum、Auto frame rate**：50i → 50p、59.94i → 59.94p、60i → 60p，逐行來源保持原場率／幀率。帳戶 fps 上限仍然生效。
- **Compatibility: Auto**：iPhone／iPad 使用現有 720p H.264 兼容模式，保留最高 50／59.94／60p；其他瀏覽器用 Standard。可改全局或逐台覆蓋。

Auto 檢查 render node、讀寫權限、可讀取時的 Intel vendor ID，再獨立測試編碼和 Bob。詳細行為見上方 v0.21.1 說明。此檢查不代表每種來源 codec／H.265 都獲 GPU 支援；全硬體解碼仍受 GPU 及驅動能力限制。播放途中發生的來源錯誤不會靜默重試另一個 encoder。更換 GPU／修正權限後重新開啟設定或 Reconnect；快取到期後會重檢。

**套用順序**：全局預設 → 每頻道個別覆蓋 → 裝置兼容模式及帳戶上限。全局設定是預設，並非最高權限；帳戶可用 codec、bitrate／解像度／fps／同時播放數上限與頻道存取限制仍由伺服器執行。登入者的頻道覆蓋仍按帳戶跨裝置保存；免登入者的覆蓋仍在各瀏覽器保存。

今版每次改一項頻道參數只保存該項覆蓋，其他項目會繼續跟隨全局。既有已保存的全套頻道參數（包括字幕 Off）會保留；要套用新預設，在該台按 **Use global defaults for this channel**，只清除此台覆蓋，其他台不受影響。Subtitles 的 **Use global subtitle default** 會隨全局字幕開關／偏好語言。舊版帳戶／瀏覽器的 Playback defaults 被全局設定取代，不再作新介面的預設來源；原儲存檔保留供舊 API 相容。

改全局預設不會中斷其他裝置正觀看的串流；下次開台、換台或 **Reconnect** 時套用新值。管理員在正在觀看的頁面儲存則會重連當前台，保留個別覆蓋。全局 UI 控制預設 encoder；`ENCODER` 環境變數保留供舊部署相容，CPU Compose 不映射 GPU，所以 Auto 會選 CPU。CPU／ARM 主機請沿用 `compose.cpu.yaml` 或 `bash install.sh --cpu`，不能使用要求 `/dev/dri` 的 Intel Compose 來啟動無 GPU 的機器。

升級：完整更新程式檔後，在原來資料夾執行 `bash install.sh`（沿用既有服務／資料卷；CPU 可明確用 `--cpu`）。需要 Docker 重新 build，唔好只 restart 舊映像。新機安裝步驟如下。

## v0.20：新 Ubuntu 主機一鍵安裝

將完整更新包解壓到新機器嘅 `~/harbour-tv`，進入資料夾執行：

```bash
cd ~/harbour-tv
bash install.sh
```

root 可直接執行；一般帳戶會透過 sudo 重新執行相同選項。自動安裝依賴支援 Ubuntu 22.04／24.04／26.04 等 22.04+ 版本（需要對應 APT 倉庫仍可用）；其他 Linux 如已有完整 Docker、Compose、Buildx 及 Python 3，可加 `--skip-packages`。腳本應喺目標 Linux 主機執行，唔係本機 macOS／Windows。

腳本會：

1. 檢查 Docker Engine、Compose、Buildx、Python 3。新 Ubuntu 主機透過 APT 安裝 `docker.io`、`docker-compose-v2`、`docker-buildx`，缺少 Python 3 時亦一併補齊；必要時啟用 Ubuntu 官方 universe。已有 Docker CE 會用對應 `docker-compose-plugin`／`docker-buildx-plugin`，唔會自行切換 Docker 套件來源。APT 使用 `--no-remove`；若既有官方 Docker 倉庫缺少套件候選版本，會停止並提示恢復倉庫。套件名稱參考 [Ubuntu 套件目錄](https://packages.ubuntu.com/search?keywords=docker&suite=resolute) 及 [Docker 官方 Compose 文件](https://docs.docker.com/compose/install/linux/)。
2. 確認本機 Docker daemon 可用，必要時啟動 Docker 服務。腳本針對本機 Linux 部署，發現所選 Docker context 係遠端 daemon 時會停止。
3. 讀取 `/sys/class/drm` 嘅 vendor ID 及 `/dev/dri/renderD*`，找到 Intel（`0x8086`）就使用 Intel 配置，並讀取實際 `RENDER_GID`；否則用 CPU 配置。Oracle A1／ARM64／無 Intel GPU 主機會走 CPU，唔需要 `/dev/dri`。
4. 由 `.env.example` 建立 `.env`，將主機專用值寫入 `BEGIN TAOHUB INSTALLER SETTINGS` 區段。原有 Tvheadend 地址、密碼、自訂參數及多行引號內容保留；唔會把 `.env` 當 shell 程式執行。改動舊檔前建立 `.env.bak.<UTC時間>`，新檔與備份權限為 0600。保留區段只有一份，重跑無變化時唔會不停建立備份。區段放喺檔案末尾，按照 Compose dotenv「後值覆蓋前值」語義套用主機設定；唔需要刪除範本上面空白嘅 RENDER_GID。
5. 執行 Compose 設定檢查，再 build／啟動。既有 HTTPS override 或已配置憑證路徑會沿用；新部署要 HTTPS 可使用 `--https` 配合原有 `TLS_CERT_PATH`／`TLS_KEY_PATH`。腳本唔會生成受信任憑證。完成後按輸出嘅 http／https 地址打開 8787，喺 Connection settings 填 Tvheadend 地址。

首次 build 會編譯 FFmpeg／ARIB 媒體工具，需要下載套件及來源，請等待建置完成。腳本啟動 Compose 後會列出服務狀態；實際 GPU 解碼、反交錯及編碼支援仍需開台確認，偵測到 Intel 並唔代表所有 codec 都受硬體支援。

### 指定模式／預先準備

```bash
bash install.sh --intel                         # 強制 Intel；搵唔到會停止
bash install.sh --intel --device /dev/dri/renderD129
bash install.sh --cpu                           # 強制 CPU，例如 Oracle A1
bash install.sh --prepare-only                  # 裝依賴及建 .env，不 build／啟動 TaoHub
bash install.sh --check                         # 只讀檢查，不安裝／啟動服務／寫檔
bash install.sh --skip-packages                 # 只用已有依賴
bash install.sh --https                         # 配合已準備好嘅憑證路徑
```

`--check` 缺依賴、缺 `.env`、daemon 不可達或設定驗證失敗會返回非零狀態。已有 `.env` 若只供 root 讀取，請用 sudo 執行檢查。檢查唔會驗證真實 GPU 轉碼效能。只準備系統後，之後再執行同一個 `bash install.sh`（或加原先選用嘅 `--cpu`／`--intel`）即可 build／啟動。

從舊版升級，保留原有部署目錄、`.env`、資料卷及憑證，完整覆蓋程式後可重跑腳本；沿用相同 Compose project 名稱先能繼續使用原資料卷，如原部署用過 `-p` 自訂名稱，請用相同 `COMPOSE_PROJECT_NAME` 環境變數執行。原有自訂 Compose override 檔除內建 HTTPS 外需自行沿用原指令。`.env` 符號連結及不完整／重複嘅保留區段會停止處理，避免覆蓋來源不明嘅設定。備份 `.env.bak.*` 同暫存檔已加入 Git／Docker／更新包排除規則。

VPS 仍需能透過現有 VPN／私人網絡連到 Tvheadend。新部署請先喺私人管理網絡設定 Access control 管理員，再向外提供服務；預設監聽 0.0.0.0:8787，腳本唔會代你配置 VPS 防火牆、VPN 或域名。

## v0.19 新功能

新增為 TaoHub 撰寫嘅胡桃風格文案，主介面及真正錯誤原因繼續用英文。文案唔會改變帳戶權限、播放上限、bitrate、codec 或 fps，亦唔會發出額外聲音。

- **首頁**：歡迎光臨！今日睇咩？放心，今次真係電視服務。
- **載入**：先唱一句「大丘丘病了，二丘丘瞧……」；同一準備／緩衝狀態持續 12 秒，改成「堂主親自去拉訊號了，先別急著送走它。」。停滯時有「這串流一停一走的，比殭屍還難帶。」。
- **重連成功**：按 Reconnect 後，等收到實際 playing 事件，先顯示「哎呀，救返喇！張單先唔開住。」。準備、等待點 Play、失敗、舊播放事件同更改設定都唔會誤報重連成功，每次成功只提示一次。
- **收藏／隱藏／轉台**：加入收藏會講「記低你喇，下次記得再嚟幫襯！」；成功保存新隱藏頻道會講「暫時封存，未到出場吉時。」；由一台換到另一台有「送走上一位，迎接下一台！」。
- **播放設定**：選 H.265 或手動 59.94／60fps 時有堂主短句；仍然受伺服器與帳戶限制。H.265 文案為「同樣精彩，精打細算。堂主識做生意㗎。」；實際流量仍由 bitrate 設定及媒體決定，唔保證單靠切 codec 就減少流量。
- **沒有 EPG**：觀看頁 Now & next／單台 Programme guide 保留 No program information，再加「天機不可洩漏……其實係節目表未更新。」。完整時間表每個空格仍保持簡潔。
- **播放數已滿**：HTTP 429 顯示「本堂今日座無虛席，請先關閉另一個播放器。」及原有英文診斷；失敗會收起先前操作提示。
- **電台**：「往生堂之聲——陰晴圓缺，照常廣播。」下方每 45 秒輪換三句，例如「只收電波，不收靈魂。」及想像堂主搖頭晃腦。香港時間 23:00–05:59 會講「夜深了，仲未瞓？堂主陪你聽多一首。」；暫停講「堂主飲啖茶，咪走開。」；靜音講「噓——客卿又開始講古了。」。暫停優先於靜音，再優先於深夜；狀態改變即更新。呢啲係畫面文案，唔會混入電台音訊。
- **退出登入**：成功退出後嘅登入頁顯示「慢走呀～下次再嚟！唔使急，真係唔使急。」。

**隱藏位置**：

1. **Menu → About TaoHub**：小幽靈與虛構職員表——堂主胡桃、特邀顧問鍾離、顧問費尚未結清。
2. **Playback settings → Video bitrate**：連按文字標籤 **7 次**，顯示「流量有價，往生無……等等，呢句唔適合放喺設定頁。」。相鄰點擊超過 8 秒重新計數；唔改 bitrate 或重開播放。
3. 原有 **Menu 底部版本號連按 7 次** 仍可召喚小幽靈。

操作提示只佔一張小卡，約 6.5 秒後收起，亦可按 × 關閉；滑鼠停留或鍵盤焦點喺卡片時暫停收起。全螢幕時提示會跟隨 16:9 播放器與方向旋轉。主程式喺彩蛋模組缺失時使用 no-op 後備，播放及管理仍可運作。

完整覆蓋程式後重新 build；保留 `.env`、資料卷及憑證。Intel：`docker compose up -d --build`；ARM／CPU：`docker compose -f compose.cpu.yaml up -d --build`。

## v0.18 新功能

- **載入**：Tuning in… 下方顯示「大丘丘病了，二丘丘瞧……」；緩衝時小幽靈去找訊號，電台則去調頻。
- **播放失敗**：「直播流去往生堂了。」配擔心表情；英文實際錯誤原因及 Reconnect 保留。停止播放顯示「堂主歇一歇，等陣再開台。」；正常電視頻道播放時收起彩蛋提示。
- **電台**：本地小幽靈陪你收聽，顯示「往生堂廣播，生人也可收聽。」／「只收電波，不收靈魂。」。只加畫面文案，唔會混入音效、改電台音訊或額外下載素材；主介面繼續用英文。
- **全螢幕比例修正**：播放器內層維持 16:9，畫面、燒錄字幕及控制列一齊置中，螢幕其餘位置留黑邊，唔再將 16:9 影片拉成整個螢幕比例。既有 CPU／Intel 轉碼仍會將 4:3 來源水平拉至 16:9；Original video 模式直接保留來源畫面比例。
- **橫向播放**：按全螢幕後，支援嘅瀏覽器會嘗試 `screen.orientation.lock('landscape')`。直向視窗仍未轉向時，自動將播放器同控制列旋轉 90°，保留 16:9；實際視窗轉成橫向後，會取消額外旋轉。直向全螢幕控制列有 **↻ Rotate view**，可以切回直向視窗內嘅橫幅畫面，或再轉橫播。退出後清除旋轉、尺寸及本程式取得嘅方向鎖。

方向鎖受瀏覽器、全螢幕 API 及系統限制，詳見 [ScreenOrientation.lock](https://developer.mozilla.org/en-US/docs/Web/API/ScreenOrientation/lock)。唔支援網頁全螢幕或請求被拒時會用填滿網頁視窗嘅後備模式，唔會自行切入帶累計秒數嘅原生影片播放器；呢個模式不能強制隱藏瀏覽器工具列，亦不能解除系統方向鎖。橫向後備只旋轉網頁內播放器，唔更改裝置設定。PiP／AirPlay 系統畫面由裝置控制。

更新時完整覆蓋程式並重新 build，保留原有 `.env`、資料卷及憑證。Intel：`docker compose up -d --build`；ARM／CPU：`docker compose -f compose.cpu.yaml up -d --build`。

## v0.17 新功能

- **Menu 底部版本號連按 7 次**：召喚本地繪製嘅小幽靈，顯示 **Hu Tao was here.** 同一句丘丘謠。會自行收起，亦可以按 × 關閉；滑鼠停留／鍵盤焦點喺卡片上時暫停收起。相鄰點擊相隔超過 8 秒就重新計數。召喚只關閉選單，唔會換台、暫停、改設定或發出聲音。
- **停止播放**：小幽靈進入瞓覺狀態，顯示 Taking a little break?；可以選另一台，或用卡片上嘅 Reconnect 重開目前頻道。
- **未載入成功**：連線／準備轉碼時顯示 Tuning in…；等影音時顯示 Waiting for a picture…／Waiting for audio…。已經有畫面嘅短暫緩衝，只喺角落顯示提示，保留上一格畫面；暫停、正常播放時會收起小幽靈。
- **超時及錯誤**：保留實際 API／解碼錯誤原因，提供 Reconnect，唔會用彩蛋句子取代診斷。開台準備流程設 90 秒後備逾時（上游既有錯誤／逾時會先顯示）；串流準備好後 30 秒仍收唔到可播放影音，會停止該次嘗試並提示重試。自動播放被瀏覽器阻止時，保留 Play stream；有影音資料而只係等待使用者允許播放，唔會被當成收唔到影音。
- **播放停滯**：沿用 15 秒無進度檢測，顯示角落提示及重試，唔會自動換台。重新連接先清理舊串流；Stop 請求最多等待 5 秒，避免連線斷開時卡住介面。

幽靈係隨程式附帶嘅原創 SVG／CSS，無外部圖片、字體或音效請求。動態效果支援系統 Reduce motion。彩蛋程式無法載入時，原有文字提示、播放及 Reconnect 仍可使用；載入／錯誤狀態嘅診斷提示保持英文。

更新方式同 v0.16 一樣：完整覆蓋程式，保留 `.env`、資料卷及憑證，然後重新 build。Intel 使用 `docker compose up -d --build`；ARM／CPU 使用 `docker compose -f compose.cpu.yaml up -d --build`。

## v0.16 新功能

**Playback settings → Deinterlacing** 新增以下選擇，亦會按原有每個帳戶／每個頻道機制保存：

| 選項 | 處理方式 | 備註 |
| --- | --- | --- |
| BWDIF · CPU | CPU 解碼及 BWDIF 反交錯，再交 Intel 或 CPU 編碼 | 沿用舊版預設 |
| YADIF 2× · CPU | CPU 解碼及 YADIF，每個 field 輸出一幀 | Auto 保留原始場率；手動 fps／帳戶上限仍優先 |
| Bob · CPU · Lightweight | 分離上下場，將每個半高 field 線性放大，再編碼 | 適用 ARM64／x86，運算較簡單，垂直細節較少 |
| Bob · Intel GPU pipeline | VAAPI 硬體解碼 → bob → 縮放 → 硬體編碼 | 需要 GPU／驅動支援來源 codec；無字幕時畫面不下載到 CPU |

Intel bob 開啟 DVB／ARIB 字幕時，字幕解碼及合成仍使用 CPU：硬體反交錯／縮放之後下載畫面，合成字幕，再上載編碼。呢個情況唔係完全無 CPU 參與。硬體解碼唔支援來源格式時會報錯，可改 BWDIF＋Intel 編碼，或 CPU 模式；唔會偷偷將你選嘅硬體 bob 改成其他演算法。此模式使用 FFmpeg 的 [deinterlace_vaapi](https://ffmpeg.org/doxygen/7.1/vf__deinterlace__vaapi_8c_source.html)。

全部方法喺 **Auto** 遇到交錯來源會輸出 50／59.94／60p；已確認嘅 progressive 來源跳過反交錯。帳戶 fps／bitrate／解像度上限照常套用，iPhone／iPad 兼容模式亦保留 50／60fps。

此節原有帳戶／瀏覽器 Playback defaults 自 v0.21 起由 **Menu → Global transcoding** 取代，預設開字幕、Auto Intel GPU Bob／CPU BWDIF。頻道覆蓋及重設方式見上方 v0.21 說明。

播放器已改用自訂直播控制列：播放／暫停、**LIVE／GO LIVE**、靜音／音量、支援瀏覽器嘅 PiP 及全螢幕，移除累計播放時間同 VOD 時間軸。LIVE 返回帶安全緩衝嘅直播位置，唔係零延遲。支援網頁全螢幕時使用相同控制列；否則使用填滿視窗嘅模式，避免切入帶時間顯示嘅原生影片控制器。PiP、AirPlay 等系統介面由裝置控制。

### Oracle A1／ARM64／無 GPU Linux

新增 **Dockerfile.cpu** 同獨立 **compose.cpu.yaml**。呢份 Compose 唔需要 `/dev/dri`、Intel 驅動或 `RENDER_GID`，會固定用 CPU 編碼，H.264 預設 `ultrafast`。映像會依主機原生架構建置，唔需要強制 amd64 模擬。ARM64 使用同一套 FFmpeg 軟體解碼、BWDIF／YADIF／bob 及字幕流程。

```sh
cp .env.example .env   # 新安裝先做；升級保留原有 .env
# CPU 版唔需要填 RENDER_GID
docker compose -f compose.cpu.yaml up -d --build
```

呢份係**獨立**設定，唔好同 `compose.yaml` 合併；只用 `-f compose.cpu.yaml`。原 Intel 部署繼續用 `docker compose up -d --build`。使用 HTTPS override 時可配合 `-f compose.cpu.yaml -f compose.https.yaml`。同一部署資料夾沿用原有服務／資料卷名稱。

首次試 A1 可選 **CPU、Bob · CPU、H.264、720p、Auto**，再根據量度結果調整。`CPU_PRESET=ultrafast` 可放入 `.env`；較慢 preset 會改變編碼運算及壓縮效率。Oracle [Ampere A1 係 ARM 平台](https://docs.oracle.com/en-us/iaas/Content/Compute/References/arm.htm)，但單路 1080p50／60 能否即時處理，取決於分配 OCPU、來源解碼、編碼、字幕同網絡，本包未喺 A1 實機測試。

CPU Compose 同原版一樣監聽 `0.0.0.0:8787`。新安裝未設定帳戶時，請先限制 8787 只供 VPN／管理來源，喺 Access control 開啟 Require sign in，並沿用 HTTPS 設定後才對外提供服務。

VPS 必須能連到你家中嘅 Tvheadend；`192.168.x.x` 並唔會自動跨互聯網可達。請透過現有 VPN／私人網絡提供 VPS 可達嘅 Tvheadend 地址，再喺 Connection settings 填寫。

### 在目標機器量度 CPU 轉碼速度

包內 **benchmark.py** 使用實際播放器嘅 CPU／音訊／HLS 轉碼命令。準備至少 30 秒、有代表性嘅本地電視 TS 錄影；此測試**唔開字幕**，唔計網絡延遲，開字幕後仍需實際播放驗證。

```sh
docker compose -f compose.cpu.yaml cp sample.ts harbour-tv:/tmp/sample.ts
docker compose -f compose.cpu.yaml exec harbour-tv python benchmark.py /tmp/sample.ts --seconds 30 --height 720 --deinterlacer bob --preset ultrafast
```

比較時可以改 `--deinterlacer yadif`／`bwdif`、`--height 1080`，或 `--fps 50`／`60000/1001`／`60`。正常使用 `--fps auto` 即按來源掃描及場率。輸出 `realtime_factor` 至少 1.0 才趕得上一條即時串流，亦需要留處理字幕、網絡波動及其他負載嘅餘量；短片結果唔等於長時間穩定性保證。暫存輸出測完會清理。

## v0.15 新功能

- **Menu → YOUR LIBRARY → CHANNEL TAGS** 列出全部可用 Channel Tag，同時顯示可見頻道數，可搜尋 Tag 名稱，再直接打開該分類。呢個清單唔受首頁 14 個快捷分類嘅數目限制。受限帳戶仍然只見到獲准頻道相關嘅 Tag。
- 頂部 **Programme guide**（或 Library 同名入口）打開獨立電視式 EPG：左邊係頻道，橫向係所選三小時內嘅節目；支援頻道／台號／節目名稱及內容搜尋、Tag、Favourites only，同每頁 30 台嘅分頁。搜尋範圍係所選三小時；改日期／時間即可搜尋其他時段。
- **Date** 同 **Time** 分開選擇，日期提供今日起七日；**Now** 返回目前半小時時段，Earlier / Later 每次移動半小時。頁面分別顯示現在時間及所選時間，所有日期、時間同時間軸統一採用 **Hong Kong time (UTC+8)**。當前時間有橙色直線；手機可以喺時間表內向左右捲動，頻道名稱固定喺左邊。
- 冇 EPG 嘅頻道仍保留，缺資料嘅時段顯示 **No program information**；上游連線失敗則獨立顯示錯誤，唔會當成冇節目資料。未來節目多少取決於 Tvheadend 已有嘅 EPG，唔會自行生成節目。
- 觀看中會收起頂部 Channel Tag 快捷列。右邊 **Channels** 入面嘅 Tag 下拉選單放喺 **Favourites** 旁邊；切去 **Programme guide** 就會顯示正在收睇頻道嘅全日節目表，亦可獨立揀日期。切換側欄及 Tag 篩選都唔會重開串流。下方 Now & next 嘅 **Full channel schedule →** 亦可直接打開呢個側欄。
- 點擊節目方格可以睇詳情；**Watch channel live** 只會加入該台目前直播，唔係重播或預播。隱藏頻道、帳戶授權、收藏及觀看設定沿用原有機制。

### 從舊版升級

解壓新版程式到原有 **harbour-tv** 部署資料夾，保留你現有 `.env`、資料卷及 HTTPS 憑證，然後喺同一資料夾執行 `docker compose up -d --build`。升級時請一併複製所有新檔案，包括 `epg.py`、`web/guide.js`、`web/guide-ui.js`、`web/player.js`、`benchmark.py` 及 Dockerfile；需要完整覆蓋程式，唔好只複製網頁。使用 HTTPS override 嘅部署繼續使用原本兩個 Compose 檔案啟動命令。無需改動 Tvheadend 認證規則。

後端以 [Tvheadend EPG API](https://docs.tvheadend.org/documentation/development/json-api/api-description/epg) 嘅 start/stop 重疊條件查詢時段，分頁讀取（每批 1,000，單次上限 20,000 個節目），避免預設 50 筆造成漏資料。超過上限會顯示錯誤，可用觀看側欄查單一頻道；唔會將截斷資料顯示成 No program information。EPG 共用快取最多四個時段、60 秒，手動 Refresh 可以重新讀取；回覆前再次套用目前帳戶及 Tag 權限。此接口只讀取 EPG，唔會建立錄影。

## Linux 上用 Docker Compose 啟動

需要 Docker Engine、Compose，同可以編碼 H.264 嘅 Intel GPU。先將成個 `harbour-tv` 資料夾複製去 Linux，喺資料夾入面執行：

```sh
cp .env.example .env
printf '\nRENDER_GID=%s\n' "$(stat -c %g /dev/dri/renderD128)" >> .env
docker compose up -d --build
```

之後喺同一網絡嘅 iPhone／電腦打開 `http://Linux主機IP:8787`。如果就係 Tvheadend 嗰部 Linux：`http://192.0.2.12:8787`。

第一個指令只應喺首次設定時執行；如已有 `.env`，保留原檔。如 Tvheadend 要登入，可以喺網頁 **Connection settings** 填寫帳戶／密碼。`.env` 嘅 `TVH_URL`、`TVH_USER` 同 `TVH_PASSWORD` 只作首次設定預設值；儲存後以網頁設定為準。支援 HTTP Basic／Digest（包括 SHA-256）。API 帳戶要可以讀取頻道、節目表同串流；現有帳戶權限不足會顯示 HTTP 錯誤。密碼只由後端使用，唔會傳到網頁或 FFmpeg 程序參數。

預設登入要求關閉，適合首次喺受信任家居網絡設定。可以喺 Access control 建立帳戶、啟用認證及設定 IP 網段免密碼；密碼登入同 Web App 安裝請配合可信任 HTTPS。外出觀看亦可經現有 VPN 回家。


## 從上一版升級

用新版檔案覆蓋原有 `harbour-tv` 資料夾內容，**保留原有 `.env`**，然後執行：

```sh
docker compose up -d --build
```

新版 Compose 改用 Linux `network_mode: host`，唔再用 port mapping；網頁仍然使用主機 8787 連接埠。請確認呢個連接埠未被其他服務佔用。呢份 Compose 係供 Linux GPU 主機使用。

重新整理瀏覽器，按右上角 **Connection settings**，輸入你希望使用嘅地址／帳戶。HTTP 401 表示 Tvheadend 拒絕咗該次 API 請求，請核對現有帳戶資料及權限；唔需要為此啟用匿名或 localhost 存取。

Docker Compose 會新增持久化資料卷 `harbour-tv-data`，設定檔以 0600 權限儲存。重新建立容器會保留設定。網頁/API 唔會讀回密碼；留空會保留同一地址及同一帳戶嘅已儲存密碼，勾選 **Remove saved password** 可清除。更換地址或帳戶時會清除未重新輸入嘅舊密碼，避免將佢帶去新目的地。儲存會中斷現有播放器。

**Test connection** 只測試頻道 API 同認證，唔會儲存、更改 Tvheadend 或啟動轉碼。你亦可以先儲存未能連線嘅地址，再稍後修正或重試。資料卷含連線憑證，唔好把佢加入 ZIP／版本庫。v0.11 新增 Harbour TV 自己嘅帳戶控制，設定方式見下文。

## 唔用 Docker

Python 3.10+、FFmpeg 及 FFprobe（包含 libx264、AAC、h264_vaapi）同適合 GPU 嘅 VAAPI 驅動就足夠，無 Python 第三方套件依賴。確保目前使用者對 render device 有讀寫權限。

```sh
TVH_URL=http://192.0.2.12:9981 ENCODER=vaapi python3 server.py
```

`server.py` 唔會自動讀取 `.env`；`.env` 由 Compose 讀取。原生執行嘅網頁設定預設儲存在程式資料夾 `data/connection.json`，亦可用 `DATA_DIR` 指定可寫目錄。原生執行時請用 shell 環境變數設定帳戶，唔好把密碼貼入對話或提交版本庫。

## 功能

- **Connection settings**：手動指定 HTTP／HTTPS 地址（可含反向代理路徑）、帳戶／密碼、測試連線及儲存。
- 頻道列表、搜尋、收藏（存在每部裝置嘅瀏覽器）。
- 載入目前帳戶有權存取嘅全部啟用頻道，以 Tvheadend 原有 Channel Tag 分類；支援多 Tag 歸屬、未分類、搜尋及收藏，唔再按台號推斷分類。
- 撳台即播、原生播放器、iPhone 行內及全螢幕播放。
- 而家／下一個節目；資料來自現有 EPG，每分鐘更新。
- 按來源偵測音軌數量，切換音軌會重新開台；已儲存嘅頻道會還原所選音軌，否則用第 1 音軌。後端會拒絕不存在嘅音軌。
- 每部裝置獨立播放工作階段。預設最多 3 個，按 Stop 或返回首頁會清理；網頁失聯約 60–70 秒後亦會清理。每個工作階段各自轉碼，暫無跨裝置共享轉碼。



## v0.14：TaoHub

網站改名 **TaoHub**，以白字 Tao＋橙底黑字 Hub 作字標，配黑底、橙色重點、方形搜尋列、橫排導覽同節目卡片。首頁、觀看頁、登入頁、離線提示、瀏覽器標題、帳戶訊息及 PWA 名稱／圖示一併更新；介面維持英文，頻道／EPG 保留來源語言。

**未獲准頻道對該帳戶隱藏**：首頁、搜尋、分類、收藏、最近觀看及節目表只顯示獲准頻道，無鎖住嘅佔位卡片。背景同步目錄變動，收回正在播放台嘅權限後會停止播放、清除舊節目資料並返回首頁。後端繼續拒絕未授權嘅播放、圖片、EPG、字幕／音軌及偏好請求；免登入來源依 Guest channel access 執行。

**直接覆蓋原部署升級**：下載 TaoHub ZIP，將裡面 `harbour-tv/` 嘅內容覆蓋原資料夾，保留 `.env` 同資料卷，執行 `docker compose up -d --build`。部署資料夾、Compose 服務 `harbour-tv`、資料卷 `harbour-tv-data`、帳戶、登入 cookie 及瀏覽器 storage key 沿用原識別，避免換名而連到空白資料卷。HTTPS 部署沿用原有兩個 `-f` 參數。新 PWA 公開快取會清理舊版公開 icons／離線頁快取；帳戶同媒體資料無加入快取。

以下歷史版本內嘅 Harbour TV 係改名前名稱，指同一套程式。

## v0.13：黑橙介面與未授權頻道隱藏

- 改為黑底／橙色重點、Harbour＋橙底 TV 雙色字標、方形搜尋列及節目縮圖卡片。上方橫排 **Home / Live channels / Favourites / Recently watched**，Channel Tag 列保留；首頁繼續按 EPG 顯示正在播嘅節目，頻道作來源。無 EPG 圖片時使用節目文字封面，無節目資料時用頻道名稱。
- 左側固定欄改為左上角 **Open menu** 抽屜，集中 Show / hide channels、Connection settings、Access control、Install app 同帳戶入口。管理員可由右上角齒輪直接開連線設定；較窄螢幕由選單進入頻道管理。選單支援關閉按鈕、背景點擊、Escape 同 Tab 焦點循環，開啟時背景不可操作。
- 桌面 4 欄節目卡片，較窄螢幕 3／2 欄，手機 1 欄；橫排導覽及 Tag 列可橫向捲動。登入頁、離線頁、PWA theme 同圖示使用相同黑橙風格。介面維持英文，廣播名稱及節目資料保留原文。
- **未獲准頻道對該帳戶直接隱藏**：首頁、直播列表、搜尋、EPG、收藏、最近觀看及 Channel Tag 數量都只使用該帳戶獲准資料；無灰色／鎖住嘅佔位卡片，亦唔計入 hidden 或分類數量。舊收藏及觀看歷史嘅頻道 UUID 唔會令未獲准台重新顯示。免密碼來源用 Guest channel access 規則。完整管理目錄仍只限管理員設定頁存取。
- **背景同步目錄變動**：可見頁面每 5 秒檢查該帳戶嘅目錄版本；Tvheadend 頻道資料本身約 30 秒快取，按 Refresh 可即時重新讀取。當已知 Tag 成員／權限改變，重新載入獲准列表、分類及節目資料。如正在播放嘅頻道已失去授權，會停止該次播放、清除舊節目名稱／EPG，並返回首頁；無需自行重新整理。切換回頁面時亦會檢查。只影響被封鎖台嘅資料變更唔會改變該帳戶嘅目錄版本。
- 沿用 v0.12 後端權限檢查，直接指定未獲准頻道 UUID 亦無法播放或讀取音軌、字幕、EPG、圖片及偏好。帳戶 Channel access 同全域 Show / hide channels 仍然分開管理；認證關閉時保持原有開放行為。

升級保留 `.env` 同資料卷，覆蓋全部新版檔案，執行 `docker compose up -d --build` 後重新整理。HTTPS 部署沿用 `-f compose.yaml -f compose.https.yaml`。登入帳戶、權限、收藏、播放偏好及共享頻道設定無需重建；媒體工具／ARIB patch 無變更。已安裝 Web App 可重新開啟載入新版頁面。

## v0.12：按帳戶、Channel Tag 及個別頻道設定觀看權限

在 **Access control → Accounts → 選擇帳戶 → Channel access** 設定。介面維持英文：

1. **All channels**：預設允許全部可用頻道，可在下面取消勾選個別台作例外封鎖。
2. **Selected tags and channels only**：只允許勾選嘅 **Allowed Channel Tags** 同手動允許嘅頻道，兩者取聯集。例如選「香港地面」Tag，再手動勾 NHK，就可以收睇該 Tag 加 NHK。
3. **手動排除優先**：Tag 入面嘅台亦可取消勾選，顯示 **Manually blocked**；即使同時符合其他 Tag 或有手動允許記錄，排除仍然優先。重新勾選會解除排除。其餘狀態顯示 **Allowed by tag / Manually allowed / Allowed by default / Not allowed**。
4. 支援頻道名／台號搜尋、Tag 篩選、**Allow filtered / Block filtered** 批量修改。**Reset manual choices** 會清除個別頻道嘅允許與排除記錄，保留目前模式同所選 Tags。頻道列表每次顯示 80 個，可 **Show more channels**；操作套用全部搜尋／Tag 結果。
5. 完成後按 **Add / update account** 加入草稿，最後 **Save access settings** 寫入伺服器。直接按 Save 亦會帶入目前編輯中嘅帳戶。取消或關閉視窗唔會套用草稿。儲存沿用 v0.11 行為：停止全部現有播放並使登入失效，使用者重新登入後讀取新權限。

**Selected 模式無揀任何 Tag 或頻道即全部禁止**，唔會誤當成允許全部。Tag 以 Tvheadend 原有 ID 保存；同一 Tag 嘅新成員會自動獲准，移走嘅台會失去 Tag 授權，除非有另一個允許 Tag 或個別授權。Tag／頻道名及台號改名唔影響 UUID 規則。Tvheadend 頻道資料有約 30 秒快取，可按 Refresh channels and guide 主動更新；後端以目前頻道成員判斷權限。

免密碼網段另有 **Guest channel access**，規則相同。登入帳戶用自己嘅規則；未登入／登出後嘅免密碼來源用訪客規則，唔沿用上次登入帳戶。因此要限制免登入收睇範圍，請一併設定訪客權限，或取消該網段免密碼。**Require sign in 關閉時不套用帳戶或訪客限制**，保持原有開放網絡行為。

權限由後端執行：首頁、列表、搜尋、收藏及最近觀看只收到獲准頻道；Tag 列表同 EPG 亦按獲准頻道篩選。直接用頻道 UUID 呼叫播放、音軌／字幕偵測、EPG 或播放偏好 API，未獲准會回 HTTP 403，唔會啟動轉碼。圖片網址綁定頻道及簽章，避免透過 imagecache ID 讀取未獲准頻道嘅節目圖片；原生 HLS 每次讀取亦檢查該次播放帳戶嘅現有頻道權限。更改 Tag 成員令播放失去授權後，伺服器停止提供新片段；已下載到裝置嘅緩衝畫面可能仍會播放片刻。

**Show / hide channels** 仍係全裝置同步嘅列表顯示設定；本版 **Channel access** 先係帳戶觀看權限。管理員嘅播放同樣受其頻道規則限制，但管理員可讀取完整頻道目錄及修改權限。呢層權限只控制 Harbour TV，唔會修改或取代 Tvheadend 自己嘅帳戶／網絡 ACL。

規則存在原有 `/data/access.json`，跟帳戶及資料卷保存。v0.11 帳戶／訪客未設頻道規則時預設 All channels；升級唔會自動封鎖現有帳戶。限制規則綁定設定時嘅 Tvheadend 地址，換另一個地址時先全部拒絕，避免同名 Tag／相同 UUID 意外套用；編輯該帳戶嘅 Channel access，按目前伺服器重新選擇後保存即可。原本無任何排除嘅 All channels 維持全部允許。找不到嘅舊頻道／Tag 記錄會保留並提示，唔會因此擴大權限。

保留 `.env` 同資料卷，覆蓋全部新版檔案（包括 `web/channel-access.js`），執行 `docker compose up -d --build` 後重新整理。HTTPS 部署沿用兩個 Compose `-f` 參數。媒體工具、ARIB patch、50／60fps、編碼參數及 PWA 功能沿用 v0.11。

## v0.11：Favourites、帳戶控制、每頻道設定及 Web App

- 頂部 **☆ Favourites** 同分類列快捷鈕可直接打開收藏節目；窄螢幕由分類列第一個 **☆ Favourites** 進入。收藏本身繼續存在目前瀏覽器。
- 側邊欄 **Access control**（或右上角帳戶按鈕 → **Access control**）管理 Harbour TV 帳戶。新安裝／舊版升級預設關閉登入要求，唔會替你建立預設密碼。先 **New account**，輸入 username／password、選 **Administrator**，調好上限，再 **Add / update account**。勾 **Require sign in**，最後 **Save access settings**。至少保留一個有密碼嘅啟用管理員。儲存會停止現有播放、使全部登入失效；使用新帳戶重新登入。
- 登入支援 **HTTP Basic**；網頁 `/login` 亦提供登入表格，交換為 12 小時 HttpOnly、SameSite=Strict cookie，唔把帳戶密碼保存到 localStorage。密碼以各自隨機 salt + PBKDF2-HMAC-SHA256（600,000 iterations）保存，網頁／API 唔會讀回密碼或 hash。登入狀態存在記憶體，重啟服務後要重新登入。舊帳戶嘅 New password 留空會保留密碼；填入新密碼即更新。
- **Networks that can watch without a password** 每行填 IP 或 CIDR，例如 `192.168.3.0/24`、`192.168.5.20/32` 或 IPv6 網段。留空代表啟用認證後全部裝置都要登入。免密碼來源使用 **Guest playback limits**，無管理員權限；同一來源 IP 共用訪客同時播放上限。免密碼網段內亦可由 **Sign in** 登入帳戶。
- **Reverse proxy settings** 預設留空，只按直接連線 IP 判斷。使用反向代理時，將實際代理來源 IP／CIDR 加入 **Trusted proxy IPs / networks**，並由代理覆寫 X-Forwarded-For／X-Forwarded-Proto。只有明確信任嘅代理才會使用 forwarded headers；處理多級代理時由右向左辨識第一個非信任來源。HTTPS 直連或受信任代理回報 HTTPS 時，登入 cookie 加 Secure。
- 每帳戶可設定最高 **video bitrate（kbps）／height（pixels）／fps／simultaneous streams／allowed codecs**；管理員同觀看帳戶都會套用。Viewer 只可觀看同儲存自己嘅收看設定，唔可改 Tvheadend 連線、全域頻道顯示／隱藏或其他帳戶。免密碼裝置用訪客上限。後端會限制實際轉碼，唔只係停用選單。超過 bitrate／解像度／fps 會下調；禁止嘅 codec、Original video 或超出同時播放數會拒絕。Bitrate 為影片 rate-control 上限，唔包含 AAC 音訊、封裝同網絡開銷，亦唔係逐封包／每秒總吞吐保證。最高解像度按輸出高度控制，仍保持 16:9 拉闊。
- **MAX_SESSIONS** 仍為整部伺服器上限，預設 3，實際並行數同時受帳戶上限限制；需要更多可修改 `.env` 後重建容器。認證關閉時不套用帳戶上限，保留原先可選 Original video 模式。啟用認證後停用 Original video，避免繞過轉碼限制。收聽電台仍使用 AAC 160 kbps，同樣計入同時播放數。
- **Playback settings → Maximum resolution** 可選 Source / account maximum、360p、480p、576p、720p、1080p、1440p、2160p；只縮細，唔會提升低解像度來源。iPhone / iPad 模式仍最多 720p／4Mbps，保留 **50／59.94／60fps**；帳戶 fps 上限較低時才進一步限制。50i 在 30fps 帳戶下用 25p，59.94i 用 29.97p，避免無需要嘅分數轉換。
- 改動 bitrate、解像度、codec、fps、音軌、字幕、encoder 或 compatibility 後，會自動保存**該頻道**設定。登入帳戶按 Tvheadend 地址＋頻道保存到伺服器，其他裝置登入同帳戶後，下一次揀該台會讀返設定；未登入／免密碼裝置按地址＋頻道保存在目前瀏覽器。每次切台先讀偏好及偵測音軌，再開始播放，唔會繼承上一台嘅設定。無效／已移除音軌回到第 1 軌，字幕回到 Off。當前播放唔會因另一裝置改偏好而突然重啟；下次揀台或重新載入頁面時讀返。**Reconnect** 保留目前選項。
- 全域顯示／隱藏頻道繼續跨裝置同步，由管理員修改；呢個係列表顯示設定；v0.12 嘅帳戶 Channel access 另行決定觀看權限。收藏／最近觀看仍在目前瀏覽器；今次跨裝置功能係每頻道播放參數。
- 原生 HLS 使用工作階段專用嘅隨機串流 URL，毋須 iOS 將 Basic Authorization 帶入每個片段；停止播放、閒置清理或改動 Access control 後 URL 即失效。登入後 API 工作階段按帳戶隔離。串流 URL 係該次播放嘅存取憑證，只應交畀你要使用嘅播放器。

### Web App／HTTPS

加入 manifest、192／512px app icons、Apple touch icon、standalone 視窗、安裝入口及離線提示。側邊欄 **Install app** 顯示目前可用嘅安裝方式；支援嘅桌面瀏覽器會顯示 **Install app** 按鈕。iPhone／iPad 用 Safari 開啟後，按 Share → **Add to Home Screen**。

**完整安裝需要可信任 HTTPS（localhost 開發例外）**；`http://192.0.2.12:8787` 呢類 LAN HTTP 地址唔符合安裝條件。Basic Auth 亦應透過 HTTPS 使用，因為 Basic 編碼本身唔會加密密碼。參考：[MDN PWA 安裝條件](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable)、[MDN HTTP Authentication](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Authentication)。直播需要網絡，唔提供離線收睇；Service Worker 只快取公開離線頁同 icons，唔快取登入後頁面、EPG、帳戶資料、API 或 HLS。

可沿用你現有可信任 HTTPS 反向代理，指向 Harbour TV HTTP 埠；如要 CIDR 免密碼，按上述方式設定代理信任來源。代理應允許 Authorization、Cookie、Range，同 HLS 檔案請求，唔好快取 `/api/` 或 `/hls/`。

亦可用隨附 `compose.https.yaml` 直接提供 HTTPS。先準備覆蓋你所用 hostname／IP、已受裝置信任嘅證書鏈及私鑰，兩個檔案要可由容器 uid 10001 讀取，於 `.env` 加入：

```dotenv
TLS_CERT_PATH=/absolute/path/server.crt
TLS_KEY_PATH=/absolute/path/server.key
```

```sh
docker compose -f compose.yaml -f compose.https.yaml up -d --build
```

之後使用 `https://你的主機名稱:8787`，同一埠會改為 HTTPS。原生 Python 執行則用 `TLS_CERT` 同 `TLS_KEY` 環境變數指定證書／私鑰。兩者必須同時設定。此版本唔會替你申請證書、改 DNS、信任自簽證書或開放路由器埠。

### 升級與資料

保留 `.env` 同 `harbour-tv-data` 資料卷，覆蓋**全部新版檔案**再 `docker compose up -d --build`。新增 `access.py` 同 Web App 檔案必須一齊複製；媒體工具及 ARIB patch 與 v0.10 相同，可沿用建置快取。用 HTTPS override 啟動嘅部署，升級時沿用兩個 `-f` 參數。

`/data/access.json` 保存帳戶 hash、網段同限制；`/data/playback-preferences.json` 保存每帳戶／Tvheadend／頻道偏好，均以 0600 原子寫入。原有 connection／channel-visibility 檔案保留；刪除或更改帳戶上限唔會改 Tvheadend 本身嘅帳戶或 ACL。保留相同 username 更新密碼會保留偏好；重新建立同名帳戶亦會使用該 username 嘅已存偏好。

如遺失 Harbour TV 管理員密碼，可喺 Linux 主機暫停服務，保留帳戶資料但關閉 Harbour TV 登入要求，再重新設定密碼。只應喺你控制嘅受信任網絡維護期間執行：

```sh
docker compose stop
docker compose run --rm --no-deps --entrypoint python3 harbour-tv -c "from access import Access, atomic_json; a=Access('/data'); a.config['enabled']=False; atomic_json(a.path,a.config)"
docker compose up -d
```

登入頁同播放功能屬 Harbour TV 自己嘅存取控制，**毋須亦唔會替 Tvheadend 開放 127.0.0.1／匿名訪問**。


## v0.10：YouTube 風格嘅節目首頁

- **首頁以 EPG 節目為主**：搜尋列、左側導覽、Channel Tag 分類按鈕及 16:9 卡片。每張卡片顯示而家播放嘅節目名稱、來源頻道、播出時間、LIVE 狀態同進度，點擊就加入該台當前直播。介面維持英文，廣播名稱及 EPG 保留原文。
- 預設 **Programme guide first**：有有效當前 EPG 嘅節目排前，再按台號排序；亦可選 **Channel number** 或 **Ending soon**。每個頻道顯示一張目前節目卡片，唔使用虛構觀看人數或推薦分數。已過期／未開始嘅節目唔會當成正在播。
- **Search programmes or channels**：同時搜尋目前節目名稱、簡介、頻道名稱及台號，可配合 Channel Tag。EPG 每分鐘更新；無 EPG 嘅台仍可由頻道卡片收睇。
- **節目圖片**：優先使用 Tvheadend EPG 嘅 imageStill／imageBackdrop／image／imagePoster，其次用頻道 icon；只支援已經由 Tvheadend imagecache 提供嘅 raster 圖片。無圖、無 imagecache、讀取失敗或外部圖片 URL 都會改用節目／頻道文字封面。圖片經後端現有認證讀取，瀏覽器唔需要知道 Tvheadend 密碼。參考：[Tvheadend EPG API](https://docs.tvheadend.org/documentation/development/json-api/api-description/epg)。
- 首頁只讀節目資料同圖片，唔會為縮圖啟動各個台嘅收視／轉碼。每次最多顯示 48 張卡片，按 **Show more programmes** 載入更多。
- **Favourites** 顯示收藏台目前節目；**Recently watched** 顯示最近成功播放嘅最多 50 個頻道，按最近收看排序。兩者保存在目前瀏覽器；最近觀看按 Tvheadend 地址分開。呢個係返回該台當前直播，唔係由上次節目時間繼續播放或回看。
- 點擊節目打開獨立觀看頁，右邊列出其他直播台；**Playback settings** 可展開編碼、bitrate、音軌、字幕同播放說明。50／59.94／60fps、4:3 拉闊、DVB／ARIB、電台及相容模式沿用。Home、側邊導覽或瀏覽器返回列表時會停止該次播放，釋放工作階段。
- **Show / hide channels** 保留喺頂部同側邊欄。伺服器共享隱藏設定同樣套用首頁、搜尋、Tag、收藏、最近觀看及觀看頁列表。
- 重新建立容器後重新整理所有瀏覽器。保留 `.env` 同原資料卷；無額外前端建置工具或第三方 JavaScript 套件要求。由 v0.9 升級時媒體建置來源及 ARIB patch 無變更，可沿用 Docker 快取。

## v0.9：16:9 拉闊、頻道管理及 ARIB 清屏修正

- **4:3 頻道自動拉闊至 16:9**：CPU／Intel、H.264／H.265、Standard／iPhone / iPad 相容模式共用。先按原座標疊加字幕，再將完整畫面水平拉闊，保留上下內容；例如 PAL 720×576、4:3 顯示嘅來源輸出為 1024×576、16:9。50／59.94／60fps 設定保留。轉碼輸出帶正確 16:9 比例，所以原生全螢幕及直接 HLS 播放亦會套用；Original video 保留原串流，只由網頁播放器拉闊。
- **Show / hide channels**：頂部同右邊頻道列表都有明顯按鈕；手機亦可以由頁頂打開。取消勾選即選擇隱藏，勾選即選擇顯示，最後按 **Save changes**。設定繼續由伺服器保存並同步所有裝置。管理視窗預先選用主列表目前嘅 Channel Tag，亦可改成 All tags 查看全部頻道。
- **ARIB 字幕清屏**：修正 FFmpeg 7.1.5 嘅 bitmap 解碼器忽略獨立 Clear Screen（CS）訊號嘅問題。收到 CS 時輸出透明字幕畫面，舊字幕立即按來源時間清走；來源指定嘅 TIME 持續時間仍然保留。只有 TIME、無 CS 嘅封包唔會誤清屏，亦唔會強行設定每句字幕幾秒後消失。
- Docker 建置會套用隨附 `patches/ffmpeg-arib-clear.patch`；上游對應處理見 [FFmpeg libaribcaption](https://github.com/FFmpeg/FFmpeg/blob/master/libavcodec/libaribcaption.c)。**必須覆蓋 Dockerfile、build-media.sh、patches/ 及其餘新版檔案，再執行 `docker compose up -d --build`**；單純重啟舊映像唔會更新解碼器。首次重新編譯媒體工具需要幾分鐘，保留 `.env` 同原資料卷。
- 原生部署亦需要已修正嘅 FFmpeg。可在 FFmpeg 7.1.5 原始碼目錄執行 `patch --batch --fuzz=0 -p1 < /path/to/harbour-tv/patches/ffmpeg-arib-clear.patch` 後重新編譯；沿用原來帶 libaribcaption 嘅配置，將 FFMPEG／FFPROBE 指向新工具。舊版 FFmpeg 只改網頁或 Python 唔會修正清屏。

## v0.8：跨裝置頻道設定及 50／60fps 相容模式

- **Playback compatibility → iPhone / iPad · 720p H.264**：iPhone、iPad（包括使用桌面 User-Agent 嘅 iPadOS）預設選用。H.264 Main、AAC-LC，最大 1280×720／60fps／4Mbps；**50i → 50p、59.94i → 59.94p、60i → 60p**，保留逐場反交錯，唔再減半。高於 30fps 使用 Level 3.2，30fps 或以下用 Level 3.1；`60000/1001` 保留分數值，逐行來源保留原生格率。較低 bitrate 仍會保留。完整影片及字幕先解碼／疊加，再縮放，所以 DVB／ARIB 仍可使用。想保留 1080p 或 HEVC，可改選 **Standard · Full quality**。
- 轉碼影片 H.264 同 HEVC 均使用 **fMP4 HLS**，由 FFmpeg 產生包含實際 CODECS、BANDWIDTH、RESOLUTION 等資訊嘅 master playlist。首播等候至少三個完整片段及 init 檔，提供約 6 秒以上嘅影片緩衝；準備時間會比舊版略長。AAC 固定 AAC-LC。音訊電台沿用 AAC HLS，Original video 沿用原 TS。
- 媒體檔支援 HTTP Range（206／416）及 HEAD。瀏覽器有原生 HLS 能力時優先使用；切台會重新載入來源。如果系統要求有聲播放權限，畫面提供 **Play stream** 按鈕，直接由點擊啟動播放。畫面停滯會提示，亦可按 **Reconnect** 重開當前台。
- 網頁 pagehide 唔再直接送出 Stop，避免原生播放／背景轉換時提早終止串流。明確 Stop、切台同伺服器閒置回收仍會清理工作階段。
- **Show / hide channels**：勾選顯示、取消勾選隱藏，可搜尋名稱／台號及按 Tag 篩選，用 **Show filtered／Hide filtered** 批量設定，最後按 **Save changes**。Cancel／關閉不儲存。所有頻道都隱藏後仍可由 Show / hide channels 恢復。
- 顯示設定改存喺 **Harbour TV 伺服器 `DATA_DIR/channel-visibility.json`**，同一 Harbour TV 伺服器嘅所有裝置共用。已開啟嘅前台網頁每 5 秒同步，返回頁面時亦會同步；新裝置或重新整理立即讀取最新設定。容器重建／伺服器重啟後仍會保留，請保留原有 `harbour-tv-data` 資料卷。不同 Tvheadend 地址各自保存設定；獨立部署嘅 Harbour TV 伺服器唔會互相同步。
- 設定同時被另一部裝置修改時，舊版本儲存會被拒絕，管理視窗載入最新選擇，請確認後再儲存。唔會修改 Tvheadend 或取消收藏；收藏仍然屬於各裝置。隱藏台唔會出現在主列表、搜尋、收藏及 Tag 數量中；正在播放嘅台可以繼續播放。呢個係顯示偏好，唔係頻道存取權限。
- 升級自 v0.7 時，舊瀏覽器嘅選擇唔會自動覆蓋共享設定。如該瀏覽器曾隱藏頻道，Show / hide channels 會提供 **Use this browser's previous choices**；按下後再 Save，即可將呢套選擇套用到全部裝置。清除瀏覽器資料唔會清除新版本嘅伺服器設定。
- 更新後重新整理網頁。可先在 iPad 選 iPhone / iPad 相容模式測試；實機卡首格嘅完整成因仍需以實機驗證，呢個版本唔宣稱已通過所有 iPadOS 裝置測試。

## v0.6：日本 ARIB STD-B24 字幕

- 揀日本電視頻道後，**Subtitles** 會偵測並列出 `Japanese · ARIB track …`。選取後由伺服器渲染，再燒入所選 H.264／H.265 影片；iPhone 同電腦瀏覽器唔需要另裝字幕解碼器。可選 Off 關閉；切換會重新建立串流。
- 使用 **libaribcaption bitmap** 渲染，保留來源位置、字色、背景、換行及解碼器支援嘅 DRCS／外字；唔係將字幕改成普通文字後統一放底部。ARIB 按影片實際尺寸建立畫布；DVB 繼續沿用 v0.5 嘅原字幕畫布縮放方式。
- 字幕解碼及渲染用 CPU，Intel GPU 負責原有影片編碼。Auto 仍支援日本 59.94i → 59.94p。**Original video** 模式唔支援燒錄字幕。
- Docker 映像加入 Noto CJK 日文字型，並從官方、固定 SHA-256 嘅來源建立 FFmpeg 7.1.5 + libaribcaption 1.1.2。**首次 `docker compose up -d --build` 需要下載及編譯，會比之前耐**；之後 Docker 可以沿用建置快取。請覆蓋新版 Dockerfile 同新增嘅 `build-media.sh`，保留 `.env` 同資料卷。
- 原生部署需要真正編譯咗 `--enable-libaribcaption` 嘅 FFmpeg；只有 `libaribb24` 嘅 ASS 文字解碼器唔適用於呢條 bitmap 燒錄路徑。`ffmpeg -hide_banner -decoders` 應列出 **libaribcaption**。亦需安裝日文字型，例如 Debian `fontconfig`、`fonts-noto-cjk`；可用環境變數 `ARIB_FONT` 指定字型 family 列表。
- 解碼器缺失時，ARIB 選項會顯示 Unavailable 並停用，提示重建映像；字幕 Off 嘅影片播放仍可使用。唔會因為偵測到 ARIB 而直接中止收睇。
- 頻道要有 ARIB 字幕軌，節目亦要實際傳送字幕封包先會顯示。暫未加入第二語言／字幕管理群組選擇；目前使用該字幕串流嘅預設群組，唔包括獨立 Superimpose 疊字功能。
- 官方參考：[FFmpeg libaribcaption](https://ffmpeg.org/ffmpeg-all.html#libaribcaption)、[libaribcaption](https://github.com/xqq/libaribcaption)。第三方版本及授權見 `THIRD_PARTY.md`。

## v0.5 修正及新增

- **DVB 字幕位置／大小**：字幕有自己嘅座標畫布，唔一定等於影片解像度。新版由同一次來源抽樣嘅字幕封包讀取 DVB Display Definition；無定義時使用 DVB 標準預設 720×576。先按字幕原畫布解碼，再將完整透明畫布縮放到影片尺寸，保留字幕原有座標及 display-window offset。唔再將字幕解碼畫布硬設成 1920×1080，亦唔會將字幕文字裁出後重新置中，所以廣播指定嘅其他位置仍會保留。
- 實測翡翠台係 1080i 影片配 720×576 字幕畫布；修正後字幕恢復到底部中央同正常大小。H.264／H.265、CPU／Intel 都共用此字幕處理。
- **Radio**：所有播放模式會先偵測來源。只有音訊嘅頻道自動輸出 AAC 160kbps／48kHz／雙聲道 HLS，唔會要求影片、fps、反交錯或 Intel GPU。網頁顯示電台名稱同黑色背景卡片，播放器提供播放／暫停／音量控制；Video codec／bitrate／fps 同字幕選項會停用。唔會生成或傳輸黑色影片，節省運算同頻寬。
- **Open audio feed (HLS)**：播放電台時提供純音訊播放清單連結，可以喺支援 HLS 嘅播放器使用。連結綁定目前播放工作階段；原頁停止播放或閒置回收後失效，唔係永久電台 URL。
- 初次開台及按 **Detect tracks** 會讀取短暫樣本；偵測快取 5 分鐘。DVB 畫布若在節目中途改變，重新 Detect tracks 再開台。

## v0.4 播放控制

- **Video bitrate**：0.5、1、2、3、4、6、8、10、12、16、20、30、40 Mbps。呢個係視訊目標碼率，唔包含 160kbps AAC 音訊及串流額外開銷。編碼器會按內容調整實際碼率，唔保證每秒固定；最高速率上限設為目標嘅 1.25 倍、buffer 為目標嘅 2 倍。CPU 同 Intel 模式都會套用設定。
- **Video codec**：H.264 或 H.265／HEVC。Intel 使用 `h264_vaapi`／`hevc_vaapi`；CPU 使用 `libx264`／`libx265`；H.265 CPU 模式用 ultrafast preset，減輕即時轉碼負荷，但運算需求仍較高。HEVC 使用帶 `hvc1` 標記嘅 fragmented MP4 HLS；H.264 在 v0.7 起亦改用 fMP4 HLS。DVB 燒錄字幕適用於兩者。
- H.265 需要 GPU 嘅 HEVC 編碼能力及瀏覽器嘅 HEVC 解碼能力；有 Intel GPU 唔代表一定支援 HEVC。介面會提示瀏覽器回報嘅支援狀況，播放失敗可改返 H.264，唔會偷偷更改編碼器或 codec。
- **Frame rate → Auto**（新預設）：讀取來源格率、field order 同短時間實際影格旗標。50i → 50p，59.94i → 59.94p，60i → 60p；25p、29.97p、30p、50p、59.94p、60p 等逐行來源保留原生格率。`30000/1001` 同 `60000/1001` 會保留分數值，唔會四捨五入成整數。自動偵測失敗時會提示改用手動格率。
- 首次 Auto 播放會有短暫偵測時間；字幕列表同 Auto 會共用一次偵測結果，快取 5 分鐘。按 **Detect tracks** 會重新偵測。來源節目中途改變格率／掃描方式時，按 Detect tracks 後重新開台，唔會喺同一串流中動態切換。
- **Channel tag**：分頁讀取全部可用頻道，保留每個頻道嘅所有 Tag ID，再從 Tvheadend 取得對應名稱。預設顯示全部頻道；選擇 Tag 可以篩選，亦可配合搜尋／收藏。原有 Tag 名稱保留原文。讀取 Tag 失敗時仍然提供頻道，並顯示錯誤提示。Refresh channels 會重新載入 Tag 同頻道。
- **Original video** 保留來源嘅 codec／bitrate／fps，停用上述轉碼控制及 DVB 燒錄。

更新方式不變：覆蓋程式檔案，保留 `.env` 同既有資料卷，再執行 `docker compose up -d --build`。連線設定會繼續使用。

## 50fps 反交錯及 DVB 字幕

- **Frame rate → 50 fps · Field-rate deinterlacing**（手動選項）：50 場／秒嘅 1080i 訊號用 BWDIF `send_field` 反交錯，每個場產生一格，輸出 1080p50。呢個係保留來源場時間資訊，唔係只重複 25fps 格數。25fps 原生逐行畫面唔會產生新嘅動作資訊。可選 25fps 降低處理負荷。
- CPU 同 Intel VAAPI 編碼均支援 Auto、25／29.97／30／50／59.94／60fps；Intel 模式嘅解碼、BWDIF 反交錯同字幕疊加仍由 CPU 處理，GPU 負責所選 H.264／HEVC 編碼。50fps 會比上一版用更多運算同頻寬，請喺目標機驗證流暢度。
- 揀頻道後會自動短暫讀取串流偵測 DVB 字幕軌，**Subtitles** 選單會列出來源提供嘅語言；亦可按 **Detect tracks** 重試。偵測結果快取 5 分鐘，更改 Tvheadend 連線後會清除。
- **Subtitles → Off／指定語言**：選擇 DVB bitmap 字幕後，伺服器按 DVB 原畫布解碼、縮放完整字幕畫布至影片尺寸後疊入影片，再編碼成所選 H.264／HEVC，適用於 iPhone Safari 同電腦播放器。切換、關閉字幕或切換 fps 都會重開串流，會有準備及緩衝時間。
- 語言名稱來自字幕 metadata。`CHI` 只標示 Chinese，唔假設佢一定係繁體；`CHS` 標示 Simplified。字幕是否出現視乎電視台有冇傳送對應字幕封包。
- **Original video** 保留原影像同來源格率，停用 fps 處理及字幕燒錄。已有字幕時改選 Original video 會將新增字幕設為 Off。
- 偵測需要 FFprobe；Docker 映像隨 FFmpeg 套件一併提供，原生執行可用 `FFPROBE` 指定路徑。每次初始偵測會短暫增加一個 Tvheadend 串流訂閱；最多同時兩個偵測。

本版支援 DVB bitmap 字幕，未加入 teletext、ARIB、OCR 或 WebVTT 軟字幕。來源畫面本身燒錄嘅字幕唔會被移除。

## 播放模式

1. **Intel GPU**：VAAPI H.264／HEVC 硬件編碼，AAC 立體聲，保留來源解像度，預設 Auto 格率、目標 8Mbps（可手動調整）。已測試嘅 1080i 翡翠台會轉成 1080p；較低解像度來源唔會放大。解碼及去交錯由 CPU 處理，並非整條管線 GPU 加速。
2. **CPU**：libx264／libx265 軟件編碼，方便排查 GPU 問題，CPU 負荷較高。
3. **保留原影像**：只重新封裝影像及將音訊轉 AAC。部分瀏覽器唔支援來源嘅隔行 H.264，呢個模式屬相容性測試。

全部輸出 HLS（2 秒目標片段），會有啟動及緩衝延遲。Safari 使用原生 HLS；其他支援瀏覽器用隨附嘅 hls.js 1.6.13，唔依賴外部 CDN。

## 限制同故障排查

- DVB 字幕以伺服器燒錄方式提供，唔係瀏覽器原生軟字幕／CC 軌。轉換字幕需要重啟串流；Original video 模式唔支援字幕燒錄。錄影管理／預約未加入。
- 顯示 Intel 模式唔代表 GPU 已驗證。檢查 `docker compose exec harbour-tv vainfo --display drm --device /dev/dri/renderD128`；應見到 H.264 編碼 `VAEntrypointEncSlice` 或 `VAEntrypointEncSliceLP`。GPU 世代／驅動仍需喺目標 Linux 機實測。
- 如果權限錯誤，確認 `.env` 入面 `RENDER_GID` 同 `stat -c %g /dev/dri/renderD128` 一致。多 GPU 主機需要按實際 render node 更改 compose device mapping 同環境變數。
- 較舊 Intel GPU 可以喺 `.env` 加 `LIBVA_DRIVER_NAME=i965`，再執行 `docker compose up -d --force-recreate`；先用 `vainfo` 確認適用驅動。
- `docker compose logs --tail=100` 查看應用程式日誌。轉碼器詳細錯誤保存在容器 `/tmp/harbour-tv-*/<工作階段ID>/encoder.log`，工作階段清理後會刪除。錯誤出現時先讀日誌，再按停止。
- 聲道冇聲：先試第 1 聲道。較高編號可能不存在。
- 節目表缺資料唔會阻止直播。節目時間以香港時間顯示。
- 冇畫面：先轉 CPU 模式；若 CPU 正常而 Intel 失敗，就集中檢查 GPU／VAAPI。程式唔會偷偷切去 CPU。

## 驗證方法

`python3 -m unittest discover -s tests -v` 會檢查本機後端嘅輸入驗證、HLS 路徑、工作階段清理同請求來源檢查，唔會連真實 Tvheadend。

建立過程另有連到你提供嘅 Tvheadend 做串流驗證。請參考同資料夾嘅 `VALIDATION.md`，分清楚已測試項目同需喺 Linux／iPhone 測試嘅部分。

## 第三方

`web/vendor/hls.min.js`：hls.js 1.6.13，Apache-2.0 授權，見 `web/vendor/hls.LICENSE`。Docker 會從 Debian 套件來源安裝 FFmpeg 同 VAAPI 驅動。

Docker 使用 Debian 完整功能 Intel 驅動套件（含 non-free 元件），以涵蓋硬件編碼。[Intel 驅動說明](https://github.com/intel/media-driver#build-options)、[Debian 驅動說明](https://wiki.debian.org/HardwareVideoAcceleration)。


### v0.24.2 — Japanese receiver settings

BML calendar methods use Japan Standard Time (Asia/Tokyo) inside the isolated frame; UTC timestamps, stream timing and the main programme guide are unchanged. The menu’s **Data broadcast settings**, also available as **Receiver settings** beside the Remote tab, saves a seven-digit Japanese postal code and an ARIB residence area on this browser/device. Leading zeroes are preserved; a hyphen is accepted. Unset fields remain unset. Saving reloads an active BML receiver without restarting video. Location fields are supplied only to the sandboxed broadcast page.

The prefecture and 12-bit region fields use [ARIB STD-B10 Annex G and Table D-2](https://www.arib.or.jp/english/html/overview/doc/6-STD-B10v4_6-E2.pdf), including the Hokkaido and island variants. They are not JIS prefecture numbers. Region-specific services still depend on the broadcaster’s carousel content.

Validation: JST local calendar/constructor/parse/setter tests preserve UTC epochs and pass with host TZ=Asia/Hong_Kong and TZ=UTC, including midnight/year rollover. Receiver normalization covers Tokyo (14 / 0xAAC), Chiba (13 / 0x1C7), invalid input, and leading-zero postal codes.


### v0.24.3 — mobile data remote and audio clock continuity

On phones, **d Data** opens a floating remote beneath the sticky 16:9 player; the header becomes compact while the remote is open. In landscape the remote sits beside the picture. Direction, OK, Back and colour keys are immediately available; number keys expand separately. Closing the popup leaves data broadcasting active. Desktop controls remain in the sidebar and return there after a viewport resize. The watching tab and shortcut are named **d Data**. The About TaoHub menu icon is a vector eight-point Bethlehem star.

AAC output now uses `aresample=48000:async=1000:first_pts=0` for all video codecs and radio, preserving the common input clock while filling gaps with real samples. This does not add a fixed audio delay. The integration regression injects a 350 ms audio PTS gap: baseline output retains the gap, while the corrected AAC timeline has no gap larger than 0.01 ms and contains additional audio packets. hls.js retains only 30 seconds of played back buffer.

The original six-minute NTV VAAPI / bob H.264 live diagnostic showed audio/video segment-end differences of 2.67–17.33 ms without accumulating encoder drift. A real iOS/Android device reproducer is still needed to confirm whether the clock-continuity correction resolves the reported late audio; the synthetic regression is not evidence of a complete mobile-device fix. Do not advertise the device issue as conclusively resolved. Restart playback after updating to use the new encoder command.

Mobile layout verified in browser frames at 390×660 portrait and 740×390 landscape, including page scrolling, popup dismissal without stopping BML and desktop restoration. These are browser layout tests, not physical-device orientation tests.


### v0.24.4 — landscape page shortcut and BML paint fallback

The mobile **d Data** popup includes a **Landscape** button. It selects and remembers **Landscape page full screen · Data visible**, then opens the page player from the tap gesture. This rotates the page’s player content on a portrait viewport while retaining BML. It does not claim to change the iPhone’s OS orientation or override native video rotation policy. Native fullscreen remains separately selectable.

The isolated BML bundle now races its animation-frame callbacks with a 100 ms fallback timer. web-bml awaits a frame before loading documents and inside `browser.unlockScreen`; skipped frame callbacks could otherwise leave BML stuck even after the server reports carousel reception. Normal callbacks clear their timer and execute only once. Main-page animation timing is unchanged. Startup/runtime errors from the sandbox are shown in the remote status, and reception is distinguished from waiting for the BML page to load.

The fallback unit test covers suspended paint, normal paint, a late duplicate callback and cancellation. A local browser fixture intentionally disables all native iframe animation-frame callbacks; NTV BML still loaded, resized the video plane, and responded to its Red key. This is a targeted reproducer, not physical iPhone verification. The real iPhone report remains to be confirmed after updating.

The deployed Linux container also passed injected audio-gap validation for both H.264 and HEVC: maximum deviation from a continuous 1024/48000-second AAC packet clock was 0.0007 ms. This verifies the clock-gap repair; it does not prove the reported mobile lip-sync problem is fully resolved.
