# Offline on-device broadcast decoder laboratory

This is a synthetic experiment, not a live-TV playback mode. It does not open
TVH, create a server session, bypass copy-mode/account limits, or change the
normal subtitle/BML/MHEG path.

The APK's non-exported DecoderLabActivity serves one packaged HTML document
at a reserved .invalid origin, intercepting other resource requests locally.
The page forbids network connections/forms/media through CSP. Its BML iframe
retains allow-scripts **without** allow-same-origin, memory-only storage and
network=false. No native JavaScript interface or file/content access is added.

The test generates an original MPEG-TS stream containing PAT/PMT/SDT,
DSM-CC DII/DDB with a small BML page, and ARIB caption management/statement/clear
packets. There is no video/audio or captured broadcaster content. A browser
Worker runs the pinned web-bml transport decoder on these bytes, reconstructs
the module and feeds the existing isolated browser frame. aribb24.js demuxes,
tokenizes and renders the Japanese caption locally, including an explicit clear.
The final picture intentionally alternates caption/clear every two seconds.

The native header lists platform MPEG-2/AVC/HEVC decoder names and Android's
hardware flag (when API29+ provides it). This is an inventory, not a codec,
1080i deinterlacing, frame-rate, HDR or live playback benchmark.

## Rebuild from application root

```sh
(cd bml-build && npm ci --ignore-scripts --no-audit --no-fund)
(cd android-client/decoder-lab && npm ci --ignore-scripts --no-audit --no-fund)
python3 android-client/decoder-lab/make_fixture.py
node android-client/decoder-lab/build.cjs
node android-client/decoder-lab/test.cjs
```

Use Node22 and desktop Chrome for the local test. test.cjs creates a separate
throwaway Chrome profile and uses real wall-clock waits: Chrome virtual-time
dumping can falsely time out a real Worker. It opens only the packaged lab,
never the user's existing browser/session. SOURCE.json records input/artifact
hashes; package-lock pins aribb24.js2.0.34 and esbuild0.25.10. BML transport uses
the application's existing locked web-bml1.0.1 and the same PAT/PMT reserved-bit
adaptation as its existing build; no vendor file is edited.

Generated assets are ../assets/decoder-lab.html and decoder-lab-NOTICES.txt.
The latter retains aribb24.js MIT and BML/font notices. aribb24.js upstream also
attributes embedded extra glyphs to public-domain Wada Laboratory font data.
SDK/JDK/Node, node_modules and signing material do not belong in source archives.

## What this does not establish

Desktop Chrome passes do not establish Sony TV behaviour. The laboratory must
be run on the TV. It has not been connected to a real authenticated raw-TS relay,
a native MediaCodec video surface, playback-clock/PTS synchronization or live
receiver storage/network interactions. Full ARIB DRCS/ruby/positioning and long
playback have not been verified. DVB subtitles and MHEG have not been moved
into this prototype. Production use still needs a bounded, owner/ACL-checked
transport and resource limits, plus device/video/caption synchronization tests.

## Separate live prototype (0.5.0)

live-worker.ts continuously parses the native-filtered transport; compressed
AV payload is not forwarded into JavaScript. live.ts maps raw 33-bit PTS to
AudioTrack time and preserves timed clear / disappearance rather than extending
late captions. BML modules are cached before the user opens d Data. The iframe
retains the original opaque sandbox, network=false and memory-only storage.

live-build.cjs applies explicit local adaptations to the fixed BML dependency
at build time: existing PAT/PMT acceptance, DII module/block/component/budget
checks before allocation, stale module pruning and streaming zlib inflation
with an output bound. Vendor files are unchanged. LIVE-SOURCE.json records
inputs, frame and output hashes. These are protocol/allocation guardrails,
not a formal proof of bounded memory/CPU for every renderer or malformed input.

From the app root, after the fixed npm ci steps above:

```sh
node android-client/decoder-lab/live-build.cjs
node android-client/decoder-lab/live-bounds-test.cjs
node android-client/decoder-lab/live-test.cjs
```

The packaged activity only serves native-live.html at the reserved local origin;
it has no native JavaScript bridge, network fetch, file/content access or DOM
storage. Native HTTP sends the existing cookie only to the configured server's
fixed session/stream/stop paths; redirects are rejected and the activity is not
exported. Network, extractor and JS queues are bounded and the activity stops
on backgrounding or after two minutes. No upstream TVH URL or credential is sent
to the TV. Android APIs: https://developer.android.com/reference/android/media/MediaCodec .

Physical Sony playback, MediaExtractor live unknown-length behavior, hardware
1080i output and real broadcast timing / BML interaction remain to be tested.
