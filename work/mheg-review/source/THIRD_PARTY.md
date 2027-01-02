# Media dependencies

## Optional AVS2 CPU decoder (NAS media overlay, 2026-11-15)

`Dockerfile.media-avs2` rebuilds the existing FFmpeg 7.1.5 with the existing
ARIB clear and AVS+ patches, adding the xatabhk/davs2-10bit fork of pkuvcl/davs2
at commit `21d64c8f8e36af71fc7a488cd6f789c86cdd1200`. The immutable archive SHA256,
local configure patch hash and configuration are in `patches/avs2-SOURCE.json`.
The local patch permits the fork's generic 10-bit path in its Linux configure
script; 8-bit assembly optimizations are disabled. This is experimental.
The static PIC decoder's complete source archive,
upstream COPYING (GPL-2.0-or-later), and provenance record are retained with the
media notices in the candidate image. This adds CPU AVS2 decoding, not AVS3,
DRA, or Intel hardware AVS2 decoding. The default build remains unchanged.

## English interface fonts (2026-11-08)

The eight original Liberation Sans / Serif 2.1.5 TTFs (regular, bold, italic,
bold-italic) are copied unchanged from Ubuntu fonts-liberation
1:2.1.5-3build1. `web/fonts/Liberation-OFL.txt` preserves the distribution's full
copyright and SIL OFL 1.1 notice; SOURCE.json records package, upstream / distro
origin, original installed paths and SHA256. Arial / Times New Roman are local
font references only. Liberation is a metric-compatible alternative, not an
identical proprietary font. Explicit Liberation choices always use the bundled
font file rather than the local font. Existing Noto / WenKai binaries are unchanged.

## Interface fonts (2026-11-08)

`web/fonts/` contains unmodified Noto Sans TC / JP variable TTFs and LXGW
WenKai Regular v1.530. Both are SIL OFL 1.1 fonts; the full upstream copyright
and license texts are in Noto-OFL.txt and LXGW-OFL.txt. SOURCE.json pins source
revision / release, download URLs, sizes and SHA256. CSS unicode ranges do not
modify the font files. System font choices reference installed fonts only; no
proprietary macOS font is bundled. These UI assets do not replace subtitle or
broadcast fonts.

## ATSC caption extraction (development, 2026-11-04)

`cc-build/` pins CCExtractor 0.96.6 at commit
`185631dcb0217b4ad09d43009cb69f0593996a5d`, GPAC 2.4.0, and build-only
Corrosion 0.5.1. Archive hashes and the upstream Cargo.lock hash are recorded
in `cc-build/SOURCE.json`. The 2026-11-05 `taohub-screen.patch` adds an opt-in
position/style screen export and JSON-only 708 grid corrections; its hash and
purpose are recorded separately without altering upstream archive hashes. The C and Rust
components are both built, including the CEA-708 decoder. OCR, hardsubx and
the optional FFmpeg demuxer are disabled. Runtime input is the selected
player's compressed-video TS over stdin, with text output over stdout.

CCExtractor's GPL v2 text is retained as `licenses/CCExtractor-GPL-2.0.txt`,
and GPAC's LGPL v2.1 text as `licenses/GPAC-LGPL-2.1.txt`. The built image
must retain matching archives, locked Rust dependency sources and their
individual license notices, and the build adapter under
`/usr/local/share/taohub-cc-source`. System library notices remain with the
Debian packages. See the upstream source/license files for component-specific
terms; this record is not a legal certification.

## Independent Android client (0.4.0)

`android-client/` uses the device's Android System WebView and Android framework;
no third-party Java library, WebView engine or FFmpeg is redistributed in its APK.
The optional offline decoder laboratory now bundles JavaScript aribb24.js2.0.34
(MIT) and the existing web-bml1.0.1 transport/frame with its existing fonts. It
runs only synthetic fixtures and does not replace live playback. Exact locks,
input/output hashes and adaptations are in android-client/decoder-lab/; the APK
retains decoder-lab-NOTICES.txt with ARIB/BML/font notices. Upstream aribb24.js
also attributes embedded extra glyphs to public-domain Wada Laboratory data.
No vendor source is modified. This record is not legal certification. Its launcher image is an unchanged copy of the existing
`web/icons/icon-192.png`; the TV banner composes that same icon over a plain
background using an Android drawable, without new third-party artwork. The
packaged TV adapter is local application code. Build-only official SDK sources/hashes are recorded in
`android-client/SDK-SOURCE.json`; SDK tools and private signing material are not
part of the source package. This does not change the notices for website or
server dependencies below.

## Optional bundled AVS+ decoder (v0.30.1)

`patches/ffmpeg-avs-plus.patch` derives only the AVS core/header/wrapper from
`tools/patches/ffmpeg/0001-libcavs-add-avs-avsplus-dra-base.patch` in
https://github.com/nilaoda/mpv-iina-avs at commit
`0c8f04194d23ef17cac0b5928f021d177421e03c`. The complete AVS source is retained
in the patch; no prebuilt decoder is downloaded. Upstream patch and local file
hashes, the FFmpeg 7.1 pixel-format initializer adaptation, and object registration
are recorded in `patches/avs-plus-SOURCE.json`. DRA additions are not imported.

The wrapper's original LGPL-2.1-or-later notice is retained. The upstream core
and header have no separate license header; no replacement attribution or new
license claim has been added. Retain this source record and the original notices;
this provenance record is not a legal certification. The optional build installs
the complete local patch and SOURCE record with the existing FFmpeg notices.
The default build does not enable this decoder.

## Existing media build

The Docker build downloads source archives from the official projects, checks
their pinned SHA-256 hashes, and builds FFmpeg 7.1.5 with libaribcaption 1.1.2.
`build-media.sh` contains the source URLs, hashes and complete build commands;
the Dockerfile declares the Debian build dependencies. This source ZIP contains
no prebuilt media binaries or captured television programmes.

- FFmpeg: https://ffmpeg.org/ — GPL v2 or later for this GPL-enabled build.
  Source: https://ffmpeg.org/releases/ffmpeg-7.1.5.tar.xz
- libaribcaption: https://github.com/xqq/libaribcaption — MIT license.
  Source: https://github.com/xqq/libaribcaption/archive/refs/tags/v1.1.2.tar.gz
- libx264 and libx265 are provided by Debian packages and use GPL licenses.
- Noto CJK fonts are provided by Debian's `fonts-noto-cjk` package under the
  SIL Open Font License. Package notices remain in `/usr/share/doc/`.
- hls.js 1.6.13: Apache 2.0; bundled license in `web/vendor/`.

The locally built image retains FFmpeg and libaribcaption license notices under
`/usr/local/share/licenses/harbour-media/`. Retain these notices and provide the
corresponding source/build information if redistributing the image.

The v0.9 build applies `patches/ffmpeg-arib-clear.patch` to the pinned FFmpeg
source. It emits an empty bitmap subtitle for an explicit ARIB Clear Screen
flag instead of discarding the event, matching the corresponding logic in
FFmpeg's upstream libavcodec/libaribcaption.c:
https://github.com/FFmpeg/FFmpeg/blob/master/libavcodec/libaribcaption.c
The patch is distributed under the FFmpeg file's LGPL v2.1-or-later terms and
is retained with the build's license notices. No unpinned source is downloaded
to apply it. The generated ARIB regression fixture contains original test
statements and generated black video; no broadcast footage is included.

## MHEG-5 (v0.29.0)

MythTV FreeMHEG and DSM-CC sources are vendored at commit
`3dc55f3c560847348261f01268e5218e3d2b3adb` from
https://github.com/MythTV/mythtv under GPL-2.0-or-later.
The standalone adapter and build live in `mheg-build/`; `SOURCE.json` records
the source paths, adaptations and file hashes. The corresponding complete
standalone source/build inputs are retained in each image at
`/usr/local/share/taohub-mheg-source`; the GPL notice is in
`licenses/MythTV-GPL-2.0.txt`. Qt 6 and its runtime notices are supplied by
Debian packages. The MHEG engine communicates with TaoHub through JSON pipes
and renders transparent images; it has no interaction-channel networking.

## Android native live prototype 0.5.0 (2026-11-25)

The optional live asset reuses the exact ARIB/BML dependencies and notices of
the offline 0.4.0 lab. No new Java library or vendor edit is introduced. The
build-time bounded DSM-CC / zlib and PAT/PMT adaptations are documented in
android-client/decoder-lab/live-build.cjs and LIVE-SOURCE.json; the original
BML lock/source and frame remain unchanged. The packaged decoder-lab-NOTICES.txt
retains MIT / BML / font license texts for both experiments.

## ARIB translation appearance (2026-11-30)

The caption font selector references the existing unmodified Noto Sans TC/JP
and LXGW WenKai OFL assets and local generic families. No new font, vendor,
license text or media binary is added or modified. Native video players may
fall back to their own font settings.

## Simplified / Traditional Chinese search folding table (v0.32.24)

`web/zh-variants.js` contains a canonical 2,981-entry BMP single-character
folding table derived from the already-pinned `opencc-python-reimplemented==0.1.7`
package (`opencc_python_reimplemented-0.1.7-py2.py3-none-any.whl`, SHA-256
`41b3b92943c7bed291f448e9c7fad4b577c8c2eae30fcfe5a74edf8818493aa6`, Apache
License 2.0). Source dictionaries used: `TSCharacters.txt`, `STCharacters.txt`,
`HKVariants.txt`, `TWVariants.txt`, `HKVariantsRev.txt`, and `TWVariantsRev.txt`.
`zh_search.py` loads this same table directly for read-only Search and EPG
queries. The upstream NOTICE and full Apache-2.0 license text are retained in
`licenses/OpenCC-Apache-2.0.txt`.

## NumPy (v0.32.32 AnthemGuard)

`requirements.txt` pins `numpy>=1.26,<3` (BSD 3-Clause License,
https://numpy.org/) for `anthem_guard.py` and `build_anthem_fp.py` visual and
audio fingerprint matching. If `numpy` is absent, `anthem_guard.py` degrades
gracefully to pass-through without disrupting playback. The bundled
`anthem_fp.npz` stores only compact numeric feature vectors (24-band audio
spectrum patches and `32×18` normalized visual card features), with no raw
video or audio clips.

