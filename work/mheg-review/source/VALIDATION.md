# Search & EPG searchable channel filter and Default DVR profile — 2026-12-29 (v0.32.30)

## Scope

- Added reusable authenticated `web/channel-picker.js` (registered in `server.py`) supporting channel number matching (NFKC + leading-zero stripping), channel name search, Simplified/Traditional Chinese cross-script folding (reusing `web/zh-variants.js`), keyboard navigation, clear button, safe `composedPath()` outside-click handling, dark/`hello` themes, and inline mobile dropdown layout.
- Integrated searchable channel filter into `#/search` (`web/search.js`, `web/search-ui.js`, `web/index.html`, preserving legacy `?ch=` URL bookmarks) and `#/guide` (`web/guide.js`, `web/guide-ui.js`, `web/index.html`), syncing options dynamically with tag/favourites/visibility filters and passing exact `channel=<id>` to `/api/guide/search`.
- Fixed non-default DVR profile selection: `order_dvr_profiles()` in `recordings.py` moves Tvheadend's built-in Default profile (blank name, or named fallback `Default` / `(default profile)` / `Default Profile`) to index `0`; `defaultProfileUuid()` in `web/recordings.js` selects it across Instant record, Record program, new/EPG-seeded entries, Autorec, and Time Record even when upstream reorders profiles. Added S/T Chinese folding to DVR modal channel search.
- Added `"Channel"` and `"Clear channel filter"` entries in `web/locales.js`; bumped asset query tags to `?v=chfilter-20261229`, SW cache to `taohub-public-chfilter-20261229`, and displayed version to `v0.32.30`.

## Verified locally

Run from `work/mheg-review/source/`:

- `python3 -m unittest discover -s tests` → **433 tests OK (8 existing optional skips)** in `81.269s` (including new `test_default_profile_ordered_first` and `/channel-picker.js` `401`/`200` auth checks).
- All **29** `tests/*.cjs` Node suites (including new `test_channel_picker.cjs`, updated `test_guide.cjs`, `test_search.cjs`, `test_dvr_ui.cjs`, `test_service_worker.cjs`) → **passed**; all **36** `web/*.js` (`node --check`) → **passed**; `bash -n install.sh` → **passed**; `python3 -m unittest discover -s tools/tests` → **20/20 OK**.

## Remaining / host rollout

- Host rollout to active `8787` instances proceeds immediately after Release publication. Physical mobile visual checks remain pending.

# Intel VAAPI DVB subtitle dynamic-canvas fix — 2026-12-28 (v0.32.29)

## Findings & scope

- Reproduced on a live `1920×1080` Hong Kong DVB broadcast feed with Intel VAAPI (`ffmpeg 7.1.5-taohub-arib-clear-2`):
  - When opening probe packets carried no DVB subtitle packet, `track['canvas']` stayed `None` and `command()` omitted `-canvas_size:s:N` (preserving late-arriving `1920×1080` HD subtitles).
  - Without `-canvas_size`, FFmpeg's `sub2video` started with empty `1920×1080` frames and dynamically switched to `720×576` when an SD (no-DDS) DVB subtitle packet arrived.
  - Feeding `[0:s:N]format=bgra,hwupload` directly into `hwupload` did not rescale/reallocate the VAAPI surface pool, copying the `720×576` frame unscaled into the top-left corner (observed `192×108` bbox `(29, 52, 44, 54)` instead of bottom-center `(76, 96, 117, 102)`).
- Fixed `server.py` (`command()`) to scale the sparse subtitle stream on CPU before upload (`[0:s:N]scale={out_w}:{out_h}:flags=bilinear,setsar=1,format=bgra,hwupload`). Verified on the same live Intel VAAPI stream: both `canvas=None` and `canvas=720x576` produced identical bottom-center bbox `(76, 96, 117, 102)`. Main video remains entirely on VAAPI GPU (`scale_vaapi` + `overlay_vaapi`, no `hwdownload`).
- Updated `tests/test_dvb_gpu.py`, added `test_late_sd_dvb_prescaled_bgra_matches_explicit_canvas_geometry` in `tests/test_dvb_interleave_media.py`, bumped `web/sw.js` (`taohub-public-dvb-vaapi-20261228`), `tests/test_service_worker.cjs`, and `web/index.html` (`v0.32.29`).

## Verified locally

Run from `work/mheg-review/source/` (Node via bundled runtime binary):

- `python3 -m unittest discover -s tests` → **432 tests OK (8 existing optional skips)** in `80.647s` (including new synthetic late-SD dynamic-canvas media test).
- All **28** `tests/*.cjs` Node suites → **passed**; all **35** `web/*.js` (`node --check`) → **passed**; `bash -n install.sh` → **passed**; `python3 -m unittest discover -s tools/tests` → **20/20 OK**.

## Remaining / not deployed

- Host deployment to active `8787` instances is pending user request. Physical device visual confirmation of the fixed live broadcast stream remains pending after deployment.

# 10 new 1920×1080 backgrounds (`159.jpg`–`168.jpg`) & v0.32.27/v0.32.28 rollout — 2026-12-24 (v0.32.28)

## Scope

- Added 10 individually cropped `1920×1080` progressive RGB JPEGs (`159.jpg`–`168.jpg`, total `168`, EXIF/GPS stripped) and recorded focal centers, crop boxes, and SHA256 hashes in `web/backgrounds/photo-import.json`; visually inspected all 8 cropped 3:2 frames (`161.jpg`–`168.jpg`).
- Updated `web/backgrounds.js`, `web/backgrounds/README.md`, `photo-build/README.md`, `tests/test_photo_backgrounds.py`, `tests/test_backgrounds.cjs`, `web/index.html` (`?v=sd1m-20261224b`, `v0.32.28`), `web/sw.js` (`taohub-public-sd1m-20261224b`), and `tests/test_service_worker.cjs`.

## Verified locally

- `PYTHONPATH=tests python3 -m unittest test_photo_backgrounds test_transcoding test_server` → **70/70 OK** (`1` skip).
- All **28** `tests/*.cjs` Node suites (including `test_backgrounds.cjs` asserting `168` files) → **passed**; all **35** `web/*.js` (`node --check`) → **passed**; `bash -n install.sh` → **passed**; `tools/tests` → **20/20 OK**.

## Deployed & verified hosts (`home`, `C`, `NAS`, port `8787` instances only)

- Built offline candidate images with verified 19-file SHA256 payloads (carrying both `v0.32.27` 480p 1 Mbps HQ presets and the 10 new backgrounds).
- Candidate checks passed `test_photo_backgrounds` and `test_transcoding` on `home` (`18/18` + `sd_smooth_h264`, `sd_low_h264`, `sd_smooth_hevc` VAAPI OK), `NAS` (`18/18`), and `C` (`17/18`; only the unconfigured `arib-router` env error in bare `docker run`).
- Stopped-data backups, Compose overlay activation (`compose.sd1m-photos-v03228.yaml`), and post-checks succeeded on `home` (`data_preserved=14`), `C` (`data_preserved=13`), and `NAS` (`data_preserved=4`), with `running 0`, `runtime_preserved=true`, `media_unchanged=true`, `others_unchanged=true`, `http=200`, `anon=401`, and `bg168_anon=401`.
- All `5` external HTTP/Tailscale HTTPS endpoints verified serving `root=200`, `anon_mgmt=401`, and `/sw.js` with `taohub-public-sd1m-20261224b`.

## Remaining / unverified

- Real-broadcast 1 Mbps visual quality and physical device playback confirmation for `sd_smooth` / `sd_low` remain pending.

# 480p 25/30fps & 480p 50/60fps 1 Mbps HQ playback presets — 2026-12-24 (v0.32.27, local only)

## Scope

- Added `sd_smooth` (`480p 50/60fps · 1 Mbps HQ`) and `sd_low` (`480p 25/30fps · 1 Mbps HQ`) across `access.py`, `server.py`, `web/index.html`, `web/app.js`, `web/locales.js`, `web/sw.js`, `tests/test_service_worker.cjs`, `tests/test_transcoding.py`, and `tests/test_server.py`.
- Both presets cap resolution at `854×480`, bitrate at `1000 kbps`, and audio at `96 kbps` AAC, use HQ scaling (`scale_vaapi=...:mode=hq` / CPU `lanczos`), B-frames (`-bf 2` on VAAPI; translation still forces `-bf 0`), `-quality 1` for auto `h264_vaapi`, adaptive quantization (`-aq-mode 2` / `:aq-mode=2`) and `fast`/`veryfast` auto presets on CPU, and a 3-second VBV buffer. Both support `h264` and `h265`, reject `copy`, and preserve explicit global presets and account limits.
- Pre-checked VAAPI encoding flags across all three active Intel hosts (`home`, `C`, `NAS`): `h264_vaapi` (`-bf 2 -quality 1`, `scale_vaapi=...:mode=hq`) and `hevc_vaapi` (`-bf 2`) passed `rc=0`; `h264_vaapi` / `hevc_vaapi` fMP4 HLS test passed on `home` (`has_b_frames=1`, `854×480`, `50/1`).

## Verified locally

Run from `work/mheg-review/source/`:

- `python3 -m unittest discover -s tests` → **431 tests OK (8 existing optional skips)** in `94.808s`, including real FFmpeg fMP4 HLS checks for `sd_low` (`854×480 @ 25/1 fps`) and `sd_smooth` (`854×480 @ 50/1 fps`), PAL/NTSC/progressive frame-rate mapping, account limit clamping, VAAPI/CPU flags, translation `-bf 0` override, and explicit global preset preservation.
- All **28** `tests/*.cjs` Node suites → **passed**; all **35** `web/*.js` (`node --check`) → **passed**; `bash -n install.sh` → **passed**; `tools/tests` → **20/20 OK**.

## Remaining / not deployed

- Not deployed to `home`, `C`, or `NAS` yet (awaiting user request). Real-broadcast 1 Mbps visual quality and device playback confirmation remain pending.

# DVB subtitle timing/canvas fixes, 1seg & High quality H.264 presets — 2026-12-24 (v0.32.26)

## Findings & scope

- Audited the supplied Windows `.bat` script: `-pre_buffer_queue_size 500` and `-sync_start_time` do not exist in `ffmpeg 7.1.5-taohub-arib-clear-2` or local FFmpeg `8.0.1` and are not passed.
- Diagnosed two real root causes on a finished Hong Kong DVB recording (`Host C`) and synthetic HD FFmpeg `7.1.5` tests:
  - 14/14 DVB subtitle PES packets arrived `-0.434s` to `-0.914s` behind video, and recordings previously bypassed `dvb_interleave_command()`.
  - Forcing `-canvas_size:s:0 720x576` when opening packets held no subtitles dropped 100% (`0/30` active frames) of late-arriving `1920×1080` HD DVB subtitles below `y=576` on both CPU `overlay` and VAAPI `overlay_vaapi`. Omitting `-canvas_size` rendered `30/30` active HD frames at bottom-center and matched real no-DDS SD bbox `(51, 79, 109, 85)` identically.
- Updated `server.py`, `recordings.py`, `access.py`, `web/index.html`, `web/app.js`, `web/locales.js`, `web/sw.js`, and tests (`test_dvb_interleave.py`, `test_dvb_interleave_media.py`, `test_server.py`, `test_recordings.py`, `test_transcoding.py`, `test_service_worker.cjs`).
- Added `hq` (`High quality · H.264`, High profile, Lanczos on CPU, `>=16 Mbps` / `256k` AAC) and `oneseg` (`1seg`, H.264 Main Level `3.1`, `320×180`, `15 fps`, `350 kbps` / `64k` AAC) compatibility presets; both enforce account limits and reject `copy` mode.

## Verified locally

Run from `work/mheg-review/source/`:

- Full Python suite (`python3 -m unittest discover -s tests`): initial run had 4 expectation mismatches (`canvas=None`, `kwargs['max_height']`, `recordings.TRACKS` cache reuse in subtest) while both new real media tests (`test_late_hd_dvb_without_forced_canvas_renders_and_recording_interleave_syncs` and `test_oneseg_and_hq_produce_expected_media`) passed immediately; fixed tests and reran `PYTHONPATH=tests python3 -m unittest test_recordings test_server` → **70/70 OK** (`1` skip) -> **430** total tests (`8` existing optional skips).
- All **28** `tests/*.cjs` Node suites → **passed**; all **35** `web/*.js` (`node --check`) → **passed**; `bash -n install.sh` → **passed**; `tools/tests` → **20/20 OK**.

## Deployed & verified hosts (`home`, `C`, `NAS`, port `8787` instances only)

- Built offline candidate images from each host's existing image with verified 7-file SHA256 payloads.
- Inside all three production candidate containers (FFmpeg `7.1.5`): `test_dvb_interleave`, `test_dvb_interleave_media`, `test_dvb_gpu`, `test_transcoding`, `test_access`, and non-`lavfi` `test_recordings` passed (only the expected production `--disable-avdevice` `lavfi` test errors and unbundled `arib_fixture.py` import occurred).
- Real Intel VAAPI `h264_vaapi` checks passed on all three hosts (`home`, `C`, `NAS`): `VAAPI_1SEG` (`320×180 @ 15 fps`, `350k`, Main `L3.1`) and `VAAPI_HQ` (`1920×1080 @ 50 fps`, `16000k`, High).
- Stopped-data backups, Compose overlay activation (`compose.dvb-presets-v03226.yaml`), and post-checks succeeded on `home` (`data_preserved=14`), `C` (`data_preserved=13`), and `NAS` (`data_preserved=4`), with `running 0`, `runtime_preserved=true`, `media_unchanged=true` (pre-backup verified), `others_unchanged=true`, `http=200`, `anon=401`, and all `5` external HTTP/Tailscale HTTPS endpoints passing (`root=200`, `anon_mgmt=401`).
- Deployed Host `C` recording interleaver check on the real 24 MB DVB recording slice reduced packet skew from `-0.434s..-0.914s` to `min=-0.118s, max=0.039s` (`13` packets).

## Remaining / unverified

- Short synthetic fixtures and 24 MB recording slices do not prove 5+ minute real-channel lip-sync or live-broadcast caption-generation delay; user/friend broadcast playback confirmation remains pending.
- Interactive browser checks of the new `1seg` and `High quality · H.264` presets on physical devices remain pending.

# Fix `#search-suggest` closing on scope button click — 2026-12-23 (v0.32.25)

## Scope

- Updated `web/search-ui.js` to stop click propagation on scope pills and suggestion rows and check `composedPath()` / `form.contains(e.target)` inside the `document` outside-click handler so re-rendering `#search-suggest` no longer closes the popover.
- Replaced curved `border-left` on rounded `.search-suggest-row.rec-recording` / `.rec-scheduled` with crisp `box-shadow: inset 3px 0 0` and subtle red/green tints in `web/style.css`.
- Bumped `?v=suggest-fix-20261223`, `v0.32.25`, and SW cache `taohub-public-suggest-fix-20261223` (`web/index.html`, `web/sw.js`, `tests/test_service_worker.cjs`).

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- Interactive headless Chrome test against real `server.py` (`1280×800`, real mouse clicks via CDP `Input.dispatchMouseEvent`) typing `珠江`:
  - Clicking `Upcoming`, `On now`, `Channels`, `All`, `Upcoming` in sequence kept `#search-suggest` open with the expected active pill every time.
  - Visually inspected screenshot: crisp straight green inset bar on scheduled row `101 珠江新闻` with `● Scheduled` badge.
  - Clicking a programme row opened `#programme-dialog`; clicking `Search "珠江" in Upcoming` navigated to `#/search?q=%E7%8F%A0%E6%B1%9F&scope=upcoming`; clicking outside `#search-form` dismissed `#search-suggest`.
- `test_guide.py` → **19/19 OK**; all **28** `tests/*.cjs` Node suites → **passed**; all **35** `web/*.js` files (`node --check`) → **passed**; `bash -n install.sh` → **passed**; `tools/tests` → **20/20 OK**.

## Deployed & verified hosts (`home`, `C`, `NAS`, port `8787` instances only)

- Staged 5-file rollout (`web/search-ui.js`, `web/style.css`, `web/index.html`, `web/sw.js`, `tests/test_service_worker.cjs`): candidate Node checks (`test_search.cjs`, `test_guide.cjs`, `test_service_worker.cjs`, `test_i18n.cjs` + `node --check web/search-ui.js`) passed on all three hosts.
- Backups, activation, and post-checks succeeded on `home` (`settings_preserved=14`), `C` (`settings_preserved=13`), and `NAS` (`settings_preserved=4`), with `payload_hashes=5`, `runtime_preserved=true`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`, and `/tmp` staging cleaned up.
- All `5` external HTTP/Tailscale HTTPS endpoints verified serving HTTP `200` and `/sw.js` with `taohub-public-suggest-fix-20261223`.

## Remaining / unverified

- Physical desktop and mobile browser confirmation after cache refresh remains pending for the user.

# Simplified / Traditional Chinese cross-script Search — 2026-12-23 (v0.32.24)

## Scope

- Added single-source canonical BMP folding table `web/zh-variants.js` (2,981 entries derived from pinned `opencc-python-reimplemented==0.1.7`, Apache-2.0; full NOTICE + license saved in `licenses/OpenCC-Apache-2.0.txt`, provenance recorded in `THIRD_PARTY.md`) and Python loader/expander `zh_search.py`.
- Updated `epg.py`, `server.py` (including authenticated `/zh-variants.js`), `web/search.js` (`normalize()` and code-point-mapped `highlightParts()`), `Dockerfile`, `Dockerfile.cpu`, `Dockerfile.system-ffmpeg`, `web/index.html` (`?v=zh-search-20261223`, `v0.32.24`), `web/sw.js` (`taohub-public-zh-search-20261223`), and `tests/test_service_worker.cjs`.
- Explicitly left recording creation/editing, Autorec, Time Record, and DVR channel pickers (`recordings.py`, `web/recordings.js`) untouched per user scope.

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- Headless Chrome screenshots against real `server.py` (`1280×800` desktop) visually inspected:
  - `#/search?q=凤凰` matched Traditional `鳳凰衛視中文台` and highlighted `鳳凰` in original Traditional characters (`overflow=false`).
  - `#/search?q=圣诞` matched Traditional `聖誕特別音樂會` and `聖誕電影之夜` with `<mark>聖誕</mark>` highlighting (`overflow=false`).
  - `#search-suggest` typing `圣诞` showed both Traditional upcoming programmes with `<mark>聖誕</mark>`.
- Full Python suite (`python3 -m unittest discover -s tests`): initial run had 2 assertion/Dockerfile misses (sorted alternation order in the new test and `zh_search.py` missing from `Dockerfile.cpu` / `Dockerfile.system-ffmpeg`), both fixed; reruns of `test_guide.py` (**19/19 OK**) and `test_synology_installer.py` (**8/8 OK**) passed cleanly (`426` total, `8` existing optional skips).
- All **28** `tests/*.cjs` Node suites → **passed**.
- All **35** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.439s.

## Deployment status & remaining / unverified

- **Not yet deployed** to `home`, `C`, or `NAS` (all three active `8787` hosts remain on `v0.32.23`); awaiting explicit user authorization to deploy.
- Real Tvheadend EPG regex matching and physical desktop/mobile browser checks remain pending after deployment.

# Recording & Scheduled status indicators across Search and EPG — 2026-12-23 (v0.32.23)

## Scope

- Updated `server.py` (normalized `dvrState`/`dvrUuid` in `event()`, `GUIDE_CACHE.clear()` on `POST /api/recordings/manage`) and `recordings.py` (preserved positive `broadcast` ID on permitted `entry` rows).
- Added `matchEventStatus`, `matchChannelRecording`, `statusForEvent`, and `statusForChannel` in `web/recordings.js`, and wired admin startup sync and `onStateChange` badge refreshes across `guide`, `searchUI`, and Watch Now & Next in `web/app.js`.
- Added red pulsing `● REC` / `● Recording now` vs emerald green `● Scheduled` / `● Scheduled to record` badges and accent borders/tints in `web/guide-ui.js`, `web/search-ui.js`, `web/app.js`, `web/style.css` (Classic + Hello themes), and `web/locales.js` (`zh-Hant` / `ja`).
- Bumped `?v=rec-badge-20261223`, `v0.32.23`, and SW cache `taohub-public-rec-badge-20261223` (`web/index.html`, `web/sw.js`, `tests/test_service_worker.cjs`), and added tests in `tests/test_guide.py` and `tests/test_dvr_ui.cjs`.

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- Headless Chrome screenshots against real `server.py` (`1280×800` desktop Classic & Hello themes, `390×844` mobile) visually inspected:
  - `#guide-view` timeline and EPG full search list clearly distinguish red pulsing `● REC` / `● Recording now` and emerald green `● Scheduled` / `● Scheduled to record` programmes; stale `dvrState` on an unmatched channel was cleared by the authoritative admin DVR list.
  - `#search-suggest` popover shows `● REC` on recording channels and active live programmes, and `● Scheduled` on scheduled upcoming programmes.
  - `#/search?q=NHK` SERP shows red `Recording now` channel card and distinct red/green programme cards with zero horizontal overflow (`390/390` on mobile for both Search and Guide).
- `python3 -m unittest discover -s tests` → **425 tests passed** in 75.829s (**8 skipped**: existing optional real-media/dependency skips).
- All **28** `tests/*.cjs` Node suites → **passed**.
- All **34** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.465s.

## Deployed & verified hosts (`home`, `C`, `NAS`, port `8787` instances only)

- Bundled `v0.32.22` (live upcoming search suggest preview) and `v0.32.23` (recording status badges) into a single 13-file staged rollout preserving each host's existing Compose overlays, media binaries, environment, and data volumes:
  - Candidate checks passed inside isolated containers on all three hosts (`72` Python tests, `2` expected production FFmpeg lavfi skips; `5` Node suites: `test_dvr_ui.cjs`, `test_search.cjs`, `test_guide.cjs`, `test_service_worker.cjs`, `test_i18n.cjs`).
  - Backups, activation, and post-checks succeeded on `home` (`settings_preserved=13`), `C` (`settings_preserved=13`), and `NAS` (`settings_preserved=4`), with `payload_hashes=13`, `runtime_preserved=true`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`, and `/tmp` staging cleaned up.
  - All `5` external HTTP/Tailscale HTTPS endpoints verified serving HTTP `200`, `/sw.js` with `taohub-public-rec-badge-20261223`, and `/locales.js` with `Recording now` / `錄影中` / `已預約錄影`.

## Remaining / unverified

- Physical desktop and mobile browser confirmation after cache refresh remains pending for the user.

# Live upcoming preview inside top search suggestions — 2026-12-23 (v0.32.22)

## Scope

- Updated `web/search-ui.js` to run a `250ms` debounced `GET /api/guide/search` preview directly inside `#search-suggest` (bounded 20-entry `30s` cache, race protection, deduplication against **On now** rows, SERP cache priming, up to `5` upcoming rows with `<mark>` highlights and **See all {count} upcoming programmes →** footer, clicking opens `#programme-dialog`).
- Updated `web/style.css` (`.search-suggest-badge.upcoming`, `.search-suggest-status` for classic & hello themes), `web/locales.js` (`zh-Hant` / `ja`), `web/index.html` (`?v=gsearch-20261223c`, `v0.32.22`), `web/sw.js` (`taohub-public-gsearch-20261223c`), and `tests/test_service_worker.cjs`.

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- Headless Chrome screenshots & interaction check against real `server.py` (`1280×800` desktop and `390×844` mobile) typing `"聖誕"`:
  - Visually inspected both screenshots: all `3` upcoming programme rows rendered directly inside `#search-suggest` with amber-bordered channel badges (`81`, `81`, `11`), `<mark>` highlights, local-timezone timestamps, and `overflowX=0`.
  - Clicking the first upcoming row opened `#programme-dialog` for `聖誕特別音樂會` with admin DVR buttons (`Record once`, `Create Autorec…`).
- `python3 -m unittest discover -s tests` → **424 tests passed** in 78.138s (**8 skipped**: existing optional real-media/dependency skips).
- All **28** `tests/*.cjs` Node suites → **passed**.
- All **34** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.631s.

## Deployment status & remaining / unverified

- **Not deployed** to `home`, `C`, or `NAS` in this turn (source committed and released on GitHub only; awaiting explicit deployment request).
- Physical desktop/mobile browser confirmation remains pending after deployment.

# Fix `.global-search` CSS selector leak in `#search-suggest` — 2026-12-23 (v0.32.21)

## Scope

- Scoped `.global-search input` and `.global-search button` rules in `web/style.css` to direct children (`.global-search>input`, `.global-search>button`, `.global-search>button:hover`) so topbar submit button styles no longer leak onto `#search-suggest` pills or suggestion rows, and set `.search-suggest` border to `#3f3f3f`.
- Bumped `/style.css?v=gsearch-20261223b`, `#tao-version` and `.about-version` to `v0.32.21` in `web/index.html`, and SW cache to `taohub-public-gsearch-20261223b` in `web/sw.js` and `tests/test_service_worker.cjs`.

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- Headless Chrome screenshots against real `server.py` (`1280×800` desktop and `390×844` mobile) visually inspected: `#search-suggest` pills (`29px` tall, `11px` font), full-width action row (`355px` desktop / `348px` mobile, dark background, `overflowX=0`), channel rows, and `#/search` Search Result Page render cleanly with no leaked button styling.
- `python3 -m unittest discover -s tests` → **424 tests passed** in 76.592s (**8 skipped**: existing optional real-media/dependency skips).
- All **28** `tests/*.cjs` Node suites → **passed**.
- All **34** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.499s.

## Deployed & verified hosts (`home`, `C`, `NAS`, port `8787` instances only)

- Per-host candidate image checks (`home`, `C`, `NAS`): `tests/test_service_worker.cjs`, `tests/test_search.cjs`, and `tests/test_i18n.cjs` **passed** on each host.
- Post-activation container verification (`home` `settings_preserved=13`, `C` `settings_preserved=13`, `NAS` `settings_preserved=4`):
  - `runtime_preserved=true`, `payload_hashes=4`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`.
- External HTTP/HTTPS checks across all 5 endpoints (LAN + Tailscale for `home` and `C`, LAN for `NAS`):
  - HTTP `200` on `/`, `/sw.js` (`taohub-public-gsearch-20261223b`), and `/style.css?v=gsearch-20261223b` (`.global-search>button`).
  - HTTP `401` on anonymous `/api/me`, `/api/guide/search`, `/search.js`, and `/search-ui.js`.

## Remaining / unverified

- Confirm updated popover appearance on physical iPhone Safari / desktop browser after refreshing cached assets.

# iOS guide time input fix & Google-style search page — 2026-12-23 (v0.32.20)

## Scope

- Updated `epg.py` and `server.py` (`guide_search_params`, optional `from`/`to` epoch bounds and filter-only `GET /api/guide/search`, keeping `guide_search_query` backward-compatible, ACL/revision checks, and authenticated `/search.js` + `/search-ui.js` static routes).
- Added pure UMD model `web/search.js` and DOM controller `web/search-ui.js`; exposed `detail` and `jumpTo` in `web/guide-ui.js`; wired `#/search` routing, `#search-suggest`, `#search-view`, and sidebar link in `web/index.html` and `web/app.js`.
- Fixed iOS Safari `<input type="time">` / `date` / `datetime-local` right-edge overflow and switched mobile `.guide-toolbar` (`<= 600px`) to a 2-column CSS Grid in `web/style.css`; styled `#search-suggest` and `#search-view` for both `classic` and `hello` themes.
- Updated `web/locales.js` (`zh-Hant` / `ja`), bumped asset query tags to `?v=gsearch-20261223`, SW cache to `taohub-public-gsearch-20261223` (`tests/test_service_worker.cjs`), displayed version to `v0.32.20`, and added `tests/test_search.cjs` plus new tests in `tests/test_guide.py`.

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- `python3 -m unittest discover -s tests` → **424 tests passed** in 98.739s (**8 skipped**: existing optional real-media/dependency skips).
- All **28** `tests/*.cjs` Node suites (including new `tests/test_search.cjs`) → **passed**.
- All **34** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.943s.
- Headless Chrome against real `server.py` (mocked Tvheadend upstream) across `320×568`, `360×780`, `375×812`, `390×844`, `430×932`, `768×1024`, `1280×800` × `classic` / `hello`:
  - `#guide-time` stayed strictly inside `.guide-toolbar` with `38px` matching height and `overflowX=0` on all **14/14** checks.
  - `#search-suggest` opened cleanly within viewport bounds (`overflowX=0`) on all **14/14** checks.
  - `#/search` rendered channel cards, highlighted programme results (`<mark>`), and inline `Custom time…` inputs strictly inside `.gsearch-filters` (`overflowX=0`) on all **14/14** checks.
  - Verified non-admin/guest saw `0` DVR buttons; authenticated admin at `375×812` saw all **5** direct recording buttons (`● Instant record`, `● Record once`, `↻ Create Autorec…`) with `overflowX=0`.

## Deployment status & remaining / unverified

- **Not deployed** to `home`, `C`, or `NAS` in this turn (source committed and released on GitHub only; awaiting explicit deployment request).
- Physical iPhone Safari verification of the fixed `<input type="time">` control and touch ergonomics on `#search-suggest` / `#/search` remains pending after deployment.

# Mobile responsive layout fixes — 2026-12-22 (v0.32.19)

## Scope

- Updated `web/style.css` (removed duplicate `html[data-theme=hello] .epg-search-badge.on-air` rule; changed `#timezone-dialog` to `overflow: auto` with inline `.dvr-channel-menu`; tightened mobile `.topbar`, `#open-timezone-top`, `.language-control`, `.guide-toolbar .guide-scope-label`, `#recordings-view .browse-heading`, `.dvr-panel-toolbar`, and `<= 600px` inline `.dvr-channel-menu` / `16px` search inputs; preserved BML Tokyo time, MHEG-5 Hong Kong time, UTC epochs, and `tao-gags.js`).
- Bumped `/style.css?v=mobile-layout-20261222`, `#tao-version` and `.about-version` to `v0.32.19` in `web/index.html`, and SW cache to `taohub-public-mobile-layout-20261222` in `web/sw.js` and `tests/test_service_worker.cjs`.

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- Headless Chrome multi-viewport & theme audit (`320×568`, `360×780`, `375×667`, `375×812`, `390×844`, `430×932`, `768×1024`, `1280×800` × `classic` / `hello` with admin controls visible): **16/16 checks passed** (`wrapped=[]`, `clipped=[]`, `topbarOverlapsNav=false`, `overflowX=0` on Home/Guide/Recordings/Watch/`data-remote-open`, balanced `.guide-scope-label`/`#guide-tag` widths at `375px`, stacked `#recordings-view .browse-heading` at `<= 600px`, `#timezone-dialog` `overflow: auto` with inline static `.dvr-channel-menu` and no bottom/horizontal clipping).
- `python3 -m unittest discover -s tests` → **422 tests passed** in 75.627s (**8 skipped**: existing optional real-media/dependency skips).
- All **27** `tests/*.cjs` Node suites → **passed**.
- All **32** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.450s.

## Deployed & verified hosts (`home`, `C`, `NAS`, port `8787` instances only)

- Per-host candidate image checks (`home`, `C`, `NAS`): `tests/test_service_worker.cjs` and `tests/test_i18n.cjs` **passed** on each host.
- Post-activation container verification (`home` `settings_preserved=13`, `C` `settings_preserved=13`, `NAS` `settings_preserved=4`):
  - `runtime_preserved=true`, `payload_hashes=4`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`.
- External HTTP/HTTPS checks across all 5 endpoints (LAN + Tailscale for `home` and `C`, LAN for `NAS`):
  - HTTP `200` on `/`, `/sw.js` (`taohub-public-mobile-layout-20261222`), and `/style.css?v=mobile-layout-20261222` (`v0.32.19: Mobile responsive fixes`).
  - HTTP `401` on anonymous `/api/me`, `/api/timezone`, and `/api/recordings`.

## Remaining / unverified

- Headless Chrome mobile viewport testing does not replace physical iPhone Safari / Android Chrome verification (touch ergonomics, virtual keyboard resizing, OS orientation lock, and safe-area insets).

# Linux IANA timezone switcher, admin default & timezone-aware DVR — 2026-12-21 (v0.32.18)

## Scope

- Added `timezone_settings.py` (standard-library `zoneinfo` validation, auto-DST `zone_info`/`local_to_epoch`/`convert_rule_times`, revisioned `timezone.json` persistence, 60-second `list_timezones()` bucket cache).
- Wired `GET /api/timezone`, `POST /api/timezone`, `POST /api/timezone/defaults`, and authenticated `/timezone.js` in `server.py`; updated `epg.py` (`guide_range` with optional `tz` and 25h fall-back DST single-channel day support); updated `recordings.py` (`server_timezone`, authoritative `start_local`/`stop_local` and rule/weekday conversion, plus `_server_timezone(app)` stub fallback); added `timezone_settings.py` to `Dockerfile`, `Dockerfile.cpu`, and `Dockerfile.system-ffmpeg`.
- Added `web/timezone.js` and integrated timezone switching & live refresh across `web/index.html`, `web/style.css`, `web/locales.js`, `web/guide.js`, `web/guide-ui.js`, `web/app.js`, and `web/recordings.js` (including searchable **Timezone** selector and live preview in Recording, Autorec, and Time Record modals). BML (Tokyo), MHEG-5 (Hong Kong), UTC epochs, and `tao-gags.js` remain unchanged.
- Added `tests/test_timezone.py`, `tests/test_timezone.cjs`, and bumped `sw.js` cache to `taohub-public-tz-20261221` (`tests/test_service_worker.cjs`).

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- `python3 -m unittest discover -s tests` → **422 tests passed** in 74.534s (**8 skipped**: existing optional real-media/dependency skips).
- `PYTHONPATH=tests python3 -m unittest test_timezone test_dvr_management` → **21 tests passed** in 1.064s (down from 23.351s before caching `list_timezones()`).
- All **27** `tests/*.cjs` Node suites → **passed** (including `tests/test_timezone.cjs` verifying winter/summer DST offsets, `zonedEpoch`, `convertRuleClock`, and 23h/25h guide day boundaries).
- All **32** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.444s.

## Deployed & verified hosts (`home`, `C`, `NAS`, port `8787` instances only)

- Per-host candidate image tests (`home`, `C`, `NAS`):
  - Python candidate suite (`test_timezone`, `test_guide`, `test_dvr_management`, `test_access`, `test_recordings`): **75 tests OK (skipped=2)** on each host (`home` `17.968s`, `C` `17.613s`, `NAS` `18.997s`).
  - Node candidate suites (`tests/test_timezone.cjs`, `tests/test_guide.cjs`, `tests/test_dvr_ui.cjs`, `tests/test_service_worker.cjs`, `tests/test_i18n.cjs`): **passed** on each host.
- Post-activation container verification (`home` `settings_preserved=13`, `C` `settings_preserved=13`, `NAS` `settings_preserved=4`):
  - `runtime_preserved=true`, `payload_hashes=19`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`.
- External HTTP/HTTPS checks across all 5 endpoints (LAN + Tailscale for `home` and `C`, LAN for `NAS`):
  - HTTP `200` on `/`, `/sw.js` (`taohub-public-tz-20261221`), and `/locales.js` (containing `預設顯示時區` and `既定の表示タイムゾーン`).
  - HTTP `401` on anonymous `/api/me`, `/api/timezone`, `/api/timezone/defaults`, and `/timezone.js`.

## Remaining / unverified

- Interactive real-browser testing of `#timezone-dialog` and cross-timezone live Tvheadend Autorec / Time Record creation remains pending.

# Full-schedule EPG programme search & 13 new backgrounds — 2026-12-21 (v0.32.17)

## Scope

- Added `GET /api/guide/search` (`epg.py`, `server.py`) with bounded upstream search caching (`limit<=500`), regex escaping (`escape_tvh_regex`), multi-token channel+title fallback (`filter_search_events`), zero-grant upstream skip, shared-cache isolation, and post-read connection/principal revision re-checks.
- Added search scope selector (**All upcoming programmes** / **This time window**) and chronological `.epg-search-list` results in `web/index.html`, `web/guide.js`, `web/guide-ui.js`, `web/style.css`, and `web/locales.js` (including **Show in timeline** jump and existing detail/record actions).
- Added 13 user-supplied photos cropped individually to 16:9 and resized with Lanczos to `1920×1080` progressive RGB JPEG (empty EXIF) as `web/backgrounds/146.jpg`–`158.jpg` (total `158`). Visually inspected all 6 cropped 3:2 photos (`147.jpg`, `148.jpg`, `150.jpg`, `151.jpg`, `154.jpg`, `155.jpg`) and refined `148.jpg` focal `cy` to `0.455` so both the tallest streetlight arm and red taxi fit cleanly.
- Updated `web/backgrounds.js`, `web/backgrounds/photo-import.json`, `web/backgrounds/README.md`, `photo-build/README.md`, `web/sw.js` (`taohub-public-epg-search-20261221`), `tests/test_service_worker.cjs`, `tests/test_backgrounds.cjs`, `tests/test_photo_backgrounds.py`, `tests/test_guide.py`, and `tests/test_guide.cjs`.

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- Full suite `python3 -m unittest discover -s tests`: **416 tests run** in 84.124s (**8 skipped**; 1 failure in the new `test_search_rechecks_connection_and_principal_revision` fixture where `viewer`'s `tags` were left empty between assertions). After restoring `tags=['hk']` in `tests/test_guide.py`:
  - `PYTHONPATH=tests python3 -m unittest test_guide test_photo_backgrounds` → **16 tests passed** in 2.852s (`OK`).
- All **26** `tests/*.cjs` Node suites → **passed** (including `23 guide assertions passed` and 158-photo verification in `tests/test_backgrounds.cjs`).
- All **31** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.692s.

## Remaining / unverified

- Live Tvheadend multi-day `title` + `fulltext=1` search response behaviour and interactive browser rendering remain to be tested against a real Tvheadend instance.
- Active live hosts (`home`, `C`, `NAS`) have **not** been deployed with `v0.32.17` yet; deployment awaits explicit user request.

# Searchable DVR channel dropdown CSS layout fix — 2026-12-19 (v0.32.16)

## Scope

- Fixed three layout issues in `web/style.css` inside `#dvr-manager` reported from a real-browser screenshot:
  - Replaced Flexbox on `.dvr-channel-options` with `display: block; max-height: 220px; overflow-y: auto; overflow-x: hidden` and set `display: block; min-height: 34px` on `.dvr-channel-option` so long channel lists scroll cleanly without compressing rows.
  - Raised selector specificity to `dialog .dvr-channel-search:not([type=checkbox])` (and matching `html[data-theme=hello]` override) so global `dialog input:not([type=checkbox])` rules no longer inflate padding/font size or push the focus ring out of `.dvr-channel-menu`.
  - Aligned `.dvr-form>.dvr-field` and `.dvr-form>.dvr-field>label` margins with sibling `dialog label` rows.
- Bumped `/style.css?v=dvr-search-20261219b`, `sw.js` cache `taohub-public-dvr-search-20261219b`, displayed version `v0.32.16`, and `tests/test_service_worker.cjs`.

## Verified locally

Run from `work/mheg-review/source/`:

- `python3 -m unittest discover -s tests` → **411 tests passed** in 85.465s (**8 skipped**: existing optional real-media/dependency skips).
- All **26** `tests/*.cjs` Node suites → **passed**.
- All **31** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).

## Deployed & verified hosts (`home`, `C`, `NAS`, port `8787` instances only)

- Per-host candidate image tests (`home`, `C`, `NAS`):
  - Python candidate suite (`test_dvr_management`, `test_recordings`, `test_access`, `test_tvh_profiles`): **69 tests OK (skipped=2)** on each host (`home` `26.594s`, `C` `25.971s`, `NAS` `29.864s`).
  - Node candidate suites (`tests/test_dvr_ui.cjs`, `tests/test_service_worker.cjs`, `tests/test_i18n.cjs`, `tests/test_recording_playback.cjs`): **passed** on each host.
- Post-activation container verification (`home` `settings_preserved=13`, `C` `settings_preserved=13`, `NAS` `settings_preserved=4`):
  - `runtime_preserved=true`, `payload_hashes=4`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401`, and `/app/web/style.css` verified containing `.dvr-channel-options{display:block` and `min-height:34px`.
- External HTTP/HTTPS checks across all 5 endpoints (LAN + Tailscale for `home` and `C`, LAN for `NAS`):
  - HTTP `200` on `/` and `/sw.js` (`taohub-public-dvr-search-20261219b`), HTTP `401` on `/api/me`, `/api/recordings/manage`, `/api/recordings/settings`, `/recordings.js`.

## Remaining / unverified

- Visual confirmation in the user's browser (hard refresh / reload after service worker update) remains pending.

# Searchable channel selector in recording forms — 2026-12-19 (v0.32.15)

## Scope

- Replaced the plain channel `<select>` UI in **Recording settings**, **Autorec settings**, and **Time Record settings** (`web/recordings.js`) with a searchable channel picker supporting channel number (with leading-zero and `NFKC` full-width normalization), channel name, multi-token filtering, exact/prefix ranking, `All channels` in Autorec, keyboard navigation (`ArrowDown` / `ArrowUp` / `Enter` / `Escape`), and safe `textContent` rendering while retaining the hidden `#dvr-channel` `<select>` for form submission.
- Fixed `openAddModal()` in `web/recordings.js` to capture `previousSource = source` before updating `source`, ensuring cached DVR state reloads after switching Tvheadend sources.
- Updated `web/style.css`, `web/locales.js`, `web/sw.js` (`taohub-public-dvr-search-20261219`), `web/index.html` (`?v=dvr-search-20261219`, `v0.32.15`), `tests/test_service_worker.cjs`, and expanded `tests/test_dvr_ui.cjs`.

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- `python3 -m unittest discover -s tests` → **411 tests passed** in 83.238s (**8 skipped**: existing optional real-media/dependency skips).
- All **26** `tests/*.cjs` Node suites → **passed** (including expanded searchable channel dropdown coverage in `tests/test_dvr_ui.cjs` and cache assertion in `tests/test_service_worker.cjs`).
- All **31** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.752s.

## Remaining / unverified

- Real-browser visual layout and touch interaction inside `#dvr-manager` (desktop Chromium/WebKit and mobile viewports) remain to be checked interactively.
- Active live hosts (`home`, `C`, `NAS`) have **not** been deployed with `v0.32.15` yet; deployment awaits explicit user request.

# Original TS default and instant standby VLC launch — 2026-12-17 (v0.32.14)

## Scope

- Changed default **Open in VLC** stream format from transcoded HLS to **Original TS · No transcoding (all tracks · default)** (`ts`), while keeping **Transcoded HLS** selectable and restricted accounts automatically forced to HLS.
- Added instant standby `PassthroughSession` creation via `POST /api/vlc-session` (live TV & recordings) without running `ffprobe` or FFmpeg, plus transparent `replace` adoption in `POST /api/play` and `POST /api/recordings/play` if the user remains in TaoHub.
- Updated `web/vlc.js`, `web/index.html`, `web/app.js`, `web/locales.js`, `web/sw.js` (`taohub-public-vlc-ts-20261217b`), and unit/frontend tests (`tests/test_vlc.py`, `tests/test_vlc.cjs`, `tests/test_service_worker.cjs`).

## Verified locally

Run from `work/mheg-review/source/` (unless noted otherwise):

- `python3 -m unittest discover -s tests` → **411 tests passed** in 82.794s (**8 skipped**: existing optional real-media/dependency skips).
- All **26** `tests/*.cjs` Node suites → **passed**.
- All **31** `web/*.js` files (`node --check`) → **passed**.
- `bash -n install.sh` → **passed** (exit `0`).
- From repository root: `python3 -m unittest discover -s tools/tests` → **20 tests passed** in 0.656s.

## Deployed & verified hosts (`home`, `C`, `NAS`, port `8787` instances only)

- Per-host candidate image tests (`home`, `C`, `NAS`):
  - Python candidate suite (`test_vlc`, `test_access`, `test_recordings`, `test_tvh_profiles`): **62 tests OK (skipped=2)** on each host (two expected `lavfi` skips in production FFmpeg).
  - Node candidate suites (`tests/test_vlc.cjs`, `tests/test_service_worker.cjs`, `tests/test_i18n.cjs`, `tests/test_recording_playback.cjs`): **passed** on each host.
- Post-activation container verification (`home` `settings_preserved=13`, `C` `settings_preserved=13`, `NAS` `settings_preserved=4`):
  - `runtime_preserved=true`, `payload_hashes=10`, `media_unchanged=true`, `other_instances_unchanged=true`, `http=200`, `anonymous_management=401` on all three hosts.
- External HTTP/HTTPS checks across all 5 endpoints (LAN + Tailscale for `home` and `C`, LAN for `NAS`):
  - HTTP `200` on `/` (login shell), `/sw.js` (`taohub-public-vlc-ts-20261217b`), and `/locales.js` (containing updated `zh-Hant` and `ja` labels).
  - HTTP `401` on `/api/vlc-session`, `/api/recordings`, `/api/recordings/settings`, `/vlc.js`, and `401`/`404` on fake `/ts/.../stream.ts`.

## Remaining / unverified

- End-to-end playback inside physical desktop/mobile VLC clients using default Original TS mode for live channels and recordings remains to be verified on real user devices.

# Original TS / stream passthrough for Open in VLC — 2026-12-17 (v0.32.13)

1. Local verification after final edits:
   - `python3 -m unittest discover -s tests` (in `work/mheg-review/source/`, after all Python edits): `410` tests OK (`8` optional-dependency skips). Updated `tests/test_vlc.py` verifies live TV `/stream/channel/<id>?profile=pass` passthrough, recording `/dvrfile/<id>` HTTP `Range` (`206`) passthrough & invalid `416` rejection, stopping FFmpeg transcoding (`passthrough=True`), session-scoped token isolation, restricted viewer exclusion (`raw_url` omitted & `/ts/` `404` before upstream), `tvh_profiles.rewrite_urls`, and Linux launcher acceptance of `.ts` links.
   - All `26` `tests/*.cjs` Node suites passed (including `tests/test_vlc.cjs` mode persistence / early readiness / Android `video/mp2t` Intent / restricted fallback / app handoff slice and `tests/test_service_worker.cjs`), all `31` `web/*.js` syntax checks passed, and `bash -n install.sh` passed.
   - `python3 -m unittest discover -s tools/tests`: `20` tests OK.
2. Unverified / remaining checks:
   - Interactive live TV and recording playback in physical VLC desktop (Windows/macOS/Linux), iOS (`vlc-x-callback`), and Android (`intent:`) apps and host container deployment remain unexercised until user-confirmed rollout.

# Recording playback fix and live recording controls — 2026-12-17 (v0.32.12)

1. Local test suite in `work/mheg-review/source/` (after final application edit):
   - `python3 -m unittest discover -s tests`: `408` tests OK (`8` optional-dependency skips). Covers bounded HTTP-range DVB subtitle probing with timeout fallback (`test_dvb_subtitle_canvas_uses_bounded_pipe_and_falls_back_on_timeout`), `GET`/`POST /api/recordings/settings` admin ACL & `409` revision checks, shared `tvh_profiles.py` propagation, and `DvrSettings` validation (`1`–`1440`, default `30`).
   - All `26` `tests/*.cjs` Node suites passed, including `tests/test_dvr_ui.cjs` (live instant/program recording triggers, default duration label, recording settings dialog, EPG record button, guest/viewer isolation) and `tests/test_service_worker.cjs`.
   - `node --check web/*.js` and `bash -n install.sh` passed.
2. Offline candidate image verification across active port `8787` instances (`home`, `C`, `NAS`):
   - `120` targeted Python tests OK (`5` skipped: `2` `lavfi` test skips because production FFmpeg lacks `lavfi`, plus `3` existing optional dependency skips), `tests/test_dvr_ui.cjs` passed, and `tests/test_service_worker.cjs` passed on all three hosts.
3. Live container and endpoint checks (`home`, `C`, `NAS`):
   - Post-activation runtime/mount/env/media/setting checks passed (`runtime_preserved=true`, `media_unchanged=true`, unrelated containers including `8788` untouched), `/api/recordings`, `/api/recordings/manage`, and `/api/recordings/settings` returned JSON `401` when anonymous, and `/sw.js` served the updated cache tag.
   - Read-only `recordings.source_tracks(..., refresh=True)` completed without timeout (`0.72s` on `home`, `2.12s` on a `翡翠台` recording with `3` subtitle tracks on `C`, `1.04s` on `NAS`), and `recordings.start` on `C` reached `ready=True, error=None` in `8.54s` before stopping cleanly.
   - Interactive live recording actions and Recording settings modal flows in a physical mobile/desktop browser remain unexercised end-to-end against a live Tvheadend server (covered locally by unit and DOM tests).

# DVR tabs and API hardening — 2026-12-17 (v0.32.11)

- Full workspace Python suite (`python3 -m unittest discover -s tests`): 405 tests run,
  OK with 8 existing optional dependency/media skips. New unit tests verify
  `entry_category` (`upcoming`, `finished`, `failed`, `removed` including TVH
  `completedError`/`completedWarning`/`File missing`), malformed/null numeric field
  handling in `catalogue()`, and clean 403 error translation while retaining private-field
  redaction and signed-in admin checks.
- All 26 Node `.cjs` suites, `node --check web/*.js`, and `bash -n install.sh` pass.
  Updated `tests/test_dvr_ui.cjs` verifies Finished Recordings as the default view,
  all 6 Tvheadend-style tabs for signed-in admins, EPG `fromEpg()` editor seeding,
  cross-source write protection, LAN guest sign-in notice, and signed-in viewer
  isolation; `tests/test_service_worker.cjs` verifies the updated cache key
  `taohub-public-dvr-20261217b`.
- All three active `8787` hosts (home, C, NAS) were prepared offline from their existing
  media images, passed 117 candidate Python tests (5 intentional production-image
  skips) plus `tests/test_dvr_ui.cjs` and `tests/test_service_worker.cjs`, backed up
  with stopped `/data` archives and saved JSON hashes, and passed post-activation checks:
  HTTP 200 on `/`, JSON 401 on anonymous `/api/recordings` and `/api/recordings/manage`,
  identical runtime/mount/device/environment/media-executable hashes, all 14 payload
  SHA256 hashes inside `/app/`, unchanged unrelated containers (including the secondary
  instance), external HTTP/Tailscale HTTPS checks, and read-only live TVH classification
  checks (`upcoming`, `finished`, `failed`, `removed`, `autorec`, `timerec`) on each
  host's configured TVH server.
- Browser layout rendering on physical phones and native Android TV DVR controls remain
  unverified.

# DVR management — 2026-12-17 (v0.32.10)

- Full workspace Python suite:404 tests, OK with8 existing optional dependency/
  media skips. All26 Node suites, web JavaScript syntax and both installer shell
  syntax checks pass. New DVR tests cover role/guest denial before upstream,
  source mismatch, revoked channel grants, malformed input, profile validation,
  stale revisions, stable playback counters, bounded/paginated catalogue reads,
  private-field redaction and distinct cancel/file-remove/entry-delete behavior.
- Live home TVH tests use uniquely named diagnostic objects only: single entry,
  Autorec and Time Record creation, profile selection, enable/disable, comment
  edits and deletion round-trip correctly. A dedicated temporary DVR profile and
  short recording verify Stop and file removal; about13.5MB was captured, and the
  test file's absence was checked on disk. Existing recordings/profiles/rules were
  retained. Private capture paths/configuration and diagnostic IDs stay outside Git.
- TVH class inspection confirms rule times are string-valued. Backend converts
  editor minute values to HH:MM/Any before form-encoded POST; single recordings use
  epoch seconds. Time Record has no per-rule padding fields. Cancel is for upcoming
  entries; deleting a finished entry uses TVH's destructive idnode deletion and
  explicitly warns that its file is deleted too. File-only removal is a separate
  action and leaves TVH's removed-recording log. No false promise of retaining a
  file when deleting a finished entry is made.
- Chromium152 tests real DVR UI and guide modules against the real HTTP handler
  with a synthetic upstream: manual scheduling, EPG Autorec edit-before-create,
  escaped exact-title seed, customization, overnight timer, enable/disable,
  blocked source switch and viewer control hiding pass. The form fits a390px
  mobile viewport. The first mobile fixture included uninitialized background
  markup that widened the viewport; isolating the modal confirms its own bounds.
  This is not a physical phone/TV-client test. The VM UI test additionally checks
  that EPG epoch seconds survive the datetime editor and no rule is created until
  Save. Management is a web feature; native TV-client DVR UI is not added.
- C source permissions: the configured TVH account reads server/channel metadata
  successfully but returns403 for all DVR grids. No account privileges were
  expanded. The manager reports the need for an upstream DVR-capable account.
- Every candidate retains its host's existing media image/bind mounts and receives
  only application/source changes. Candidate media-dependent skips are reported
  separately from workspace synthetic checks. Per-host backup/runtime/settings/
  payload/media hash verification is required before deployment completion.

# Recording source diagnosis, playback and Retro CRT — 2026-12-14 (v0.32.9)

- The existing recording's disk bytes, TVH HTTP download and controlled Range
  bridge return identical32MiB samples. Independent decoders reproduce H.264/MP2
  errors before TaoHub transcoding. All original recordings were preserved.
- A simultaneous40s raw RTP/remux comparison finds zero RTP sequence loss,
  duplication or socket drops. The first30s of raw video/audio decode without
  errors, while the relay remux has6 interior H.264 errors. End-of-capture truncation
  was excluded from the comparison. A temporary raw-relay canary also decodes
  cleanly. Only the affected upstream relay channel was changed from remux to raw;
  parsed configuration comparison confirms other channels/settings unchanged.
  This isolates the faulty relay path, not its exact internal loss mechanism.
- After the switch, a65s TVH stream capture's first55s and a100s isolated TVH
  recording's first80s decode without video/audio/corrupt-packet errors. This is
  bounded evidence, not a guarantee for every future broadcast. Private captures,
  channel configuration backups and temporary DVR state are excluded from Git.
- The old recording's actual duration is14,287.528s versus4,110s in DVR metadata.
  Interior byte-position samples confirm a continuous long file. The bounded
  seekable probe reads about16MiB rather than downloading the whole15GB file.
  UI timeline and backend seek validation now use the measured duration; invalid
  positions still reject before the encoder. No stored DVR metadata is rewritten.
- Workspace Python:389 tests OK /8 optional dependency/media skips; after adding
  the static-asset access check, all19 affected access tests pass. All25 Node
  suites, web JavaScript syntax and both installer shell syntax checks pass.
  Final candidate's99 affected tests passed with5 explicit production-image dependency/
  media skips; synthetic encoder/pitch fixtures run in the workspace instead.
- Chromium152 plays a later real recording at1920x1080 with normal playback rate;
  decoded frames advance by1,753 over35s, then seek60 succeeds. The original long
  recording resolves its measured duration and seek5,000 succeeds with decoded
  frames and advancing media time. Local static assets and API/HLS forwarded to
  an isolated loopback-only candidate were used. Earlier failed browser attempts
  included slow all-SSH asset delivery and an expired diagnostic recording;
  those failures are not counted as passing playback evidence.
- CRT settings tests exercise bounded/safe values, text-only metadata updates,
  per-device persistence, timeout, volume meter and reset. Desktop1440px and
  mobile390px screenshots show the optional frame/green REC/title inside the
  player with no horizontal overflow. No video pixels or broadcast subtitle
  coordinates are transformed. Native video full screen and VLC do not include
  these DOM effects; physical phones, TV clients and long-run AV sync are untested.

# Bilingual captions and recording pitch — 2026-12-11 (v0.32.8)

- ARIB and ATSC bilingual text use the same font/size/background/position renderer
  and native WebVTT appearance. Original-only ATSC retains broadcast placement and
  CC settings. Auto detection follows the selected track, not the translation
  target; legacy configuration keys and saved preferences remain compatible.
- Workspace Python: 386 tests, OK with 8 optional dependency/media skips. All 23
  Node suites, web JavaScript syntax, and both installer shell syntax checks pass.
  The new service-worker test verifies current locale cache selection, legacy
  cache cleanup, and exclusion of API/private HLS requests.
- Chromium 152 renders synthetic English and Japanese bilingual captions using
  the bundled fonts, with equal 18.24px translated text and 65% dark backgrounds
  at the tested 960px player width; both remain inside the player. This is not a
  physical TV/iPhone/native-fullscreen validation.
- A 1,000Hz synthetic tone with timestamps drifting by 2% measures about 980.4Hz
  with the previous soft compensation, versus 1,000.03Hz during non-silent periods
  with recording-only fill/trim compensation. The recording integration test uses
  the actual encoder command's audio filter, exercises seek/finish/Range access,
  and checks pitch. Live audio compensation is unchanged. FFmpeg documents these
  modes in https://www.ffmpeg.org/ffmpeg-resampler.html#Resampler-Options.
- Authorized live home-host CITY check after deployment: CEA captions detected,
  HLS ready without a playback error, English passed to an in-memory deterministic
  translator, translated event emitted, and event deadlines preserved. No paid
  translation API was called. This was a bounded check, not a long-run stream test.
- Authorized home-host recording checks at offsets 0 and 81 seconds: startup about
  6.5s, three 2s segments, H.264 1920x1080 at 50fps and AAC 48kHz; the new audio
  filter is active. Existing source H.264 decoding errors remain. A direct TVH
  original-download sample and the Range bridge sample were byte-identical; both
  bundled FFmpeg 7.1.5 and independent host FFmpeg 6.1.1 reproduce source H.264/MP2
  errors before TaoHub transcoding. This does not establish why TVH's source is
  damaged, nor restore missing media. Long playback and the reported corruption
  are not claimed fixed; source/recording-path investigation remains open.
- Current C, home B and NAS 8787 instances were backed up, prepared individually,
  and updated with layers based on their own existing images. Runtime environment,
  mounts/security settings, media binary hashes and persistent settings were
  compared and retained; other containers, including the second instance, did
  not restart. Each candidate passes 95 affected tests with 5 skips (including two
  lavfi-dependent fixtures). An attempted full production-image suite was not
  runnable: it lacks source/build test inputs and the production FFmpeg omits
  lavfi. The complete source suite above is the workspace result, not a claim
  that those production-image checks passed.
- Post-deploy HTTP returns 200; unauthenticated identity returns 401, public locale
  and service-worker assets return 200, and 55 runtime source/asset hashes match
  this workspace on all three hosts. C/home HTTPS verifies strictly from their
  runtime; NAS HTTPS verifies strictly from another host. NAS's self-request from
  its application container times out during TLS; external HTTPS returned 200.
  Original HTTP and HTTPS entry configuration is unchanged.

# Direct public HTTPS host deployment — 2026-12-06

Network identifiers in this public document are anonymized examples; technical
results retain their original scope. Local operational originals are not tracked.

- User selected direct traffic, not Argo Tunnel, and completed TCP28788 NAT.
  https://tv.example.com:28788 reaches the home origin directly with a strictly
  verified public certificate. Existing HTTP28787 and Tailscale HTTPS remain.
  No Tunnel/CDN was created, no A/AAAA changed; original cloudflared stays active.
- Caddy2.11.9/cloudflare0.2.4 version/module validation and config validation pass;
 1 synthetic credential-selection test and2 isolated runtime proxy/cookie tests
  pass. No app source/media/image rebuild. Only loopback proxy trust/revision
  changed; image/env/security/mounts and13 data files otherwise preserved.
- Public HTTP/HTTPS html/helper/manifest/sw hashes pass; anonymous/spoofed-LAN
  identity requests401, same-origin login reached401 and cross-origin403. Actual
  account credentials were not supplied. Real Chrome public secure context,
  manifest/active SW/retained Tailscale link pass after fixing an async test wait.
- Initial local DNS propagation precheck failed despite public TXT visibility.
 30s delay with local precheck disabled retains CA DNS-01 validation; final
  certificate hostname/chain verify, TLS1.3, expiry2027-03-06. Two precisely
  attributed canceled-attempt TXT records were backed up/cleaned; final TXT0.
  No insecure TLS flag/internal CA; no future renewal was forced or claimed tested.
- UPnP was read-only; the user configured both required NAT layers. A temporary
  SSH management forwarding test was removed; final public verification uses
  normal DNS and direct TCP, independent of SSH. C/NAS/8788 unchanged. No real
  TVH/paid translation, physical mobile install, long-playback or new package test.
  Source/deployment evidence and root-only backups are listed in HANDOFF.

# C Tailscale HTTPS enablement — 2026-12-05

- User enabled the C tailnet certificate capability and requested continuation.
  Same v0.32.7 image/57 runtime hashes retained; no application code/media rebuild.
  Added only2 HTTPS env values and a loopback Serve443 route. Original HTTP8787,
  HostConfig/devices/security/mounts,14 data hashes and other containers retained;
  running/restart0. B/NAS and8788 were not restarted.
- Strict TLS certificate/hostname and normal DNS checks pass for
  https://server.tailnet-name.ts.net/. HTTP/HTTPS public assets/entry JSON
  hashes pass; unauthenticated and spoofed-forwarding identity requests stay401.
  Real Chrome CDP verifies the HTTP link, hidden own-origin link, Default Language,
  secure context, manifest and active service worker. Physical PWA installation
  remains unverified; no real app credentials, TVH playback or paid API used.
- Initial host-helper/overlay preparation failure restored HTTP; copied the exact
  verified helper, gated activation on successful Compose config, then succeeded.
  Stable backup was verified/reused without nested/repeated data copies. Evidence
  and backup locations are in HANDOFF; previous full suites were not rerun for this
  configuration-only change. No Git commit/push or retired-host contact.

# v0.32.7 optional Tailscale HTTPS / PWA — 2026-12-05

- Full local Python383:375 pass /8 existing dependency/media skips. Subsequent
  focused HTTPS7 and multi-Tvh15 pass, including real helper detection through
  the host installer, Serve/header/guest/cookie isolation and global public entry.
  All21 previous Node suites plus the new HTTPS entry suite pass (22 total);
  all web JS syntax, both installer bash syntax and40 installer mock tests pass.
  Existing real Chrome VLC fixture20 checks pass. No new dependency/vendor/media
  change or paid API invocation.
- Three final runtime candidates each93:92 pass /1 intentional lavfi skip;
  host install.sh was mounted read-only only for its mock integration test.
  Own-host image/media ancestry,57 runtime hashes,11 fonts and security/devices/
  mounts preserved. B/NAS add only2 HTTPS env values, C none. Stable original
  data files C14/B13/NAS4 unchanged at switch; other container IDs/images unchanged.
  Three-host preparation/backup precedes batch activation; all running/restart0.
- Public routing was corrected after first postcheck found multi-Tvh classifying
  /api/https-entry as a protected source API. A regression test now covers public
  default/prefixed discovery while channel APIs still require authorization;
  all three corrected images were separately tested/backed up/deployed.
- Actual B:10000 /NAS:8443 HTTPS certificate chains/hostnames verify; original
  HTTP8787 remains. Existing Serve/ordinary host ports preserved; no Funnel.
  DNS resolves normally. Entry/helper/manifest/sw hashes pass over both schemes;
  unauthenticated/api/me401 and spoofed forwarding/identity headers still401.
  C public URL remains null as requested. No real application login was injected.
- Real Chrome CDP confirms both HTTP entry links, their absence on own HTTPS
  origin, Default Language, secure contexts, manifests and active root-scope
  service workers. No physical mobile/PWA installation or playback claim.
  Initial remote dump-dom timed out; its own lingering child/profile was cleaned
  and the bounded CDP method passed. NAS first certificate provisioning exceeded
  an8s handshake attempt; later strict TLS checks passed without insecure flags.
- Evidence JSON/scripts are under work/tailscale-https-20261205; exact host images,
  backups and rollback boundaries are in HANDOFF. No full package/APK was built.
  Installer source auto-detection needs existing logged-in Tailscale, host Python3,
  MagicDNS/HTTPS permission and host networking; failure preserves HTTP. Existing
  HTTP/HTTPS cookie/device-storage origins are separate. No Git commit/push,
  retired host access,8788 update, real-TVH playback or paid translation this turn.

# v0.32.6 rollout and EPGStation comparison — 2026-12-04

- User explicitly authorized three-host8787 deployment and asked to inspect
  EPGStation, then deploy without another confirmation. Official master config,
  URL-scheme replacement/platform code, Windows and macOS setup docs inspected.
  Desktop examples require registering cvlc; mobile uses the same scheme/Intent
  family. No EPGStation code or binaries were copied into TaoHub.
- Added a validated per-device desktop choice for an existing cvlc handler;
  raw legacy URI is passed to navigation without anchor-property normalization.
  Legacy macOS example needs HTTPS; HTTP/LAN uses the TaoHub launcher. Default
  remains TaoHub, mobile/native Android paths unchanged, no tokens stored.
- Updated VLC Node protocol/real-app VM checks pass; real headless Chrome20
  checks pass, including legacy raw URI, selected launcher and lifecycle.
  Native OS launch remains unverified; it is not implied by renderer tests.
- Each C/B/NAS runtime candidate85:84 pass /1 existing intentional lavfi skip;
  baseline51 software hashes and original host sources verified before update,
  new55 runtime-file payload includes vlc.js and all three setup files. Exact
  own-host media/image ancestry,11 fonts, env/devices/security/mounts retained.
- All three prepared/backed up before batch activation. Post-checks: running /
  restart0,55 file hashes each, original data C14/B13/NAS4 unchanged at activation,
  other container IDs/images unchanged (including8788). C public health200 and
  new assets correctly require auth401; B/NAS LAN assets200 match expected hashes,
  setup downloads are octet-stream. No real account/credential injection.
- NAS normal-LAN-guest81 H.2646Mbps/1080p50 with DVB GPU+interleaver active:
  ready~10.07s after creation; no-cookie master/variant/init/segment read passes,
  range206 passes, wrong token404 and after-stop old URL404. Translation explicitly
  off, no paid call; only own test session stopped. This tests real HLS handoff
  transport, not an installed VLC or physical device's decoder/subtitle rendering.
- Backup/image/overlay/rollback locations are in HANDOFF. No Git submission,
  retired192.0.2.11 access or8788 update. Client source companion was refreshed
  with the EPGStation notes; APK code/certificate is unchanged from local0.5.1.

# v0.32.6 VLC HLS handoff — 2026-12-04 (local, not deployed)

- `python3 -m unittest discover -s tests`:377 run,369 pass /8 existing missing
  engine/private-media/patched-ARIB/OpenCC skips. Five new tests cover owner-only
  export, cookie-free scoped media, invalid token/session/disabled owner refusal,
  nested TVH URL rewriting, authenticated explicit setup downloads and isolated
  Linux launcher URI validation/uninstall. No real TVH/SSH/paid API calls.
- All21 Node CJS suites pass; real app handoff handlers additionally execute in a
  VM to check recording pause does not stop the shared session, pending play()
  rejection/fatal-HLS errors do not restart web playback, and last web recording
  position is retained. Web JS syntax and shell installers syntax pass.
- Real headless Chrome `tests/run_vlc_browser.py`:17 checks pass, covering
  synchronous gesture handoff, fallback dialog, scoped playlist, denied clipboard
  manual copy, resume, stale-link cleanup and release. Native protocol navigation
  and download clicks are intercepted: this is not a real VLC/OS launch test.
  The initial un-intercepted download made the CLI hang; its one synthetic test
  download was removed and the fixture now intercepts downloads explicitly.
- Linux setup ran only in temporary HOME with fake VLC/xdg-mime; real desktop
  associations were not changed. No PowerShell/macOS compiler is available here;
  Windows registry launch, macOS compile/Automation/Gatekeeper and actual mobile
  VLC handoff remain unverified. Generic shell syntax alone is not proof of them.
- Android JVM URL39 /TV state23 /native14 and manifest capability checks pass.
  Full client Java compilation and signed0.5.1 APK(code7) build/verify pass using
  existing local build tools/key; same certificate as0.5.0, all bundled assets
  match source. No new device permissions/native JS bridge, arbitrary intent
  extras or cross-origin media. Native remote menu/user-gesture WebView routing
  still needs real Android/TV + VLC confirmation.
- Client APK/source ZIP/checksum/JSON are under releases with20261204 suffix.
  Source ZIP68 files passes CRC and excludes SDK/JDK/build/private signing and
  runtime data. No backend deployment, restart, account change, Git commit/push
  or local launcher installation on the user's real desktop was performed.

# v0.32.5 live DVB packet ordering — 2026-12-01

- Full isolated Python suite372:364 pass /8 existing dependency/media skips.
  New7 lifecycle/command tests cover scoped live-only staging, unchanged seekable
  recording inputs, opt-out, original TS datacast feed, both-process cleanup and
  encoder startup failure. New real-media test uses self-authored PGS rectangles,
  raw flash/beep input and a deliberately skewed DVB TS; verifies all8 on/clear
  events within45ms after interleaving plus actual two-process HLS A/V phase
  within80ms. No private source fixtures or new vendor dependencies.
- Actual NAS runtime synthetic GPU test: delayed caption packets rendered roughly
  0.6–0.8s late before interleaving and within20ms of decoded event PTS afterwards.
  Normal ordered DVB remains within a video frame. Fixtures must be encoded by
  the tested FFmpeg version: local FFmpeg8 DVB output triggered object-location
  warnings in NAS7.1.5; regenerated with runtime encoder before accepting results.
- Three-mode flash/beep test (off/CPU/GPU) and short real81 A/V content alignment
  did not reproduce1–3s newly added sound delay; real capture resolution100ms,
  synthetic10ms audio /20ms video. An actual81 caption-onset sample did show
  0.17–0.79s late rendering; later ad/no-caption windows cannot verify a fix.
- No hard caption/audio offset is applied. Runtime GPU composition, relative
  source timing and original datacast input are preserved. Long-term client A/V
  sync and the user's full1–3s report still require post-deployment confirmation.
- All web JS syntax and both installer bash syntax pass with bundled Node22;
  plain node is absent from the current shell PATH. Deployment results follow
  in HANDOFF; this section does not claim a completed rollout by itself.

- Three8787 candidates each80:79 pass /1 existing intentional lavfi skip; new
  media test ran on all three. Rollout verifies51 app hashes, original data
  C14/B13/NAS4, runtime/media/other containers unchanged; running/restart0.
- Post-rollout NAS78/81 live H.2646Mbps1080p50 with DVB track0 / GPU active:
  ready10.07s after5.91/5.97s creation;64s media over64.87/64.82s observation,
  CPU21.82–32.36% /20.91–23.14%. Both interleavers active, own test sessions
  stopped. This performance run does not establish semantic subtitle or long
  playback lip-sync on the user's device.

# NAS81 subtitle timing investigation — 2026-12-01 (open)

- User reports subtitles1–3s late on NAS81. Earlier v0.32.4 performance checks
  did not establish semantic/audio subtitle synchronization.
- Actual NAS synthetic25i→50p, nonzero unequal90kHz origins, sparse on/clear:
  CPU/GPU events match exactly at frames37/78/155/208 of299 frames.
- Same real81 input split into CPU/GPU composition, tiny blank main canvas;
  600 frames /13 visibility transitions match, zero visibility mismatch frames.
  No private raw stream/caption text/image retained. Normal guest slot/ACL used,
  own test sessions stopped, translation off. No production settings/restart.
- Source packet PTS ordering alone does not establish dialogue synchronization.
  Live-caption generation delay versus output A/V offset remains unconfirmed;
  awaiting same-program comparison. No arbitrary global subtitle shift applied.
  This diagnostic-only follow-up did not rerun the full suite or publish a build.

# v0.32.4 auto-probed VAAPI DVB composition — 2026-12-01

- Final isolated Python suite364:356 pass /8 skip (existing engine/private-media/
  patched-ARIB/OpenCC prerequisites). New7 tests cover required alpha/clear pixels,
  bounded temporary-file probe and cleanup, missing device/timeout/exit/mismatched
  pixels, explicit opt-out, rational FPS, output geometry and old fallback paths.
  Existing CPU/ARIB/ATSC/ACL/revocation/limits/translation tests pass unchanged.
- All web JS and both installer syntax checks pass. No new vendor/media/SDK
  dependencies. FFmpeg7.1.5 overlay_vaapi source checked against actual runtime
  filter options. Direct synthetic NAS test of the exact new helper passes in
  ~0.034s, including a half-size subtitle surface scaled to the main rectangle,
  alpha255/128/0/redraw and untouched background pixels. Probe uses no network
  or broadcast media; it does not merely check whether FFmpeg exits successfully.
- The NAS driver expects straight BGRA alpha; initial premultiplied test pixels
  produced a darker half-alpha sample. Final straight-alpha samples match the
  expected blend; mismatching drivers keep CPU composition. Original caption
  PTS / canvas / eof_action=pass / repeatlast=0 / shortest=0 remain intact.
- C/B/NAS8787 candidates each72 tests:71 pass /1 intentional lavfi skip,
  dispatcher smoke and11 original font hashes pass. Deployment verified51 app
  hashes, C14/B13/NAS4 original data files, unchanged runtime/media/other instances;
  all running/restart0. Backup/rollback paths are recorded in HANDOFF.
- Live NAS LAN normal-ACL guest tests with DVB subtitles ON, H.2646Mbps1080p50:
  78/81 ready8.06/8.07s after creation (~5.9s creation itself), then64s of media
  over64.89/64.80s observation (2s-segment quantization). GPU compositor active;
  CPU22.19–29.46% /21.78–26.89%, versus previous78~103% and81 timeout.
  Own test sessions stopped. No paid translation API calls or settings changes.
  Long playback A/V sync, actual broadcast caption appearance and viewer-device
  playback remain unverified; synthetic pixels alone cannot prove those.

# v0.32.3 matching Japanese / translated backgrounds — 2026-11-30

- Targeted Python suites test_arib_presentation / test_datacast / test_tv_settings /
  test_atsc / test_translation_runtime:62 run,58 pass /4 skip (existing unavailable
  CCExtractor/OpenCC engines). WebVTT original text now uses a safe escaped class;
  original times, language order and clear/late handling remain covered.
- Real Chrome ARIB geometry/clock/renderer128 checks pass, including shared40%
  opacity and readable original padding across widths/sizes/positions; settings
  preview14 checks pass with both backgrounds matching. Original/translated
  padding uses each line's em size; it is not a fixed equal pixel inset.
- Caption/translation Node suites and changed web JS syntax checks pass. No new
  provider request, setting migration, dependency or vendor change. Full Python
  suite was not rerun for this focused presentation change; prior results below
  are historical. Native fullscreen WebVTT CSS may be overridden by the OS.

- Each C/B/NAS candidate65:64 pass /1 intentional lavfi skip, dispatcher smoke
  and11 font hashes pass. Three8787 services backed up and updated together;
  runtime51 hashes, original data C14/B12/NAS2, environment/mounts/media and other
  containers preserved; all running/restart0. No translation settings changed.
- v32.3 ZIP/XZ398 files match by hash/mode. Actual extracted bootstrap/help,
  checksum, tamper/overwrite refusal and source tests pass: Synology8/router5/
  TVH14/Qwen12/ARIB2/datacast20. Reports under releases; clean first build and
  physical native-fullscreen styling remain unverified. Prior packages retained.

# v0.32.2 Qwen-MT China / Cantonese — 2026-11-30

- Final isolated `python3 -m unittest discover -s tests`:357 run,349 pass /8 skip
  (prior unavailable CCExtractor/private AVS+/patched ARIB/OpenCC media engines).
  New Qwen tests use synthetic keys/text, mocked HTTP and OpenCC; no paid calls.
- 12 Qwen tests cover single-user JSON, Japanese/English source language,
  Chinese/Cantonese targets, flash default, bounded response/status/timeout,
  redirect refusal, official China endpoint allowlist, workspace normalization,
  public secret redaction, revision/credential isolation, cache/budget continuity,
  s2t/t2s selection and missing OpenCC. HTTP admin/viewer/malformed setup tests
  and existing Alibaba tests pass. Initial new HTTP fixture used the wrong
  response tuple/account; corrected before the final full-suite run.
- All20 Node suites (translation17 assertions), all web JS checks, both installer
  shell syntax checks and actual TV app runtime24 pass. Chrome settings13 pass,
  including China defaults, provider credential clearing, Cantonese submission
  and readonly position controls. First fake-opener assertion was corrected to
  accept build_opener's handler class; real code uses NoRedirect as before.
- C/B/NAS each candidate65 run,64 pass /1 intentional lavfi skip;11 font hashes
  unchanged. Synchronized per-host backups and rollout completed for three8787
  services only. All running/restart0;51 runtime app hashes and original data
  C14/B11/NAS2 preserved; environment, mounts and other containers unchanged.
  Actual deployed OpenCC handles both scripts and all three Qwen configurations.
- v32.2 ZIP/XZ398 files match by hash/mode. Extracted bootstrap/help/checksum /
  overwrite/tamper tests pass; extracted Synology8/router5/TVH14/Qwen12 pass.
  Reports under releases record results. No actual paid provider request was made.
- Official API documentation consulted2026-11-30:
  https://help.aliyun.com/zh/model-studio/qwen-mt-api
  https://help.aliyun.com/zh/model-studio/machine-translation
  Cantonese uses target_lang=Cantonese (official yue); it is not Mandarin
  paraphrased by local conversion. OpenCC only normalizes script. Live provider
  availability, latency, quality, billing and actual account access are untested.

# v0.32.1 Ubuntu / Synology source installer package — 2026-11-30

- `python3 -m unittest discover -s tests -p test_installer.py`:32 pass;
  `-p test_synology_installer.py`:8 pass. These run real shell scripts with mocked
  Docker/devices, covering CPU/Intel and custom render GID/device, AVS+, port/bind,
  preserved .env, loaded-image path, read-only checks, rejected existing projects /
  occupied ports / remote daemon / bad options, and no start after build failure.
- Actual Docker Compose config parsing succeeds for generated CPU and custom
  Intel renderD129/GID937 configurations, retaining read-only root, host network,
  cap-drop, no-new-privileges, persistent volume and bounded tmpfs. No build/start
  was performed by these schema tests. Python runtime imports are checked against
  every Dockerfile COPY list; CPU and system-FFmpeg missing font_settings.py fixed.
- Actual DS220+ read-only Intel preflight succeeds through SSH with an unused
  test port18887. No production configuration/volume/container was changed or
  restarted. Full first-time Docker/media compilation on a clean DSM/Ubuntu
  host remains unverified; package installation is source-based and needs network.
- New DSM installer detects Compose plugin / docker-compose without host APT,
  service-manager changes or Python. x86_64/ARM64 only; Intel requires an exposed
  working render device. AVS2/AVS3/DRA are not enabled by --avs-plus.
- Archive integrity, extracted package checks and targeted tests are recorded
  separately in the release verification report and root HANDOFF after packaging.

# v0.32.1 TVH drawer / display name — 2026-11-30

- Isolated `python3 -m unittest discover -s tests -p test_tvh_profiles.py`:
  14 pass. Rename covers default/secondary labels, shared reader visibility,
  unchanged credentials/sessions, malformed names, viewer403 and stale409.
- `python3 tests/run_arib_browser.py --profiles`:22 real DOM checks pass,
  including drawer placement, no header controls, rename form/metadata-only
  submission, unchanged source, long-name bounds at320/390/768px.
  The first fixture measured a closed drawer; opening it as the real UI does
  resolved the zero-width measurements. Physical handset testing remains open.
- `python3 android-client/tests/run_tv_app.py`:24 pass; each web JS passes
  `node --check`; Python compile and `bash -n install.sh` pass. Full Python/media
  suite was not rerun for this focused change; v0.32.0 results below are history.
- Each current three8787 candidates:52 run,51 pass /1 lavfi skip (intentionally
  absent in production FFmpeg; previous local media verification is historical),
  isolated dispatcher smoke and11 font hashes pass. After stable backups and
  synchronized switch: all running/restart0,51 app hashes, original data
  C14/B11/NAS2 and runtime configs/mounts preserved; other containers unchanged.
  No paid provider/real broadcast requests, new dependencies or vendor changes.

# v0.32.0 multi-TVH / ARIB position / live EPG — 2026-11-30

- Isolated `python3 -m unittest discover -s tests`: 335 run, 327 pass,
  8 skip (existing unavailable CCExtractor/private AVS+/patched ARIB/OpenCC
  prerequisites). No paid provider or real broadcast stream was used.
- All 20 Node suites, `node --check web/*.js` (each file individually),
  `bash -n install.sh`, actual TV web runtime 24 assertions pass (including the watch-page recording download source).
- `python3 tests/run_arib_browser.py`: 126 real Chrome DOM checks pass;
  `--settings`: 8 checks pass (background, numeric saves, one-click reset,
  retained unsaved draft, viewer controls); `--profiles`: 8 checks pass,
  including per-tab selection despite a different saved device preference.
- New synthetic HTTP profile tests cover independent catalogues with identical
  channel IDs, denial before upstream/runtime creation, guest/account grants,
  revoked HLS tokens, shared stream caps, HEAD routing, malformed IDs,
  source-specific logos, safe media URL rewriting, revision/origin checks,
  rename vs connection-change session handling and source removal.
- EPG catalogue fixtures verify programme boundaries, future and expired events.
  Actual upstream schedule correctness / long playback remain field checks;
  the UI refresh cannot repair stale information already supplied by TVH.
- Three host candidates each: 51 run, 50 pass / 1 skip (production FFmpeg
  intentionally lacks lavfi; synthetic encoder output passed locally), plus
  isolated default dispatcher HTTP smoke. Existing 11 font hashes match.
- Deployment: all three current 8787 instances are running with restart count0;
  51 own app hashes, original data C14/B11/NAS2, runtime config/mounts and other
  container IDs/images verified. Live source endpoint rejects anonymous requests
  with401 on all three. No automatic profile metadata migration/write occurred.
  Per-host backups and original media bases retained; 8788 was not changed.
- A final watch-page recording-download source regression was fixed and verified
  in the actual app fixture (24 assertions). All three r2 candidates repeated
  51 tests + smoke, stable backups and synchronized rollout/postchecks; all pass
  with the same stated lavfi skip. Final images use taohub-multitvh-fix-* tags.
- Native OS video fullscreen may override WebVTT background/font/position.
  Android APK0.5.0's native laboratory supports only the original TVH source;
  this release changes the standard web UI, not the APK's native source menu.

# v0.31.2 ARIB presentation and C/B/NAS deployment — 2026-11-30

- Final python3 -m unittest discover -s tests with isolated DATA_DIR:
  321 run, 313 pass / 8 skip. Skips retain the prior engine / private-media /
  patched-ARIB / OpenCC prerequisites; they are not passes. Tests cover font/size
  validation, old JSON and old clients, public secret redaction / admin ACL /
  revision conflicts, service-revision cache continuity and VTT escaping/times.
- All20 Node suites, web JavaScript syntax, bash -n install.sh and the actual
  web/TV runtime fixture23 pass. tests/run_arib_browser.py:115 real Chrome DOM
  checks pass over widths960/480/320, six font sizes, both language orders,
  wrapping / no overlap / video bounds, HLS captions-kind suppression, native
  fullscreen switch and original expiry / late result handling. Fixtures only.
- Each C/B/NAS candidate:37 run,36 pass,1 skip for the runtime's intentional lack
  of lavfi avdevice; that media fixture passed locally. Existing11 font hashes
  match. No real stream, capture or paid translation call was made.
- Three8787 services deployed after per-host stable backups; each retains its
  own media base/layers, overlays, environment and volumes. Runtime hashes49
  files and unchanged original data C14/B11/NAS2 verified; all running/restart0,
  API appearance sanitization and non-target container/image identities checked.
  Empty DNS and ordering-only Env/Binds differences are normalized. C HTTP
  health uses its existing Tailscale HOST bind. No8788 or retired192.0.2.11
  contact/update. See HANDOFF for overlay and backup paths.
- Real broadcaster/OS native fullscreen and the user's live page still need
  visual confirmation; native players may apply their own caption styling.

# Authorized admin diagnostic deployment — 2026-11-25

Native policy21 and existing access18 isolated checks pass. Final A/B/NAS
candidate policy20 each pass in network-none containers with temporary data.
All three primary8787 services were backed up consistently while stopped, then
activated with both explicit native diagnostic flags. Guest access is rejected;
6 Mbps signed-in administrators are eligible only under this diagnostic policy.
Normal account JSON / limits remain unchanged.

Postchecks: all running/restart0; server/module hashes match candidates; original
mounts, image media layers, runtime settings and backed-up data file hashes
retained. Empty DNS arrays vs null are normalized on A/B only; no DNS setting
changed. Each backup's verification.json records the checks. Original overlays
are preserved including NAS AVS2; no8788/C update, no real upstream stream or
Sony live playback test, and no Git operation. See HANDOFF deployment entry.

# Android TV native live prototype 0.5.0 — 2026-11-25

- New backend/native client code is an opt-in prototype, not a validated Sony
  live implementation. No real channel or hardware decoder was exercised in
  this turn; the previous user photo remains offline-lab evidence only.
- Isolated DATA_DIR: python3 -m unittest discover -s tests — 316 run,
  308 pass / 8 skip after fixing Mock native-type detection and isolating the
  synthetic DRM vendor lookup from the host's unrelated real renderD128.
  Skips: three ATSC engine media tests; one private AVS+ fixture; one patched
  ARIB clear test; two patched ARIB/OpenCC media tests; one OpenCC runtime test.
  These skips are not passes. No real GPU or upstream was needed for the suite.
- Final native policy suite: 20 pass, including a later added revocation-during-
  blocking-read check. The source was rechecked immediately before writing raw
  bytes. Other-admin/token/revision/ACL/limits, fixed source path, one reader,
  deadline release, ring and continuous MPEG-2 header bounds are covered.
  A real CPU-generated MPEG-2/AAC fixture verifies finite header probing.
- All 20 tests/*.cjs suites, web/*.js plus TV adapter syntax, and bash -n
  install.sh pass. Existing TV browser adapter/login 64 and actual application
  runtime 23 checks pass.
- JVM: URL33, manifest boundary, TV state/tags23, native ring/clock/TS filter14
  checks pass. No AV payload is copied to JavaScript; original PTS mapping and
  unsigned AudioTrack rollover are covered by the clock test.
- Live browser test: 10 desktop Chrome checks pass for worker TS / ARIB / DSM-CC,
  presentation at supplied audio PTS, timed clear, on-demand BML cached carousel,
  opaque sandbox, close and oversized-input rejection. Live bounds test: seven
  valid/oversized inflation and DII module/block/global-allocation checks pass.
  Existing offline lab: 12 checks pass. Neither desktop test runs MediaCodec.
- The TV APK compiles against the existing recorded SDK/toolchain and is signed
  with the existing TV key (com.taohub.client.tv, versionCode6, version0.5.0).
  Release metadata records signature/alignment and file hashes.
- A and B candidates use their own exact existing base images, adding only
  server.py/native_decode.py. Existing media layers and runtime image config
  match before/after. Final candidate policy suites: 19 pass on each host. Candidate tests run in ephemeral network-none containers
  with temporary DATA_DIR, not production volumes. The final targeted suite
  excludes only the already locally verified synthetic lavfi media test,
  because the production FFmpeg intentionally has no lavfi input device.
- Both production services remain unchanged. Both administrator policies are
  currently 6 Mbps / 1080p / 60 fps, so the conservative native eligibility gate
  refuses them. A user question is pending for an explicit two-minute 40 Mbps
  administrator diagnostic exception and simultaneous primary8787 deployment.
  No account limits were changed, no real TVH stream opened, no production
  restart / deploy, no8788 expansion and no Git operation.
- Still unverified: Sony unknown-length MediaDataSource/MediaExtractor behavior,
  actual hardware codec selection, 1080i field-rate output, long-term/lip-sync,
  real ARIB DRCS/ruby and BML interaction. Embedded bitmap caption units,
  network/persistent BML storage, DVB/MHEG client decode, recordings and
  multi-audio are explicitly unsupported by this prototype.

# Sony Android TV offline lab — user device report, 2026-11-25

User photo shows PASS · local synthetic decoding and rendered Japanese caption
text on the TV. Platform inventory reports MTK AVC/HEVC/MPEG2 hardware decoders,
plus two software AVC decoders. This is a user-supplied device result, not an
agent-operated test. Only part of the BML region is visible. It does not prove
live video hardware selection, codec/profile/rate compatibility, deinterlacing,
clock/PTS synchronization, complete BML interaction or DVB/MHEG client decoding.
No application/build/deployment change accompanies this evidence update.

# Android TV offline decoder lab 0.4.0 — 2026-11-25

- Fresh fixed-lock npm ci for BML and lab. No original BML generated asset,
  media or vendor change. ARIB archive integrity / Node official SHASUMS checked.
- decoder-lab/test.cjs: 12 real-clock desktop Chrome checks pass: bounded input,
  worker without Node, raw TS / BML PMT, complete DSM-CC module reassembly,
  opaque BML page load, ARIB demux/Japanese text/bitmap/clear. Original synthetic
  fixture contains no video/audio or captured broadcaster content. Virtual-time
  dumping initially caused a false worker timeout; tests now use real CDP waits.
  Fixture startup filename/JIS reset were corrected before the final pass.
- BML receiver/JST, frame-clock, storage and network suites pass. Existing URL33,
  manifest, state/tag23, browser64 and actual web runtime23 pass. APK build,
  signature, alignment, upgrade and source checks are in the release JSON.
- No Android TV/ADB/emulator available: native offline interceptor/layout and
  real device results remain unverified. Hardware inventory is not a playback
  benchmark. Live raw-stream relay, video clock/PTS integration, full DRCS/ruby,
  DVB and MHEG local decoding are not implemented/verified by this experiment.
- No production deployment/restart, SSH, account changes or Git upload. Normal
  media/auth/ACL/copy-mode policies are unchanged.

# Android TV channel tags 0.3.1 — 2026-11-25

- test.sh: 33 URL policy assertions, manifest checks and 23 JVM TV state/tag
  assertions pass. Tag cases include all, specific/multiple membership, untagged
  and non-matching rows. Native browse and CH+/CH- share this predicate.
- run_tv_browser.py: existing adapter/login 64 assertions pass.
- run_tv_app.py: 23 assertions pass with the real web runtime and isolated mock
  APIs, including tag names from the visible catalogue and channel membership.
- APK compile/signature/alignment/upgrade results are recorded in the release
  manifest. No device/remote test, server deployment, live stream or media suite.
  Direct hardware playback with independent subtitle layers is an architectural
  investigation only; no decoder, copy-mode ACL or media behaviour was changed.

# Android TV native interface 0.3.0 — 2026-11-19

- `PATH=<JDK17>/bin:$PATH bash android-client/test.sh`: URL policy 33 assertions,
  manifest/native capability checks and 17 pure JVM TV overlay-state assertions
  pass. State checks cover initial no-autoplay browse, tune, Back layers,
  six-second control timeout, activity extension, data mode and stop.
- `python3 android-client/tests/run_tv_browser.py`: 55 adapter + 9 login browser
  assertions pass. Tests cover original player retention, hidden web navigation,
  canonical IDs (including same-name channels), bounded preview/fullscreen layout,
  preference/action validation,
  recording seek, sleep, stale/removed channels, request-specific broadcaster
  consent with no automatic approval, existing cleanup and reinjection.
- `python3 android-client/tests/run_tv_app.py`: 21 checks pass using the actual
  web index/scripts with isolated local failed API mocks and synthetic channels.
  Ordinary/Hello themes and original showWatch retain a full-viewport player;
  the shared visible catalogue hides restricted rows, exact IDs reach the
  existing play entry, EPG row replacement remains stable, and cleanup works.
  This fixture does not open TVH, create real streams or transcode media.
- Final Java/resource/D8 build, APK v2/v3 signature, zip alignment, app-ID /
  version/min/target and same-signer upgrade checks are recorded with the release.
  The existing ARM SDK/JDK toolchain and resource-link workaround are retained;
  no new runtime dependency, server API, media, BML/MHEG vendor or asset changes.
- Android native UI itself has not run on a device/emulator in this environment.
  No ADB device was available. Native focus/geometry, IME, physical remote,
  playback/captions/data, suspend/resume and long playback remain unverified.
  Desktop/browser assertions and JVM state tests do not establish those results.
  Native labels currently use English / Android system fonts. Detailed global
  administration and receiver network/location policy remain on the normal web UI.
- No production deployment/restart, new host connection, Git staging/commit or
  GitHub upload. No server/media suite was rerun for this independent client change.

# Android TV client 0.2.0 — local verification, 2026-11-16

- `PATH=<JDK17>/bin:$PATH bash android-client/test.sh`: 33 URL-policy assertions
  and manifest/native-capability checks pass. Both launchers, optional touchscreen
  and Leanback, controller reconnect flags, banner and origin-checked injection
  verified. Only INTERNET permission; no native JavaScript bridge added.
- `python3 android-client/tests/run_tv_browser.py`: 33 desktop headless Chrome
  assertions pass: spatial navigation, hidden/disabled controls, OK/repeat,
  text/select preservation, modal scope/cancel veto, playback/channel keys,
  data directions/OK/colour/numbers, Back, fullscreen and idempotent injection.
- `bash -n android-client/build.sh android-client/test.sh`: pass. Java compilation,
  resource packaging and D8 pass; signed APK verifies v2/v3 and zipalign check.
  APK inspection confirms com.taohub.client.tv, versionCode 2, min26, target35,
  phone + Leanback launchers and packaged TV asset matching source.
- Local host is ARM64: official Linux x86 native tools fail to execute. Extracted
  Ubuntu ARM aapt2/zipalign are used instead; older aapt2 cannot link SDK35
  compact resources, so official SDK34 resources are used for linking while
  javac uses SDK35 and target remains35. Actual inputs/checksums are recorded
  in android-client/SDK-SOURCE.json. No system package installation or runtime
  dependency change. SDK/JDK/native build tools are not shipped in the APK.
- No Android emulator/ADB device or physical TV was available. Actual remote,
  IME, WebView playback, subtitles, BML/MHEG, suspend/resume and long-play need
  device verification. Server/media suites were not rerun: no server/web/media
  code was changed. No production deployment/restart or Git upload.

# Sleep timer — local source verification, 2026-11-16

- Headless Chrome `tests/sleep_timer.html`: 35 assertions pass for default-off
  state, preferred duration persistence/validation, absolute countdown, delayed
  wake, cancellation, blocked storage, UI controls, reconnect remainder, server
  arm/cancel requests and ordered cancellation versus in-flight reconnect sync.
- A temporary CPU/mock application serves its real index, scripts and APIs:
  Chrome creates the adjacent timer button and dialog; Start is disabled with
  no active session. This is not a real TV playback or physical-phone test.
- `python3 -m unittest discover -s tests -p test_sleep_timer.py`: 9 pass,
  including real one-second server expiry without a browser, owner/auth/ACL
  boundaries before upstream access, invalid/bounded input, stale callbacks,
  cancellation/replacement, normal stop cleanup and static-script access.
- Access/channel-ACL discovery: 38 pass; recordings: 14 pass; interface-language
  regressions: 7 pass. Python compilation
  and locale JSON parsing pass. Full media/Node suites were not rerun; Node is
  unavailable locally, and Chrome parses the actual changed browser scripts.
  Existing HTTPError cleanup ResourceWarnings remain in fixture tests.
- Deployment and release-package revisions are recorded in HANDOFF.md. The
  verification results above describe the local source checks.

# Fullwidth Latin display correction — 2026-11-16

- Headless Chrome runs `tests/fullwidth_display.html`: 19 assertions pass for
  initial and dynamically replaced text, Latin font stack selection, unchanged
  CJK/punctuation, password/textarea/editable content, option values, attributes,
  captions, preserved text and a separate iframe document. Tested with a local
  HTTP fixture serving the existing fonts/assets, not live television.
- `python3 -m unittest discover -s tests -p test_interface_fonts.py`: 5 tests
  pass, no skips. Existing fixture emits HTTPError cleanup ResourceWarnings.
- No font assets, CSS ranges, API/authentication, saved preferences or upstream
  programme data changed. Full media/Node suites were not rerun for this UI-only
  change; Node is unavailable locally. Subsequent authorized deployment to four
  hosts / six instances passes Node syntax checks in each candidate, exact
  script hashes, unchanged media/data/settings/security checks and HTTP 200
  no-store asset checks on every production port. See HANDOFF.md for targets,
  backups and Compose overlays. Existing browser tabs must reload the script.

# v0.31.1 automatic live reconnection — 2026-11-11

- `tests/test_auto_reconnect.cjs`: 20 assertions pass for default-on persistence,
  allowed timeout values, fatal-interruption delay, recovery cancellation,
  disabled mode, stalled-playhead threshold, progress reset, manual pause,
  hidden page and cleanup.
- Full isolated Python discovery ran 286 tests: 283 passed, 3 existing Intel
  capability tests failed because this desktop cannot expose `/dev/dri`, and
  8 skipped. The failures do not exercise browser recovery. Python compilation,
  installer syntax and all three candidate app/reconnect/locales syntax checks pass.
- B's complete existing Node suite passes. A's older UI passes the first 14 Node
  groups then its pre-existing i18n test cannot find `web/i18n.js`; that instance
  does not ship the i18n module. The new recovery test passes independently on A.
- Deployed incrementally to A8787, B8787 and A8788 from each instance's own
  running image. All three are running with restart count zero; internal assets,
  version and server allowlist match the candidates. Localhost unauthenticated
  HTTP correctly returns 401 on authenticated instances, so that probe is not
  counted as an asset-serving pass. A real forced network interruption in the
  user's Windows Chrome remains to be observed.

# v0.31.0 optional television theme — 2026-11-11

- Local headless Chrome tested Menu → Appearance, selecting the compact theme,
  immediate CSS switch, persistence after reload, and restoring the current
  theme. At 1440px the 288px channel rail is left of the 1087px player; at
  390px the rail follows the 354px player. No horizontal overflow in either.
  The test uses a static local page with synthetic channel rows, not a real
  stream or a physical phone. Visual screenshots are under `/tmp/taohub-theme-*`.
- `python3 -m unittest discover -s tests` ran 286 tests: 3 failures in existing
  Intel GPU capability tests on this host without GPU, 8 skips. These failures
  do not exercise theme code. `node` is unavailable locally, so the JavaScript
  Node suite and `node --check` could not run here; Chrome loaded the scripts
  and completed the theme interactions. `bash -n install.sh` passed.
- These checks use local source and synthetic channels; production deployment
  status is recorded separately in HANDOFF.md. No Git metadata exists in this
  workspace.
- Full source ZIP and tar.xz each contain 391 matching
  files with verified hashes, paths and modes. The extracted tar.xz passes
  `sha256sum --quiet -c PACKAGE.sha256` and `bash -n install.sh`. This does not
  certify a fresh Docker build or new machine install.

# v0.30.9 Chrome live-playback investigation — 2026-11-11

- User reports all channels on A/B8787 rewind to the start of the viewing session
  after 10–15 minutes, then disconnect; Windows Chrome, Standard mode; exact Chrome version pending.
- Production containers have no restarts/OOM and no full tmpfs evidence. A has an
  upstream interruption; B has downstream socket timeout/reset tracebacks. Those
  are not proof of the rewind's cause, and are not presented as fixed.
- Chrome reports native HLS "maybe". With the same synthetic fMP4 live stream,
  its native pipeline reports DEMUXER_ERROR_COULD_NOT_PARSE, while Hls.js advances.
  The old application chooses native HLS first. The fix prefers MSE/Hls.js outside
  Safari/iOS, preserving native-only fallback and Apple's existing native path.
- Two instance-specific candidates each pass 38 access/channel-ACL Python tests
  without skips, all 24/25 JS syntax checks, 13 engine cases, 51 control assertions,
  14 native-fullscreen assertions, 46 layout/orientation assertions and caption
  Node regressions. Each instance's four media binary hashes are unchanged.
- Initial candidate harness used a plural image-name typo, then was corrected and
  rerun; that infrastructure failure is not counted as a successful test.
- Actual-source probes on A/B run approximately 22 minutes each (1315.5 /
  1316.3 seconds sampled), without sequence reversal, encoder exit or reported
  source errors. At most 13 files / 1.84 MB are retained in these 600 kbps probes.
  Sampled audio/video PTS also advance. These are H.264/360p probes, not all-channel
  or original-quality certification.
- Google Chrome 152.0.7977.82 on Linux runs the full patched TaoHub UI for
  979.655 seconds of media / 990 seconds sampled wall time: Hls.js, no rewind,
  no fatal error, no playback error and no >15-second stall. The final buffer is
  [948.08, 985.941333] around the 979.655 playhead; the initial content is gone.
  This uses synthetic 320x180/25fps video with audio, real wall-clock timing,
  normal application heartbeats and reaper. Not the user's exact browser/device.
- Initial SSH-forwarded browser comparison was bandwidth limited and is not
  a clean playback pass.
  A local short fixture was initially retained after a hash-only navigation;
  an explicit document reload started the actual full-UI long test.
- After explicit authorization, both production 8787 instances are deployed
  together with stable stopped-data backups, their own original settings/media
  overlays and rollback images. Both run/restart0; four runtime hashes, 145 photos,
  media binaries, environment/security and data hashes are verified unchanged
  except for the authorized runtime update.
- This is not physical-Windows/phone, all-channel, HEVC or long-duration A/V-sync
  certification; the exact reported rewind needs the user's Windows Chrome retry.

# v0.30.8 sign-in / enforced site fonts — 2026-11-09

- Isolated Chromium at 1280x757 reproduces guest → actual sign-in form → guest
  with a pre-existing foreign JSON cookie on v0.30.7 (administrator API 403).
  Patched code reaches the administrator account/API with the same sequence.
  The user's exact Cookie header was not obtained, so this is a demonstrated
  matching failure, not proof of their browser's precise trigger.
- Full browser flow saves the administrator force policy, preserves an existing
  account preference, logs out to trusted guest access, ignores a conflicting
  device font, disables guest editing, restores the saved device font when force
  ends, and reapplies policy on focus. WenKai and Noto JP font loads complete.
- HTTP regressions cover public/private font policy, admin-only enforcement,
  revision conflicts, preserved account overrides, legacy logout and remembered
  tokens, dirty/duplicate/oversized cookies, trusted proxy Secure flags and ACLs.
- Each of three candidates passes 32 Python tests without skips, all 24 / 25 /
  25 web syntax checks and caption/player Node regressions; media hashes unchanged.
- All three production instances are running/restart0 with original environment,
  overlays, devices, security and data preserved. Only the authorized interface
  font policy is then changed to enforced WenKai/Noto JP; Latin remains each
  instance's original face, saved account preferences and all other data unchanged.
  Backups: v0.30.8-cookie-fonts-20261109/{a,b,a8788}.
  No real user credentials or browser cookies are included in these fixtures.

# v0.30.7 English fonts / shared defaults — 2026-11-08

- Four new Latin-only choices: local Arial / Times New Roman with bundled
  Liberation fallbacks, or explicitly bundled Liberation Sans / Serif. All eight
  original styles and the full distribution copyright / OFL match SOURCE.json.
- New HTTP coverage saves each choice as administrator defaults and confirms two
  other accounts plus public defaults inherit it; rejects those choices in Han,
  Japanese and unified fields. Private settings / revisions remain protected.
- Each of A8787, B8787 and A8788 passes 27 Python tests without skips, all 24 / 25 /
  25 web syntax checks and caption / player-control Node regressions. Four media
  binary hashes match each instance's own baseline.
- Isolated Chromium measures 390x844 and loads normal, bold, italic, bold-italic
  faces for all four choices. After saving site defaults, logout / reload produces
  a guest with the same Latin choice and no administrator scope. Initial CDP
  navigation remained about:blank; an explicit subsequent navigation completed
  the test, followed by a passing measured-viewport rerun.
- All three production instances are running / restart0, 17 updated hashes,
  145 photos, original persistent-data hashes, environment, mounts, device and
  security settings preserved. Eight new font styles return font/ttf and public
  immutable caching; scripts / CSS / APIs remain no-store. Backups / rollback:
  v0.30.7-english-fonts-20261108/{a,b,a8788}.
- No proprietary font binaries, real user account changes, real upstream stream,
  translation calls, fresh full media build or physical-phone validation.

# v0.30.6 interface fonts / trusted sign-in — 2026-11-08

- New isolated HTTP tests cover public asset allowlisting, private API rejection,
  administrator-only defaults, per-account overrides without cross-account data,
  revision conflicts, inherit/reset and rejection of arbitrary CSS/font values.
- A cached viewer HTTP Basic identity overriding a newly signed-in administrator
  cookie was reproduced before the fix. Session and remembered cookies now win;
  explicit login can still switch accounts. Trusted-network unauthenticated users
  remain viewers and logout returns to guest access.
- Local focused tests: 3 new tests plus 18 existing access-control tests pass.
  All three final candidates each pass 26 Python tests without skips, caption /
  player Node regressions and all 24 (A) / 25 (B and A8788) web syntax checks.
  All four media binary hashes equal each instance's own baseline.
- Isolated headless Chromium at desktop and 390px viewport loads the actual
  WenKai, Noto TC and Noto JP files; verifies site defaults, language-specific
  CSS selection and account persistence over reload. Separate trusted guest
  test verifies no administrator scope and local-device persistence. These are
  synthetic accounts with no real Tvheadend or external API calls, not physical
  iPhone/Android tests. Font preference reads create no file.
- Initial headless window-size 390 actually yielded a 500px viewport; the final
  CDP Emulation run measures 390x844. It also confirms interface selection does
  not replace the existing bilingual-caption font. Public versioned TTFs use
  immutable HTTP caching; scripts, styles and APIs remain no-store.
- Production postchecks pass on A8787, B8787 and A8788: running / restart0,
  15 updated file hashes and all 145 photos, original data hashes, environment,
  mounts / devices / security / overlays and four media binaries preserved.
  Backups: v0.30.6-fonts-login-20261108/{a,b,a8788}. A instances share source
  checkout, handled by accepting only the exact already-prepared source content.
- The five upstream font/license asset hashes match pinned SOURCE.json; no
  font binary, media dependency or broadcast receiver font was modified.

# v0.30.5 BML white / partial page regression — 2026-11-05

- Real NHK ONE entry (provided by the broadcast menu) was tested on the A host's
  network with the same single-request parent constraint. The old bridge loses
  parallel assets and raises an interpreter error accessing a missing binary
  table; only logo/video/background render. The new queue downloads the table
  and renders the complete text, diagrams, QR and remote navigation. Synthetic
  Tokyo receiver, no NHK account registration, login, survey answer or vote.
- The user's original screenshot click path remains unconfirmed; the identified
  failure is a demonstrated white/partial-page cause, not proof that all possible
  page-specific faults are fixed. Direct DN-template experiments and a local
  test-server disconnection were diagnostic attempts, not passed validations.
- Node regression covers a burst of 20 assets, FIFO and failure progress,
  unsolicited response rejection, disable/re-enable cancellation without racing
  an active request, and queued work stopped at the 8 MiB budget. All 18 Node
  scripts and all 24 web syntax checks pass. Fixed-lock BML rebuild preserves
  decoder / dependency lock / third-party license hashes.

- Final frame (no diagnostic hooks) also passes the normal d Data / close prompt /
  yellow NHK ONE route through the real HTTP startup and binary table, with full
  content rendered. Candidate suites A54 / B54 / A8788=61 all pass, no skips;
  seven Node scripts per image and unchanged four media binary hashes.

- Production v0.30.5 postchecks pass on all three instances: running/restart0,
  three updated runtime hashes, original environment/mounts/data preserved and
  private routes protected. Backups: v0.30.5-bml-queue-20261105/{a,b,a8788}.

# v0.30.4 NHK / commercial network compatibility — 2026-11-05

- Local TV settings / network regression: 17 tests, 16 pass / one missing local
  patched CCExtractor integration skip. Localhost API tests require running
  outside the restricted socket sandbox. Fake-IP fallback tests verify fixed
  authenticated TLS, bounded reads, credential exclusion, private and mixed
  answer rejection, malformed responses and no fallback for ordinary DNS.
- Final image suites: A8787 54 / B8787 54 / A8788 61 Python tests, all pass with
  no skips. Seven focused Node scripts pass per image. An intermediate harness
  lacked the frame-clock source mount; this was corrected and suites rerun.
  FFmpeg / FFprobe / MHEG / CCExtractor hashes equal each pre-update image.
- Actual bounded original-mux captures for NHK, NTV, Asahi, TBS, TV Tokyo and Fuji
  decode BIT / time / PMT / PCR / modules without decoder errors. Their six public
  online BML entry URLs return 200 with BML content. Captures remain private in
  /tmp, excluded from source and release packages.
- In all three candidate network environments, the exact empty NHK probe returns
  upstream 470 / BML 200 / unchanged byte 1, and Asahi public TCP/80 succeeds.
  B's host DNS returns proxy 198.18/15 fake IPs even for direct TCP DNS queries;
  fixed authenticated HTTPS DNS obtains real public addresses. System DNS and
  private-address rejection remain unchanged.
- Browser replay uses the production frame and synthetic Tokyo receiver values.
  NHK's empty probe succeeds and its connected-only survey appears, rather than
  the offline notice; Asahi's actual 3000 ms TCP check succeeds and its current
  programme page renders. No survey answer, vote or prize entry is sent. The
  fixture blocks other nonempty POSTs / telemetry, so this is not a full test of
  every broadcaster account / TVer ID / online submission / Hybridcast path.
  Earlier collapsed and PCR-free replay experiments were incomplete; final replay
  retains ordered metadata/PCR and permits a later d-key after startup.
- KonomiTV 0.14.1 visibly reports NHK connected on the user's non-Japan exit.
  Its public proxy wraps responses with default status 200; TaoHub narrows this
  compatibility to the observed empty NHK probe, retaining other error statuses.
- Three production instances deployed together with pinned rollback images and
  stable source/config/data backups under /root/harbour-tv-backups/
  v0.30.4-nhk-20261105/{a,b,a8788}. Postchecks: running, restart0, six updated
  runtime hashes, 145 numbered photos, unchanged environment / mounts / device /
  security configuration / persistent data; anonymous private routes return401.
- Installer/router regression: 37 tests pass. Installer and dependencies are
  unchanged; this does not repeat a fresh-machine full media compilation.

# v0.30.3 photo text / Always Allow — 2026-11-05

- Local receiver/account regression: 15 tests, 14 pass / one missing patched
  CCExtractor positional integration skip. The first sandbox run could not bind
  loopback sockets; rerunning outside that sandbox passed. Old receiver settings
  acquire the default false flag in memory without changing their on-disk file.
- All 18 Node scripts and all 24 web JavaScript syntax checks pass.
- Isolated Chromium: 32 combinations of desktop/mobile, page fullscreen, loading /
  buffering / error / radio and controls awake/asleep have left-aligned copy at
  the player's lower edge or above the controls as appropriate. Actual 3.5-second
  control timeout and pointer wake move the text correctly. Saved Always Allow
  survives editor reopen and a synthetic HTTP POST reaches the bridge without a
  dialog or approval call; no real broadcaster submission. Zero application JS
  exceptions in the final run. This is not physical iPhone validation.
- Host candidate suites: A8787 47 / B8787 47 / A8788 54 tests, no failures/errors/
  skips, including actual caption positional integration available in the images.
  Six focused Node scripts pass per candidate. Initial Node runs found missing/
  older development-only bml-build source paths in runtime images; the harness
  mounts the current three reference modules read-only to exercise those source
  tests. No production BML dependency or generated bundle changed. FFmpeg,
  FFprobe, MHEG and CCExtractor binary hashes remain equal to each original image.
- Production postchecks: all three instances running / restart0, all eight
  updated runtime hashes and 145 photos verified, old data/.env and original
  devices/groups/volumes/security preserved; private routes still require login.
- No new live broadcaster or translation request was made in this task. Existing
  network-off/manual-confirmation policy is preserved until the administrator
  selects and saves Always Allow. Ownership/ACL/generation and policy-revocation
  tests pass; the option does not bypass private-address restrictions or limits.

# v0.30.2 audio-only / CC spaces / 30-second backgrounds — 2026-11-05

- Local complete Python: 267 tests, 257 pass / 3 previously identified non-Intel
  sysfs mock failures / 7 dependency/private-fixture skips. Six new focused tests
  pass, including actual synthetic TV → 32/64/128 kbps AAC-only HLS. Recording
  policy additionally verifies audio-only bypasses irrelevant iOS video codec
  restrictions while retaining concurrency limits. All 18 Node scripts and 24
  web JavaScript syntax checks pass.
- Per-host isolated behavioural suites: A8787 161 / B8787 161 / A8788 168 tests,
  no errors/failures, one default-tool bitmap ARIB skip each. Each supplemental
  recording-policy / actual patched-ARIB test pair passes. Intel encode/Bob probes
  pass; FFmpeg/FFprobe/MHEG/CCExtractor hashes equal each previous image.
- Real bounded source samples on host A: CNN 8 MiB produces 14 C608 and 15 C708
  validated finite screen events; ESPN's first 8 MiB contained padding only. A
  second 17,334,272-byte sample (~46.7 s including bounded I/O wait) produces 31 C608
  and 33 C708 events. Both validate background-bearing spaces, NBSP native cues,
  37% opacity and actual 64 kbps target AAC output with one audio / zero video
  streams. No paid translation calls. Private captures/text stay on the host,
  outside source/release packages; no broadcaster configuration changed.
- Isolated Chromium desktop/mobile/page-fullscreen: generic radio title at lower
  left; Audio only toggles the audio bitrate field and disables video controls;
  CC opacity slider spans 0–100 and 37% paints correctly; error photos persist
  and change after a real 30-second wait. No JS exceptions. H.264 remains the
  initial codec default. This is not physical mobile/native-fullscreen validation.
- Three production instances deployed from their own media bases. Postchecks:
  running/restart0, 15 updated hashes and all 145 photos match, old data/.env
  hashes unchanged, original runtime devices/groups/volumes/security preserved.
  Authentication remains required for private assets/APIs.

# Photo player corner layout / 138 new photographs — 2026-11-05

- Both 8787 instances and 192.0.2.11:8788 deployed with existing authorization.
- All 138 source images and final crops reviewed via contact sheets; three crops
  refined to retain the bus roof, platform sign and tower tip. All 145 JPEGs have
  continuous numbering, 1920×1080 dimensions and no EXIF; 138 import hashes match.
- Local: 18 Node scripts / 24 web JavaScript syntax checks passed; six focused
  HTTP/account tests passed. Each Linux candidate: 24 HTTP/access/account tests,
  zero failures/skips, plus background/ghost/gag Node tests passed. An initial
  synthetic fixture used custom FFmpeg without lavfi; reran with /usr/bin first
  for fixture generation. No production media path changed.
- Isolated Chromium at desktop, 390px mobile and rotated page fullscreen verified
  zero player ghost images, exact radio caption, bottom-right text (12px right /
  54px bottom on mobile), and hidden radio card while buffering. No JS exceptions.
  This is not a physical iPhone/Android test or real broadcast session.
- Per-instance production checks: running/restart0, 147 updated file hashes match,
  all 145 numbered backgrounds present, old data / .env hashes unchanged, original
  runtime volumes/security/device/env retained. Photos require authentication;
  tests cover first/last/missing files and reject nonnumeric/traversal paths.
- FFmpeg, FFprobe, MHEG and CCExtractor hashes equal each instance's previous image.
  No dependency, vendor, BML build or codec changes; no GitHub upload.

# Account sign-in / BML persistence / photo backgrounds — 2026-11-05

See root HANDOFF.md newest section for scope, exact candidate/runtime hashes and
private backup paths. Three production instances deployed with user authorization:
both 8787 and 192.0.2.11:8788. 8788 application upgraded to the current source
snapshot, retaining its own media binaries and data volume.

- Candidate behavioural suites: A8787 153 / B8787 153 / A8788 160 tests, no failures,
  one default-FFmpeg bitmap ARIB skip each. Final per-image six tests all passed,
  including actual bitmap ARIB clear/expiry and five saved-login/account tests.
- Existing media binary hashes and advertised decoder capabilities matched old
  images; all three actual Intel encode/Bob probes passed before and after rollout.
- All 18 Node scripts / 24 web JavaScript syntax checks passed locally. Locked BML
  rebuild preserved decoder and third-party notice bytes. Seven JPEGs are exactly
  1920×1080, stripped of original EXIF metadata.
- Local complete Python suite after the fix: 259 tests, 249 pass / 3 known mock
  failures from the ARM host's real non-Intel renderD128 vendor / 7 dependency skips.
  Linux candidate tests cover those Intel mocks successfully. Initial fixture failures
  from custom FFmpeg without lavfi were rerun with /usr/bin first in fixture PATH.
- Isolated Chromium verified loading/radio desktop and mobile layout, saved checkbox,
  HttpOnly/SameSite persistent cookie and automatic sign-in on reopening the page.
- Production postchecks: running/restart0, new source manifests matched, old persistent
  files and .env unchanged, runtime security/device/volume settings preserved; login
  public and protected APIs/assets 401 without authentication. No real TVH stream,
  paid translation, interaction submission or physical handset test was performed.

# ATSC broadcast positioning / global CC / BML policy — 2026-11-05

Explicitly authorized and deployed to both main 8787 instances in one batch at
11:32 UTC. Each was preflighted against its own tested candidate, stopped for a
stable data backup, then recreated with its existing Compose files and
`--no-build --pull never`. Both are running with restart count zero. At activation,
data and .env hashes matched; UID, environment, GPU/media mounts, security, tmpfs
and volumes were preserved. Host/runtime manifests match (25 files on A, 28 on B).
A's 8788 Id/Image/StartedAt is unchanged; B has no such second instance.
Each private backup is `/root/harbour-tv-backups/tv-cc-network-20261105T075442Z-final`,
with rollback script and stable data snapshot. Rollback does not overwrite data/.env.
See HANDOFF for exact image/container hashes and per-host preservation.

Production postchecks on both: CC engine available; broadcast positioning is the
default, networking remains false, and reading the new settings creates no files.
Login/public touch guard return 200; unauthenticated CC/receiver/channels APIs and
app.js return 401. Actual media capabilities and unchanged FFmpeg/FFprobe/MHEG
and datacast adapter hashes match each tested candidate. No external BML request,
real submission, account change or paid translation was made by these checks.

After activation, A's production container also processed the existing bounded
private CNN capture through paced FFmpeg compressed-video copy: six positioned
screens, finite hide times, no decoder error and zero translation calls. This
checks the deployed caption pipeline, not a new live capture or physical phone.

Commands run from the application directory:

```sh
PYTHONPATH="$PWD/../../v23-pythondeps" ARIB_FFMPEG="$PWD/../../arib-build/ffmpeg-7.1.5/ffmpeg" python3 -m unittest discover -s tests
for test_file in tests/*.cjs; do node "$test_file" || exit 1; done
for script in web/*.js; do node --check "$script" || exit 1; done
bash -n install.sh cc-build/build.sh
# Existing bml-build/node_modules were installed from the unchanged lockfile.
node bml-build/build.cjs
```

Local result: **255 Python, 250 pass / 5 skip**, **16 Node scripts pass**, web JS
and shell syntax / diff checks pass. Skips are missing private AVS sample,
default bitmap-ARIB fixture and three Linux CCExtractor integrations. The latter
three (including the new top/relative-anchor position fixture) ran on both Linux
candidates. BML Node decoder bundle is unchanged; the isolated frame was rebuilt.
New tests cover global revisions/admin write/viewer read, stable unset receiver
values/leading zeros, malformed CC records, positioned WebVTT/escaping,
bottom-original/Chinese separation, origin and DNS restrictions, pinned TLS/HTTP
transport, no credential/cookie forwarding, size bounds, ownership/revocation,
receiver generation and one-use submission approval replay.

Per host: a network-isolated/read-only candidate with temporary /data and /tmp
ran **100 tests, all pass, zero skip**:

```sh
PYTHONPATH=/app/tests FFMPEG=/usr/bin/ffmpeg FFPROBE=/usr/bin/ffprobe ATSC_TEST_ENGINE=/usr/local/bin/ccextractor FIXTURE_FFMPEG=/usr/bin/ffmpeg ARIB_FFMPEG=/usr/local/bin/ffmpeg python -m unittest   test_tv_settings test_atsc test_translation_runtime test_recordings   test_processing test_transcoding baseline_datacast test_channel_access
```

`baseline_datacast` is that host's existing datacast test file, copied into the
isolated test mount; the old adapters are deliberately unchanged. An initial
broad run used newer adapter tests and custom FFmpeg without fixture lavfi,
and failed. Those failures were not counted as passes. Media preservation is
checked separately with each host's actual device, group, router and RO library
binds: ARIB/AVS+/Intel encode/Bob true on both; DRA remains true on A, false on B.
FFmpeg/FFprobe/MHEG binaries and unchanged datacast adapters match each base hash.
CCExtractor's 708 summary can return NO_CAPTIONS (10) despite structured stdout;
the actual-position test accepts only 0/10 and requires validated nonempty text,
expected colour/anchors and finite hide time. The ordinary SRT assertion was
updated to check independent positioned/bilingual cues, not adjacency of text.
The recording HEAD test now traces the HEAD response instance, avoiding a race
with the previous GET's final EOF read; production download code was not changed
for this test adjustment.

Actual SlingTV CNN: bounded 4,325,376-byte TS on host A; 608=5 and 708=6 positioned
screens; paced FFmpeg compressed video-copy -> caption session=6 screens, no
caption decoder error, finite event bounds, zero translation requests. An
unpaced whole-file trial exceeded the intentional 2MiB queue; the paced trial
matches the recording readrate/live input contract. No private media/text was
added to repository or packages. ABC was not sampled again in this task.

Desktop browser inspected the settings dialogs and synthetic top-left /
bottom-right originals with Chinese. This is not physical iOS/native caption
appearance validation. No external BML GET or real vote/POST was sent; network
and consent tests use mocks. Network defaults off and exact origins must be
configured by an administrator. Cookie/CAS/geo-restricted broadcaster services,
full 708 window effects, physical mobile devices and long-play A/V remain limits.

# iOS雙擊與Now新聞台，同批兩主機 — 2026-11-05

- 使用者要求後續兩台同批更新，並要求完全停用iOS Safari／PWA雙擊放大及調試192.0.2.11的Now新聞台。本次按這些當前修正／更新要求，兩台先準備各自候選與來源備份，再同批停止8787、備份穩定data snapshot、更新及啟動。兩台均running／RestartCount0；192.0.2.11的8788 Id／Image／StartedAt不變。沒有沿用舊部署授權作無限授權。
- 新web/touch-gestures.js共用於主頁／登入／離線頁及BML iframe；iOS第二次touchstart取消預設，touchend補回mousedown／mouseup／click一次，dblclick取消預設。27項行為assertions含連按2／3次、不同按鍵、iPad桌面UA、非iOS不攔、拖移、多指、取消、長按、disabled／已卸載節點及重複安裝。CSS涵蓋頁面、popup及BML內全部元素；不放寬iframe opaque sandbox／CSP／訊息來源檢查。
- 使用既有package-lock由npm10.9.4 ci重建BML，未更新依賴。npm由bundled pnpm dlx啟動，cache放/tmp。web/bml-frame.html包含共享手勢guard及touch-action；bml-decoder.cjs、package-lock、BML-THIRD-PARTY notices與原版無diff，MHEG vendor無變。
- Now新聞台130原probe返回H264但width／height0、rate90000／avg0；8MiB有界私人捕獲有SPS/PPS／IDR、無scrambling／TEI。相同資料從pipe以舊2秒／3MB探測重現失敗，4秒／6MB則1920x1080 progressive50。直播與錄影參數一併改，原6MiB直播輸入、2MiB metadata與16秒／20秒timeout保留。
- 192.0.2.11候選實播Intel H264、Intel HEVC、CPU H264各15秒，均ready、encoder仍運行、無playback error／encoder error，1280x720／50/1／AAC。部署後正式Intel H264再15秒通過同樣檢查。全部subtitle_translation=off，未呼叫付費翻譯；診斷session已關閉。未實測Now錄影或長播lip-sync。
- 本地Python248項：244 pass／4 skip（AVS私人sample已不存在、預設bitmapARIB、兩項LinuxCCengine integration）；首次仍指定舊AVS_TEST_SAMPLE而error，去除失效環境指定後完整重跑通過，不把缺sample視作媒體通過。15組Node、全部web JS語法、installer bash-n、diff check通過。第二主機候選另跑27項Node guard assertions通過，兩台media capability／binary hashes保留。
- 兩台備份均/root/harbour-tv-backups/ios-now-20261105T012039Z（各自內容，dir700、private files600、rollback700；不自動還原data／.env）。192.0.2.11 imagea9a941e9781a35de26715d620eff44e84cbb924e518d40c06d685c6eef241d2e；192.0.2.12 imagefb2524102d3405eac4e61ddeb8c96bebbbb173efe1306dd431fe03c3fb008860。原data／env hash一致；原uid／security／GPU／Compose overlays維持，各自host/runtime修補檔hash一致。新touch-gestures.js200，app.js／channels401；只公開無憑證的通用手勢程式，其他API不放寬。
- 實體iPhone／iPad的Safari／PWA未實機驗證；另嘗試desktop WebKit touch emulation，但缺webkit-2336 binary，launch失敗，沒有當作通過或下載另一套瀏覽器。27項事件測試驗證攔截與按鍵語義，不能代替實體OS縮放行為。沒有全局user-scalable=no、沒有聲稱能關閉iOS系統輔助使用縮放／原生影片OS手勢。

- 最後再次核對：第一台僅playback-preferences.json於部署後有變動，沒有覆寫／還原，來源未追溯；其他data／env一致。第二台data／env全一致。部署當下的hash結果與此後續變化分開記錄。

# ATSC／Sling字幕候選驗證 — 2026-11-04

- 固定CCExtractor0.96.6（C＋Rust708）、GPAC2.4.0與Corrosion0.5.1已在Linux建置成功，完整matching source／Rust vendor licenses保留；最初磁碟不足經使用者授權只清未使用Docker build cache，回收11.37GB。沒有prune容器、映像、資料卷或備份。
- 本地完整Python248項：245 pass／3 skip（預設FFmpeg缺bitmap ARIB、兩項需Linux CC引擎的integration）；該ARIB clear／expiry／TIME以patched FFMPEG／FFPROBE單獨一項pass。隔離Linux候選的test_atsc共12項全pass，含真實608／708約1秒顯示／4秒清除、同一FFmpeg copy字幕clock、CPU H26460000/1001及mock英中雙語native WebVTT。前一輪完整14個Node腳本／所有JS語法通過，新增translation UI16assertions另通過；shell語法／diff check通過。
- 私人16秒CNN捕獲：608 CC1解5cue、708 service1解6cue，內容不進文件／Git。第一次ABC樣本有A53但無文字；另遇Intel H264 VAAPI塞A53 SEI超出8192byte header而失敗，加入選CC時-sei:v -a53_cc（CPU-a53cc0）避免重複內嵌，copy支線保留來源。
- 修正後真實ABC5001與SlingTV-CNN5007各42秒隔離短播，正式data volume唯讀、subtitle_translation=off。ABC：Intel Bob、H264／AAC、1280x720、60000/1001，7cue／7native WebVTT cues；CNN：HEVC／AAC、1280x720、30000/1001，24cue／24native WebVTT cues。ready=true、encoder仍運行、playback／caption無error；測後關閉診斷session，沒有付費API呼叫。短probe可從結構完整A53 padding保留字幕選項，廣告沒有文字時不做ASR。
- 候選能力探測CC／ARIB／AVS+／DRA／Intel encode／Intel Bob全true，host FFmpeg／FFprobe、bundled FFmpeg及MHEG binary hash保持原來值。此次主機保留原system-ffmpeg＋arib-fallback，不覆蓋成另一部主機的多語言版本。
- 使用者已授權後備份並部署／重啟192.0.2.11:8787，正式後測兩台各42秒，均22cue／native WebVTT、ready、無error，場率／codec同候選；paid translation off。最後固定CC1–4／708service1–6索引避免active排序改變保存選項；Linux12項再次全pass，再部署後正式index檢查通過，未重複無關媒體短播。最終image03da0d815853ef4026699ba30def2b19744463cec2c79a738e55d63dbc1f07ec、restart0，data／env／UID／GPU／security保留，8788 Id／Image／StartedAt一致。第一次Binds次序誤判曾自動回退，已修正；最終備份131004Z，整項功能前原版回退備份130338Z，詳見根HANDOFF。login200、channels／app.js401。
- 只驗證英語來源及常用服務，沒有宣稱所有708樣式／語言。完成cue於字幕更新／清除後到達，長時間靜止字幕可能較遲；翻譯逾期不延長cue。阿里英文實際付費回覆、實體iOS／Android原生全屏渲染、長播lip-sync、真實ATSC錄影／seek未實測；mock翻譯及短播不能代替這些驗證。

# iPad 播放器手勢／重複服務 MHEG 身分 — 2026-11-02

- 播放器 shell 新增 touch-action:manipulation，阻止網頁雙擊縮放並保留平移／雙指縮放；沒有修改全頁 viewport 或原生影片全屏。播放器控制列51、native fullscreen14、geometry/orientation46 assertions通過，實體iPad手勢仍未驗證。
- 192.0.2.12 原MHEG引擎存在且可啟動。TVB Plus／無綫新聞台各映射兩個服務，分別具有相同SID82／83、ONID32766、TSID1；舊單映射mux resolver令MHEG身份辨認失敗。新獨立identity callback只讀既有連線的idnode，最多8映射，必須全部具相同完整triplet；不選候選mux、不開額外串流，original-mux後備仍只接受一映射。
- Python完整suite235項（234 pass／1預設bitmap ARIB skip），已指定patched ARIB_FFMPEG及私人AVS fixture；新增錯誤隱匿測試後，datacast模組20項另行通過。涵蓋相同／不同triplet、缺失／非法identity、有界映射、連線綁定、不開mux、遲到callback及憑證錯誤隱匿，並保留未登入／非擁有人／撤銷授權及錄影隔離回歸。14個Node腳本、web JS語法、installer bash-n及diff check通過；MHEG53個vendor hash全符，未改vendor／build／BML bundle。
- 使用原媒體映像作候選，只回補server.py、datacast.py、web/style.css。候選以正式資料卷唯讀測兩台真實pass feed：TVB Plus10.4秒／121sections，新聞台7.1秒／77sections，MHEG loaded、PNG存在，紅／黃鍵後frame改變，無error；沒有翻譯呼叫或設定變更。初次Dockerfile以sha256當FROM名稱解析失敗，改為核對原image的本地tag後build成功。
- 使用者明確授權「部署並重啟8787」後，備份並只更新192.0.2.12既有project；image529b819ba25621fccaa1f30ebe90b9928d8fdbade15a1b0503744c537222c6d8、running、restart0。正式再測TVB Plus6.2秒／66sections、新聞台6.0秒／63sections，兩者loaded／有PNG／按鍵後frame改變／error=false。FFmpeg、FFprobe、MHEG binary hash不變，AVS+／ARIB／Intel Bob probes通過；.env與4個原資料檔、原env值／UID／security／GPU／volume保留。後檢查初次只因env陣列次序誤判，改成key/value比較後全通過；login與CSS200、channels／recordings／app.js401。
- 實機瀏覽器渲染、iPad雙擊、長時間聲畫同步未測；不將引擎PNG／按鍵短測當作完整手機驗證。沒有改TVH mapping／帳戶／翻譯、沒有連192.0.2.11、未重包server ZIP或Git提交。備份／rollback細節見根HANDOFF。

# ARIB／錄影資料放送修正 — 2026-10-31

- 已確認此次 SSH 主機的 8787 使用舊 AVS+/DRA host FFmpeg，沒有 libaribcaption；8788 ordinary image 有 ARIB。兩個容器的 /app 47 檔雜湊相同。沒有直接用 ARIB-only 映像取代舊 DRA 工具；新 optional arib-router 對非 ARIB 命令原樣 exec 舊工具，ARIB 使用 bundled executable／container driver。
- 五項 router tests 通過：能力合併、缺 ARIB 後備、舊工具失敗傳遞、ARIB driver 選擇、其他命令／含特殊字元參數不變。installer 32 項通過，包括新 --arib-fallback 與保留 overlay；Compose 合併檢查仍為 host network、read-only、group991、原 GPU device／data volume，新增唯讀 adapter 目錄。
- Python 全套 231 項：230 通過、1 項 bitmap ARIB 因預設工具跳過；再以 patched FFMPEG／FFPROBE 單獨跑該 bitmap clear／finite expiry／TIME 測試通過。ARIB text/mock translation 和 private AVS fixture 已由對應 ARIB_FFMPEG／AVS_FFMPEG 跑到。最後追加「等 seek／playlist ready 後才 tee」後，recordings 14 項再通過。14 個 Node test scripts、web/*.js 語法、install.sh／router bash -n、git diff --check 通過。初次 Node 命令因 PATH 無 node 失敗，改用已安裝 bundled Node 絕對路徑後通過。
- 實際日本錄影有 MPEG2 1440x1080、30000/1001、日文 ARIB；原檔前8 MiB 收到10個 BML模組。新回放經原 SourceBridge 同步觀察已交付位元組，不另開來源；Data start 的錄影 receiver 無 live mux fallback。未登入／非擁有人／撤銷頻道權限仍拒絕，bridge HEAD 不 tee、讀取每塊<=64KiB、關閉後清 callback。
- 實機隔離測試曾發現 seek/probe 的突發資料令小輸入 queue 溢出；先分32KiB／16MiB有界排隊，再將 tee 延至第一次可播放 status，避開 seek bootstrap。最終候選的 H.264 iOS／HEVC standard 均為1280x720、60000/1001、AAC、Intel Bob，ready=true、error=null、影像 stddev約71；各自收到6／9個 BML模組後即停止測試，data error=false。早期候選24模組結果不是最終 gate 版本；其中一輪 H.264 有 queue error，已修正後重測。
- 原 ARIB 文字抽取成功（1166個 ASS events，未輸出原文）；所有測試明確關閉付費翻譯，data volume唯讀，測前後JSON hash相同。日テレ直播後端約2.5秒收到7模組，桌面PWA曾繪出完整資料頁；稍後舊正式播放器另報Unable to decode，沒有把短暫顯示當成長播正常。
- 最終候選沿用原8788 ordinary runtime（與8787相同/app）加三個最小後端修正及 adapter；原有 FFmpeg/libaribcaption／ARIB patch notices保留。完整重複build因慢速下載主動取消，沒有宣稱該次build成功；最終使用已存在且核對過的 ordinary runtime。
- 使用者明確授權後，192.0.2.11 的8787已備份並部署／重啟，8788容器／映像／啟動時間不變。最終image為8c9c0d7c64dbdd6e043b51ddd281a16df604fbaa2484947229edfde44a80996e，running、restart0；三個Compose檔保留原system overlay並加arib-fallback。備份／rollback細節見根HANDOFF。正式容器ARIB／AVS+／DRA與Intel encode／Bob probes通過；原.env、7個persistent檔雜湊不變，原security／UID／GPU／data volume保留，host／runtime修補檔一致。未登入login200、recordings／channels／app.js401。初次後檢查因shell引號錯誤失敗，改用stdin Python後全部通過。
- 部署後正式容器再次測Keroro錄影：H.264 iOS與HEVC standard均1280x720、60000/1001、AAC、ARIB原文啟用、Intel Bob、ready=true／error=null；RGB stddev71.01／64.83，各收6個BML模組後停止，data error=false。關閉付費翻譯、測後清理診斷session、設定hash不變。實體iPhone／Android、長播聲畫同步、實際錄影BML畫面／遙控／暫停／seek對時及真實DRA節目仍待確認。未提交／推送，未重包舊server ZIP。

# Android 客戶端 0.1.0 — 2026-10-31

- 新增獨立 android-client/；伺服器與媒體程式碼不變。JDK25／官方 Android35 SDK：`bash android-client/test.sh` 33 JVM URL assertions、manifest/native boundary 通過；兩個 shell script 的 bash -n 通過，aapt2／javac／D8 建置及 apksigner v2/v3／zipalign 驗證通過。APK manifest 僅 INTERNET、min26／target35，icon 與既有 icon-192.png hash 相同。
- 沒有 Android 實機／emulator；不宣稱實際 UI、重啟保存、Basic Auth、全屏／旋轉、影音／字幕／d Data 或下載已實測。詳細待驗清單與固定 SDK 來源見 android-client/README.md 和 SDK-SOURCE.json。
- 沒有部署或外部 API 呼叫，未重跑不受影響的 server/media suites；Android build／SDK／簽署密鑰不進入 source ZIP。既有 server v0.30.1 驗證記錄在本文件原有後續段落。

# v0.24.1 TaoHub 驗證 — 2026-10-27

- Python 全套 171 tests：170 通過、1 項原文 ARIB 媒體測試跳過；該原文測試已在 v0.24 同工作階段使用補丁二進位單獨通過。本次未變更影片及原文字幕編碼命令。
- JavaScript 273 assertions、全部 web/*.js 語法檢查及 HTML ID 唯一性檢查通過。
- 使用者提供的另一條日テレ channel/pass 串流：25 秒 32,374,784 bytes，只有影片、音訊、兩條 ARIB 字幕及 PSI；無 DSM-CC PID／component。其原始 mux 在 20 秒內解出 137 個 moduleDownloaded、6 組 moduleListUpdated，並含 BIT、TOT 及 ES 事件。已定位為 Tvheadend channel/pass 路徑省略資料，並非原台沒有資料廣播。
- 獨立 Linux 容器驗證自動後備：由 channel feed 切換至 original_mux，generation=2，接收 18,677,760 bytes，137 個模組、無錯誤，programInfo.serviceId 僅 1040。測試後均關閉串流及解碼器。
- 新增單一服務映射、固定播放頻道及連線快照、Service ID 範圍、禁止任選多重映射服務、替換解碼器不混合兩條 TS、錯誤不外洩 URL／憑證，以及字幕 component 不誤判為 BML 的回歸驗證。
- 原生全屏選擇維持優先：iPhone Auto／Native 即使資料頁已開啟仍使用原生影片全屏；資料頁留在頁面，選 TaoHub page 可連同資料頁全屏。
- 遙控器位於右側 Remote 分頁；tab 左右鍵／Home／End 切換維持 roving tabindex。資料源切換會重建隔離 BML frame，避免沿用舊 service／輪播狀態。
- Tvheadend 只做讀取與短暫串流測試；未修改 pass profile、stream filters、服務映射或帳戶權限。

# v0.24 TaoHub 驗證 — 2026-10-26

## v0.24

- Python 全套 166 項測試：165 通過、1 項補丁 FFmpeg 測試跳過；再以 FFMPEG／FFPROBE／FIXTURE_FFMPEG 指定二進位單獨執行該 ARIB 原文清除及 TIME 測試通過；包含實際 ARIB 輸出及 mock 翻譯同時鐘測試。新增 DSM-CC 快取初始化、去重、輪播版本替換、記憶體界限、帳戶擁有權、頻道授權撤銷及受保護字幕媒體路徑測試。
- 新增 iPhone 原生全屏選擇測試，驗證 iPhone Auto 直接呼叫 video.webkitEnterFullscreen，不啟用 CSS 劇院模式；資料廣播開啟時保留頁面模式。保留幾何及方向鎖回歸測試。
- JavaScript 全套 273 assertions 通過；新增原生 HLS／URL-backed WebVTT 切換、字幕預載及換軌前不清除上一條已就緒字幕等測試；所有 web/*.js 語法檢查通過。
- 使用者授權的 TS 樣本實際解出 137 個 DSM-CC moduleDownloaded、6 組 moduleListUpdated、PMT、節目資料及多個 ES 事件。Tvheadend 清除 PAT/PMT reserved bits 的重封裝已相容；CRC 驗證仍存在。
- 隔離 WebKit 中實際呈現日本 BML 首頁、新聞、天氣及選單。電視串流同時以 CPU Bob 59.94p 播放，AV 平面跟隨 BML 視窗；修正 visibility:hidden 導致 iframe 動畫佇列停止，以及跨 color-scheme 導致白色 iframe 背景的問題。資料頁在 opaque sandbox 中執行，無網路、表單、應用儲存及登入憑證存取能力。
- WebKit 原生 HLS 播放 720p50 合成影片，URL-backed WebVTT 的日文與中文均可見，沒有 DOM 字幕圖層。此環境不提供 iPhone 的 webkitEnterFullscreen，未宣稱 iPhone 實機、OS 自動旋轉或原生全屏的字幕已實機驗證。請在實際 iPhone 上確認，系統方向鎖不能由網頁解除。
- web-bml 1.0.1 及字體隨包提供，fast-xml-parser override 5.7.0，npm production audit 0 已知弱點。部署只需要預先建好的 bundle 及 Node.js 22，不需要 npm 或 node_modules。
- 本次驗證沒有呼叫付費翻譯 API；私人測試串流 URL、授權 query、錄下的 TS 及解碼內容只留在 work，不進入更新包或前端。

- 已在 Linux 建置及啟動 v0.24，保留原 compose.yaml、.env 及持久化設定。來源備份及舊映像 tag：/root/harbour-tv-backups/v0.24-20261026-220716。正式容器 running、RestartCount=0，Node.js v22.23.4，11 個程式／前端／bundle 雜湊與測試版本一致；未登入 /api/status 繼續回覆 401。
- 部署後在實際容器內以使用者提供的直播串流跑 20 秒：收到 38,535,168 bytes，137 個 moduleDownloaded、6 組 moduleListUpdated、3 個 programInfo、1 個 PMT、64 個 PCR、47 組 ES 事件，無錯誤。測試已結束並關閉串流及解碼器，沒有觸發翻譯 API。

# v0.23.3 TaoHub 驗證 — 2026-10-25

## v0.23.3

- Python 全套 160 tests：159 通過、1 項依賴補丁 FFmpeg 的原生 ARIB 測試跳過；再以該真實二進位單獨執行該 ARIB 媒體測試通過，涵蓋 Standard／iOS 的原文燒入、TIME、CS 及有限顯示時間。
- JavaScript 242 assertions 通過，所有 web/*.js 經 Node --check。新增頁內字幕時鐘、換行合併、遲到譯文不復活、seek、清除及停止後移除事件監聽驗證。
- 使用真實本機 FFmpeg 產生 HEVC 720p50 + AAC fMP4 HLS；hvcC 顯示實際 codec 為 hvc1.1.6.L120.90，原 master 卻為 hvc1.1.4.L120.B01。WebKit 同頁比較：原清單 currentTime 前進、readyState=4，但 videoWidth/videoHeight 為 0；修正清單的影片尺寸為 1280×720、正常顯示測試圖並持續播放。影像分段完全相同，只改清單的 CODECS。
- 隔離 WebKit 預覽實際播放 iOS 兼容模式；合成 ARIB 的日文與 mock 中文在頁內字幕層可見，TaoHub 全屏時的可存取樹仍包含兩種語言。原生 iPhone／iPad 實機、PiP 及 AirPlay 未在本次驗證，不把桌面 WebKit 當作實機測試。
- hvcC 的 profile space、高 tier、反序 compatibility bits、多個 constraint bytes、失效／缺失／超界 box 及 H.264 清單不變均有回歸測試。修正仍在原來通過身分與媒體授權的路徑內進行。
- 本次前端與本機媒體驗證沒有呼叫真實翻譯 API；不改翻譯密鑰、TVH 設定、帳戶權限或收看參數。
- 使用者原 Linux Intel 容器以合成 1080i ARIB 樣本驗證五條流程：CPU BWDIF、CPU 反交錯＋Intel 編碼、全 Intel Bob 的 iOS H.264 均輸出 1280×720、50p，取樣解碼均找到 12 幀字幕畫素；Intel Bob HEVC 輸出 1920×1080、50p 亦找到 12 幀。翻譯文字分流模式成功抽到 5 項 ASS 事件、影片沒有重複燒入原文，符合設計。此測試沒有呼叫翻譯 API。
- Linux Intel HEVC 同樣重現 master 硬編碼 hvc1.1.4.L120.B01，而該輸出的實際 hvcC 應為 hvc1.1.6.L120.B0。390×844 預覽確認字幕可見且位於播放器內，手機全屏的可存取樹仍保留日中兩行。
- 已在原 Linux 主機備份十項變更及舊映像，沿用原 compose.yaml 重建並啟動 v0.23.3。六項程式／前端雜湊與本機測試版一致；更新後使用實際 Intel 初始化檔確認新 HEVC 清單修正，版本、字幕元素、新側邊標語及 service worker 均已部署，未登入 API／字幕程式仍返回 401。容器運行正常、重啟計數 0。沒有修改 .env 或持久化設定。
- 測試串流與兩個本機預覽服務已停止，臨時頁籤已關閉，瀏覽器 viewport 已還原。畫面截圖為合成字幕及合成影片測試，沒有使用者密鑰。

## v0.23.2

- 只修改雙語文字軌的前端排版：每個語言內的 CR／LF／Unicode 換行合併為空格，保留中日語言之間的換行、設定的順序及 HTML 字元轉義。譯文尚未返回時亦合併日文。長句仍按播放器寬度自動折行。
- 現有 JavaScript 231 assertions 全數通過，所有 web/*.js 經 Node --check；另外直接驗證日文及中文多行、反向排列、譯文待定及標記字元情況。
- 不改翻譯請求文字、快取、用量、字幕時序或關閉翻譯的廣播字幕流程；本次不需要額外呼叫翻譯 API。
- 已在原 Linux 主機備份本次變更及舊映像，沿用原 compose.yaml 重建並啟動 v0.23.2。容器內三項前端檔案雜湊與本機測試版相同，新版 service worker 已由正式 HTTP 服務回傳；未登入的 API 及字幕程式仍返回 401，容器運行正常、重啟計數為 0。本次未另作真實裝置或直播字幕的目視測試。

## v0.23.1 既有驗證

### 已完成

- Python 全套 158 tests：157 通過、1 項既有環境相關測試跳過。使用 ARIB_FFMPEG 指向本機以同版本 FFmpeg / libaribcaption 及新補丁重編的真實二進位；7 秒即時媒體測試已執行而非跳過。
- JavaScript 231 assertions 通過，所有 web/*.js 經 Node --check。
- ACS3-HMAC-SHA256 簽名在離線狀態與官方 Alibaba tea-openapi 0.4.3 SDK 逐字比較相同；加入固定合成向量回歸測試。沒有使用用戶 AccessKey。
- 真實 FFmpeg HLS + ASS 同一輸入時鐘，首個影片 PTS=0。即時模式在 EOF 前已讀到字幕並取得 mock 譯文，驗證 TIME 不誤清除、CS 清除、有限顯示時間、50p 輸出與真實 OpenCC 繁中轉換。原始 patch 在乾淨 FFmpeg 來源上 fuzz=0 dry-run 成功。
- 額外以既有日文 ARIB 樣本驗證 Unicode 日文抽取與 50p HLS 輸出，沒有呼叫翻譯服務。
- 設定原子保存 0600、空白保留憑證、清除、管理員／一般帳戶遮蔽，來源字幕 API 的登入、擁有權及頻道授權撤銷均測試。共享同句 single-flight、額度跨重啟持久化、保守失敗計量、錯誤後暫停、無敏感 provider body 外洩及字幕遲到不延長顯示時間均已測試。
- 本機 WebKit 原生 HLS 實際播放，確認雙語字幕出現在影片底部、播放器繼續前進。字幕缺席時清空畫面。在隔離 mock provider 預覽重複播放多次後用量仍為 14 字／3 請求，符合共享快取。檢查管理員設定頁、儲存、390×844 手機版；截圖不含真實憑證。預覽伺服器已停止、臨時瀏覽器頁籤已關閉、viewport 已還原。
- 經使用者授權的 SSH 連線查明真實阿里 HTTP 403 / NoPermission，RAM 診斷為 TranslateGeneral 的 SubUser ImplicitDeny。使用者附加授權後，合成文字請求成功（約 708 ms）；24 秒獨立 NHK ARIB 直播測試取得 7 段字幕、7 段中文，請求約 578–770 ms，360p50 HLS 已就緒。臨時串流測試完成後已停止，沒有修改 TVH 權限、.env 或翻譯憑證。
- 新增 HTTPError 真實錯誤格式的合成回歸測試：安全代碼、RAM 提示、Secret／provider body 遮蔽、超時及網絡診斷、成功耗時、錯誤冷卻期間保留原因與成功後清除。字幕警告顯示、成功清除及停止播放清除均有前端回歸覆蓋。
- v0.23.1 已在原 Linux 主機完成備份、沿用原 compose.yaml 重建及重啟；映像內七項程式／前端檔案雜湊與本機測試版本相同。正式服務正常運行，未登入 API 仍返回 401。更新後再以既有設定取得真實繁中譯文，成功請求約 477 ms，診斷為 completed=1、last_error=null。未更改額外播放延遲。
- v0.23.1 的隔離 WebKit 預覽以合成 NoPermission 驗證播放資訊下方的警告可見、文字無溢出，停止播放後清除；截圖為模擬錯誤，並非正式服務當前狀態。臨時頁籤及伺服器已關閉。

## 實作界線

- Alibaba TranslateGeneral 中國站固定 HTTPS 端點。只送選中 ARIB 軌文字，非 OCR、語音辨識或整段影片上傳。
- 雙語模式在下方排日文及中文，不保留廣播原字型與位置；關閉翻譯並重新播放恢復 bitmap 原文。沒有 duration 的字幕最多 15 秒，新字幕／CS 仍會提早清除。
- 只含 TaoHub 管理的單機每月保守預留計數（香港時間），不是阿里後台帳單或免費餘額。預設 900,000 字，failed/timeout 不退款、不自動重試。其他應用或主機的阿里用量不在本機計數內。
- 翻譯快取為有界記憶體快取，重啟或設定 revision 改動可再次產生翻譯用量。影片流與翻譯工作分離，翻譯不可用時以日文文字軌繼續顯示。
- 已驗證阿里真實服務端驗簽、權限及有限直播請求；沒有核對阿里付費帳單、免費額度或長時間翻譯品質。請求均計入現有保守用量限制。
- 沒有在本次實測 Linux Intel GPU、ARM Docker build、真實 iPadOS / Android / PiP / AirPlay / 外部 HLS 播放器。既有 CPU / VAAPI 命令及權限回歸測試通過，原生全屏使用瀏覽器字幕軌設計；實機驗證仍待部署後進行。
- 正式伺服器更新前已備份本次更改的程式檔並保留舊映像；沒有更改 TVH 權限或 .env。完整包不包含 data/、測試 fixture、實際密鑰或 SDK 驗簽用依賴。

## 重跑

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests
# 使用與 Docker 相同補丁的 FFmpeg，才執行實際 ARIB 媒體回歸：
ARIB_FFMPEG=/path/to/patched/ffmpeg python3 -m unittest discover -s tests
```

官方簽名說明：https://help.aliyun.com/zh/sdk/product-overview/v3-request-structure-and-signature


### v0.24.2 — Japanese receiver settings

BML calendar methods use Japan Standard Time (Asia/Tokyo) inside the isolated frame; UTC timestamps, stream timing and the main programme guide are unchanged. The menu’s **Data broadcast settings**, also available as **Receiver settings** beside the Remote tab, saves a seven-digit Japanese postal code and an ARIB residence area on this browser/device. Leading zeroes are preserved; a hyphen is accepted. Unset fields remain unset. Saving reloads an active BML receiver without restarting video. Location fields are supplied only to the sandboxed broadcast page.

The prefecture and 12-bit region fields use [ARIB STD-B10 Annex G and Table D-2](https://www.arib.or.jp/english/html/overview/doc/6-STD-B10v4_6-E2.pdf), including the Hokkaido and island variants. They are not JIS prefecture numbers. Region-specific services still depend on the broadcaster’s carousel content.

Validation: JST local calendar/constructor/parse/setter tests preserve UTC epochs and pass with host TZ=Asia/Hong_Kong and TZ=UTC, including midnight/year rollover. Receiver normalization covers Tokyo (14 / 0xAAC), Chiba (13 / 0x1C7), invalid input, and leading-zero postal codes.

Browser integration proof (captured NTV carousel, local test server): with receiver 1000001 / Tokyo, the BML weather heading showed 東京都千代田区. Changing to 2600001 / Chiba and reopening with d changed it to 千葉県千葉市中央区. The data-page clock showed 08:24 while the host was at 07:24 Hong Kong time. The settings form reopened with its saved values. Production v0.24.2 was rebuilt, running with zero restarts, and all 22 updated source hashes matched; bundled frame and receiver asset were verified inside the container. The fresh production browser session required sign-in, so this integration proof uses the local test fixture rather than claiming a production browser login.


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


### v0.25.0 — TBS startup and read-only recordings

Captured the reported TBS service's original multiplex with existing authorized Tvheadend access. Its carousel contains 70 modules / 999 files, below the existing limits. Reproduced the white startup page, then verified that waiting for DataButtonPressed subscription allows automatic rendering without an extra manual key. The same captured carousel also responds to closing/reopening with d. The private TS capture, upstream URL, token and decoded broadcaster files are excluded from release archives.

The recording regression uses an actual synthetic 50p H.264/AAC TS file served through a Range-capable HTTP endpoint. It verifies seeked transcoding, playable video/audio, short-recording completion and cleanup. HTTP access tests verify authentication, catalogue filtering, tag grants, unknown-channel denial and direct unauthorized playback rejection. Policy tests cover bitrate, resolution, fps, codec and concurrent-stream limits, including an iPhone account without H.264 access. Local WebKit browser testing covers catalogue, playback, seek, pause and resume. These local fixtures are not a physical-iPhone or production-recording test.

Full screen is excluded from temporary per-channel preference locks and re-enabled independently. Remote labels and login tagline are verified in the rendered local application. Deploy/production verification is reported separately when completed.

Release checks: 178 Python tests completed successfully (one pre-existing skip); all browser JavaScript syntax checks and all 12 JavaScript test scripts passed. Full screen was switched between Native and Landscape page modes in WebKit after channel preferences finished loading. NTV BML still renders with the delayed d fix. Mobile recording catalogue was checked at 390×660.

Production validation (2026-10-27): deployed v0.25.0 to the existing Linux container with a source backup and tagged rollback image. Kept Tvheadend at its working local address, `192.168.1.4:58602`; no credentials, access rules or account limits were changed. All 16 deployed source files and all 9 affected runtime files matched local hashes; container running with zero restarts. Read all 12 existing completed recordings with the existing Tvheadend credentials, then prepared a real recording at offsets 0 and 120 seconds. Both produced playable HLS with 1280×720 H.264, AAC and 60000/1001 fps under iPhone compatibility, Intel VAAPI bob and original ARIB burn-in. This is server-side media validation, not physical-iPhone playback verification. Unauthenticated requests to the recordings API remain HTTP 401; the public login page contains the new tagline. Diagnostic playback sessions were stopped afterward.


### v0.26.0 — shared recording player, lists and Tvheadend logos

Live and recording requests share playback_options: algorithm, codec, bitrate, geometry, audio/subtitle selection, ARIB translation and account restrictions. Existing live HTTP regressions remain in place with the original Playback call convention. New recording tests cover persistent account preferences, denied track detection and shared settings. A seeked real ARIB TS fixture uses the recording HTTP Range bridge, patched FFmpeg and a local mock translation provider: the TIMED cue begins at 0.96 seconds after a two-second input seek, is converted to Traditional Chinese, and video starts at PTS zero. The synthetic fixture does not call Alibaba.

Browser validation covers recording catalogue rows, switching from the sidebar, setting bitrate without losing the current position, pause/resume and About copy. The recording video uses the live player rather than a separate native-controls element. Its separate whole-file position slider starts a new bounded transcode window when seeking. Live-only EPG and data-broadcast controls are hidden on the recording view.

The existing Linux image was used for staged source checks with real recordings: H.264 / VAAPI bob / iOS compatibility produced 1280x720 at 60000/1001 fps with a 2 Mbps target; HEVC / VAAPI encoding / BWDIF produced 1024x576 at 50 fps with a 1.5 Mbps target. ARIB burn-in remained enabled without an encoder error in the latter. The real recording intervals inspected did not contain decoded ARIB text events, so those checks establish stream readiness and codec output rather than successful production translation; the clock/translation assertions use the synthetic fixture above.

Channel logos prioritize Tvheadend channel metadata instead of EPG artwork. Missing/stale imagecache references fall back to the channel name. Public online raster URLs are stored only on the server and exposed via opaque per-channel paths; authentication and channel grants are checked before fetching. Tests cover private-address rejection, pinned public connections, redirect revalidation, MIME/size limits, opaque URLs, and denied-channel HTTP access. A real configured Jade HTTPS logo was retrieved successfully through the new source reader (PNG, 213989 bytes). No Tvheadend logo settings or picons paths were modified.

Release checks: 187 Python tests passed (one existing optional test skipped), including the real seeked ARIB recording fixture and the unchanged live playback regression suite. All 12 JavaScript test scripts and browser script syntax checks passed. Browser recordings use synthetic test media; actual Linux codec checks are listed above.


### v0.26 production follow-up

Deployed v0.26 to the existing Linux container after a source/image backup. All 23 source and 12 affected runtime file hashes matched; running with zero restarts. Real recording output was checked again after deployment: iOS H.264 / Intel bob, 1280x720, 60000/1001 fps at a 2 Mbps target; Standard HEVC / Intel encode with CPU BWDIF, 1024x576, 50 fps at a 1.5 Mbps target. Diagnostic sessions were stopped. Existing credentials, permissions and the local Tvheadend address were preserved.

### v0.27.0 — original downloads, transparent logos, default sorting and ghost asset

Release checks: 190 Python tests completed, 189 passed and one existing optional test skipped. All 12 JavaScript test scripts and all browser script syntax checks passed. The shared live/recording playback and seeked ARIB fixture tests remain passing.

New original-download tests cover unauthenticated and forbidden-channel denial before opening a source, bounded 64 KiB reads, partial content and Content-Range forwarding, HEAD without reading the body, invalid multi-range rejection, and safe UTF-8 download names without path/header injection. The response streams the original file and does not apply a playback transcode.

Local browser validation confirmed Channel number selected on initial load, dark backgrounds behind a real transparent Jade logo without fallback text bleeding through, download links in the main and compact recording lists, and the shared recording settings expanded and enabled after track detection. A synthetic recording was switched from H.264 to HEVC without losing its seek position. Screenshots use local test recordings, not physical mobile playback.

The supplied clean JPG was processed with the built-in imagegen tool to remove the white background while preserving the ghost shape, expression, outline and pink colour. The resulting local PNG is RGBA with alpha spanning 0–255. It replaces the previous SVG in every shared ghost placement. The About preview confirms the transparent asset against a dark background. The checkerboard/watermarked alternative was not used.


Production validation (2026-10-27): backed up the existing source and tagged the v0.26 image before deploying v0.27. All 15 changed source and 12 affected runtime hashes matched; container running with zero restarts. The original-download endpoint was exercised through an isolated loopback handler using an existing administrator's unchanged channel policy: 12 completed recordings visible, HEAD returned a 1,131,883,892-byte file with an attachment filename and no body, and bytes 0–65535 returned HTTP 206 with the correct Content-Range. Those 65,536 bytes matched the direct authenticated Tvheadend source exactly. The production unauthenticated download route returned 401; a missing/forbidden recording returned 403. No full recording was downloaded for validation, and existing authentication, credentials and Tvheadend configuration were retained.


### v0.27.1 — player overlay timeout

Removed the fixed in-picture LIVE badge and its app event references. The lower live-edge action remains available inside the fading toolbar. Removed CSS :focus-within and :hover overrides which pinned touch-focused toolbar buttons visible after a fullscreen tap. Playback controls fade after 3.5 seconds of idle playback; pointer/touch and keyboard activity wake them. Paused/ended states stay visible. Active volume dragging and keyboard-focused controls remain usable; pointer-only focus no longer prevents expiry. Unfocused hidden controls use inert and aria-hidden, while focus on the video wakes keyboard access again. Pointer focus is retained when it is on a fading control to avoid a forced blur during WebKit fullscreen; keyboard activity wakes it again.

All 13 JavaScript test scripts and all browser script syntax checks passed. A new deterministic player fixture checks expiry, pointer focus after a fullscreen-button tap, wake by tapping the picture or mouse movement, slider drag/release, keyboard focus/blur, pause, ended and resume (51 assertions). Native fullscreen/orientation regressions still pass. No encoder, subtitle or data-broadcast processing changes are included.


Local browser validation with the real player confirmed an active H.264 recording reaches toolbar opacity 0 / aria-hidden true after idle playback, with the fixed LIVE element absent. Touch/pointer activation reveals the toolbar again. The desktop WebKit preview and the deterministic focus/fullscreen regression checks are not physical Android/iPhone verification.

Both existing production Compose projects (`harbour-tv` on 8787 and `taohub-second` on 8788) were backed up and rebuilt with their original Compose files and override. Both run with zero restarts, six frontend file hashes match in each image, and unauthenticated protected JavaScript remains HTTP 401. Their original separate data volumes are retained. No Tvheadend address, authentication configuration, translation key or playback defaults were changed.


### v0.28.0 — global encoder presets and existing AVS host integration

The live deployment was inspected before editing. The first project already used a host-FFmpeg overlay and additional AVS/DRA source code; these changes were imported and preserved instead of replacing them with the local pre-AVS server. The earlier archived Docker image remains a separate unchanged v0.15 artifact. The host selected FFmpeg advertises Guangdian/P16 and libdra, whereas the ordinary second image advertises stock JiZhun only. Host libaribcaption is absent.

Global preset validation, administrator-only updates, persistence, backward-compatible old JSON/old-client saves, direct playback override rejection, recording inheritance, CPU H.264/HEVC arguments, Intel quality arguments and unchanged Bob filter selection are covered by tests. Intel defaults explicitly prefer VAAPI/Bob with the previous fallback behaviour preserved. The two selectors exist only in the global settings dialog.

A local browser saved CPU `fast`, Intel quality 4 and the Intel Bob defaults, reopened the dialog and confirmed the same stored values. DOM inspection confirmed the CPU preset selector is not in Playback settings. This was an isolated preview with no real credentials, so its hardware status correctly shows CPU fallback on macOS.

Actual Linux staged media checks succeeded for CPU H.264 fast, CPU HEVC veryfast, Intel H.264 quality 1/4 and Intel HEVC quality 7: all five fixture outputs were 1024x576, 50p, AAC. The existing host AVS+ Hunan channel decoded to H.264 and HEVC at 1280x720, 50p, AAC. Both sample pictures had nonzero variation and audio decoded; the first H.264 attempt had an upstream interruption. No long-duration stability or real DRA sample playback is claimed. These checks did not change saved production settings or call a paid translation API.


Release checks: 201 Python tests completed (200 passed, one existing optional test skipped), all 13 JavaScript test scripts and all browser script syntax checks passed. Installer tests cover explicit/retained system-FFmpeg overlays, required host runtime and ARM rejection. HTML IDs are unique; installer bash syntax passed. The source ZIP excludes host FFmpeg binaries/shared libraries, persistent data, credentials and private sample streams.

Production follow-up (2026-10-29 HKT): both existing projects were backed up, tagged and updated to v0.28.0. The first retained its system-FFmpeg overlay; the second reused its existing tested media image for an incremental application update after a fresh FFmpeg source download proved slow. Both original Compose overlays and separate data volumes remain in use. All 21 changed source hashes and seven affected runtime file hashes per instance matched. Both run with zero restarts, protected JavaScript remains HTTP 401, and all pre-existing persistent JSON configuration hashes other than the intentionally updated global defaults were unchanged. Intel encoding and Bob checks pass in both containers. Both now persist mode=vaapi and deinterlacer=vaapi_bob, retaining all other defaults and leaving per-channel overrides intact. CPU preset and Intel quality initially remain Auto.

The deployed first instance was tested again using the existing Hunan AVS+ channel: H.264 1280x720, 50 fps, AAC; nonblank decoded picture, audible signal and no session error during the short check. Its CPU BWDIF / Intel encoding fallback is intentional for AVS input. Diagnostic sessions were stopped. The first instance still lacks host libaribcaption; the second retains its ordinary ARIB-capable FFmpeg and does not advertise AVS+ or DRA. Long-duration stability and real DRA playback remain unverified.


### v0.30.0 — interface languages and decoder visibility (2026-10-31 HKT)

New interface translations cover English fallback, Traditional Chinese and Japanese without translating arbitrary DOM text or broadcaster data. Only marked static application copy and explicit runtime UI literals are translated. No vendor, BML bundles, media build or decoder binary was changed.

Current validation: `ARIB_FFMPEG=/absolute/path/to/patched/ffmpeg PYTHONPATH=/absolute/path/to/OpenCC python3 -m unittest discover -s tests` from the application directory completed 216 tests: 215 passed and one pre-existing bitmap-ARIB test skipped because the default FFmpeg lacks libaribcaption (the separate patched-FFmpeg translation fixtures ran). The initial HTTP test attempt was blocked by local socket permissions; after loopback test access was granted, the seven new language tests and full suite passed. All 14 Node test scripts, all web JavaScript syntax checks and `bash -n install.sh` passed. Real media fixtures remain synthetic; no paid translation or private upstream was called.

Language tests verify unchanged reads of legacy JSON, persisted personal choices, creation-time account defaults, forced language and restoration, strict language validation, administrator-only policy changes, own-account scope, no upstream access, preserved login cookie/auth revision/limits, old-client access saves, public response minimisation and policy revision conflicts. Node tests additionally reproduce background polling while the editor is open, verifying the original editing revision is submitted, and confirm playback is released before a language reload. Forced selectors display the effective language, not the hidden saved preference.

Local IAB browser validation used a separate CPU/mock server with synthetic channels. English was initially selected; Chinese and Japanese navigation, settings, programme labels and accessible labels rendered correctly. A channel literally named `Live channels`, an EPG title literally `Home` and an original Channel Tag remained unchanged. Saving global Chinese / new-account Japanese / forced Chinese disabled the personal selector and rendered Chinese; releasing the forced language restored the saved Japanese device choice. The settings screenshot is a local preview, not a production deployment or mobile hardware test.

AVS+ is still dependent on the selected FFmpeg. This release exposes the existing decoder capability check in Global transcoding. The ordinary build still compiles stock CAVS JiZhun; host-overlay support for AVS+ and DRA remains a separate environment dependency. No real AVS+ playback failure was reproduced in this task, since the affected instance and error were not yet supplied. No production SSH, configuration change, deployment, commit or push was performed.

### v0.30.1 — optional bundled AVS+ with ARIB (2026-10-31 HKT)

The later SSH diagnosis supersedes the environment uncertainty above: the current
8787 container is v0.29, uses only compose.yaml and advertises stock JiZhun with
libaribcaption. Its old host media files and media mounts are absent. No application
deployment, restart or persisted setting change was made during this work.

A bounded authorized capture from CCTV-2 (AVS Testing), channel 201, was 1,212,416
bytes. Selected video PID 0x201 had no transport error, scrambling or continuity
gap in that sample. Demuxed sequence headers identify Guangdian profile 0x48,
720x576, interlaced 25 frames/s. Stock CAVS failed to expose dimensions. The private
sample is not shipped or tracked. Its truncated end produces expected PES warnings;
this is a short sample check, not a clean full broadcast or long-duration test.

The optional source patch was compiled against the same pinned FFmpeg 7.1.5 plus
libaribcaption/clear patch. An initial local wrapper build required the recorded
FFmpeg 7.1 pixel-format initializer adaptation. A candidate repository which only
claimed P16 support in its README was rejected after its CAVS sources proved stock;
the included patch instead records the actual imported source and complete hashes.

Local macOS sample probing and decode succeeded, ten decoded frames were produced,
and H.264 1024x576 progressive 50p/AAC output was visually checked. Linux x86_64
was then built in an isolated Docker image tagged taohub-avs-validation:20261031,
without replacing the production image or container. The build used locally copied
archives with the original pinned SHA-256 checks; only the two archive download
commands were replaced by local copies for this validation build. Configure, patches
and compilation otherwise used the application build-media.sh with ENABLE_AVS_PLUS=1.

An ephemeral Linux container used UID 10001, the real render device/group, no network,
no production data volume, the staged v0.30.1 sources and the private fixture read-only.
Both Intel encoding/Bob capability probes passed. The actual application probe,
parameter resolver and command builder produced these three successful outputs:

| Pipeline | Output | Picture/audio evidence |
| --- | --- | --- |
| CPU decode / BWDIF / CPU H.264 | 1024x576, 50/1 fps, AAC | RGB standard deviation 56.09; 1600 audio samples, RMS 1186.95 |
| CPU decode / BWDIF / Intel H.264 | 1024x576, 50/1 fps, AAC | RGB standard deviation 56.09; same decoded audio evidence |
| CPU decode / BWDIF / Intel HEVC | 1024x576, progressive 50/1 fps, AAC | RGB standard deviation 56.07; same decoded audio evidence |

The optional image advertises both AVS+ Guangdian and libaribcaption, not DRA.
The existing ARIB bitmap regression was also run against this new Linux image:
`test_server.ServerTests.test_arib_explicit_clear_and_finite_expiry_without_premature_time_only_clear`
passed, including explicit clears, finite expiry and time-only preservation in
both standard and iOS-mode output. The synthetic fixture was generated by the
image's distribution FFmpeg; decoding/rendering used the new bundled FFmpeg.
Existing CPU/GPU preferences, account limits and original Intel Bob behaviour for
non-AVS sources were not changed. CAVS profile metadata is now filled from the bounded
demuxed sample even when decoded scan/rate evidence was already complete.

Current full Python suite: 221 tests, 220 passed and one existing bitmap-ARIB skip
because the default test FFmpeg lacks libaribcaption; separate patched ARIB fixtures
and the new real AVS+ fixture did run. The AVS fixture test requires AVS_FFMPEG and
AVS_TEST_SAMPLE; without those variables it is a skip, not AVS playback evidence.
All 14 Node scripts passed. New installer tests cover explicit/preserved AVS overlays,
read-only --check/--prepare-only, and rejection of incompatible host-media choices.
This does not validate DRA, AVS2/3, physical phones, ARM Linux, or long live playback.
