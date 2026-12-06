## Live DVB clock ordering (2026-12-01)

Network identifiers in this public document are anonymized examples; technical
results retain their original scope. Local operational originals are not tracked.

v0.32.5 adds a copy-only FFmpeg interleaver before live DVB subtitle transcodes,
with a three-second max interleave delta and bounded mux startup queues. All
video/audio/subtitle track order is retained, using pipe-only I/O. Both owned
processes are reaped on stop or startup failure; upstream ACL/session limits and
original raw data broadcast feed remain unchanged. This is packet ordering,
not a fixed subtitle offset. Recordings/ARIB/ATSC/audio-only paths are unchanged.
TAOHUB_DVB_INTERLEAVE=0 disables the extra stage. GPU composition stays enabled.

## Intel DVB composition (2026-12-01)

The v0.32.4 application uses overlay_vaapi for DVB bitmap subtitles only when
Intel Bob is selected and a synthetic scale/alpha/clear pixel check passes on
the current device. Video decode/Bob/scale/composition/encode remain on VAAPI;
PAL8 subtitle images convert to BGRA on CPU and upload without scaling the main
video down to CPU. The GPU compositor scales the original subtitle canvas to the
same output rectangle as the former CPU path. No FFmpeg/vendor changes required.
Unsupported or mismatching drivers preserve the old path; the diagnostic env
TAOHUB_DVB_GPU_OVERLAY=0 also forces that fallback. This is not GPU AVS decoding.

# AVS+ / DRA and the existing host FFmpeg

## Optional NAS AVS2 media overlay (2026-11-15)

`Dockerfile.media-avs2` builds pinned libdavs2 (8/10-bit CPU decoding) and the
existing FFmpeg/ARIB/AVS+ sources, then layers only the media executables and
notices onto `RUNTIME_IMAGE`. Set that argument to the exact existing application
image when preparing a candidate. Existing application files, account data,
Compose security/device configuration and data volumes must be retained.
The ordinary Dockerfile and installer do not enable AVS2 by default.

AVS2 input must be decoded on CPU on the DS220+; Intel encoding can still be
used for output. GPU encoding does not remove the 4K50 CPU decoding cost.
Decoder availability is not a claim of real-time playback. See HANDOFF.md for
the actual NAS experiment, deployment status and limitations. No AVS3 or DRA
decoder is included by this overlay.

## Optional ARIB fallback for the legacy host overlay (2026-10-31)

An AVS+/DRA-capable host build may lack libaribcaption. For that existing x86_64
deployment, `bash install.sh --intel --arib-fallback` keeps the host pipeline and
also builds the ordinary bundled ARIB tools. The equivalent Compose order is:

```bash
docker compose -p harbour-tv -f compose.yaml -f compose.system-ffmpeg.yaml -f compose.arib-fallback.yaml up -d --build
```

The last overlay selects the ordinary Dockerfile, mounts the source-tracked
`system-ffmpeg/` adapters read-only, and selects `arib-router`. Arguments requesting
`libaribcaption` use the container FFmpeg and its container VAAPI driver; other
commands keep the original host loader/libraries and AVS+/DRA decoder. The
decoder query reports the host list plus an ARIB entry only when that additional
binary works. FFprobe remains the existing host tool. This does not add DRA to
the bundled executable or promise a single stream containing both DRA audio and
ARIB subtitles can be processed by it. The installer preserves this overlay on
later updates. Do not enable it on an ordinary CPU/ARM installation: those
already use bundled ARIB tools and have no host-runtime requirement.

The new helper is an original shell adapter, not another downloaded FFmpeg or
decoder patch. Existing host binaries, libraries, source provenance and notices
must remain available. The optional bundled AVS+ build below remains a separate
choice; it does not provide DRA.

Validation on the user-authorized October 31 SSH host found the legacy runtime
missing ARIB while a separate ordinary instance had it. The isolated repaired
runtime retained host AVS+/DRA/Intel Bob and decoded real ARIB text. A Japanese
recording produced H.264 iOS-mode and HEVC standard-mode 720p60000/1001 with AAC;
its recorded BML modules were received from the same video input. These are
short backend checks, not physical-phone, long-duration or full recording-BML
interaction certification. See VALIDATION.md / HANDOFF.md for deployment status.

## v0.30.1 optional bundled AVS+ build

Use `sudo bash install.sh --intel --avs-plus` after extracting the complete new
source into the existing project directory. CPU mode can use `--cpu --avs-plus`.
The equivalent Intel Compose invocation for the existing main project is:

```bash
docker compose -p harbour-tv -f compose.yaml -f compose.avs.yaml up -d --build
```

Keep the original project name, environment file, data volumes and applicable
HTTPS/second-instance overrides. `compose.avs.yaml` enables the media build
argument `ENABLE_AVS_PLUS=1`; it does not use host FFmpeg or install host libraries.
Do not combine it with `compose.system-ffmpeg.yaml`. Ordinary builds retain the
stock decoder. The installer preserves an existing AVS overlay on later updates.

The optional build replaces only the CAVS decoder with the pinned AVS/P16 core
and FFmpeg wrapper. It retains libaribcaption, the ARIB clear patch, normal Intel
encoding, and all application account limits. AVS decoding/deinterlacing still
uses CPU, with BWDIF producing 50p from 25 interlaced frames/s. It does not add
DRA, AVS2 or AVS3 support. Source provenance and adaptations are recorded in
`patches/avs-plus-SOURCE.json`; the complete patch and record are also installed
alongside the media license notices in the image.

The October 31 SSH audit found the current 8787 container on v0.29 with only
compose.yaml, stock JiZhun plus libaribcaption, and no host media bind mounts.
The old /usr/local/bin FFmpeg/FFprobe files were absent; other located host
tools also only advertised JiZhun. Do not run the historical host-overlay
commands below without restoring and checking that separate host runtime.

CCTV-2 (AVS Testing), channel 201, yielded a bounded private sample. Demuxed
sequence headers identify profile 0x48 / Guangdian, 720x576, interlaced 25 fps.
Current stock decoding failed to expose dimensions. The private sample is not
included in source or release archives. Current test results are in VALIDATION.md.

## Historical deployment on 192.0.2.12 (October 29)

The 8787 Compose project uses `compose.system-ffmpeg.yaml`, the host FFmpeg 7.1.2 and a matching host loader/shared-library path. Its CAVS decoder advertises **AVS1-P16 / Guangdian (AVS+)** and it advertises `libdra`. The 8788 project uses the bundled FFmpeg 7.1.5-taohub-arib-clear-2, whose CAVS decoder advertises JiZhun only. The earlier supplied image archive contains unchanged v0.15 application files; it is different from the current running application's AVS changes.

The installed host runtime is not redistributed in this source archive. `Dockerfile.system-ffmpeg` and the overlay retain the installed binaries and matching runtime libraries using read-only bind mounts. This arrangement requires x86_64 Linux, existing executables in `/usr/local/bin`, shared libraries in `/usr/local/lib` and `/usr/lib/x86_64-linux-gnu`, and access for UID 10001. It is specific to a suitably prepared host.

The host FFmpeg **does not contain libaribcaption**. This preserves the current AVS deployment but does not provide ARIB bitmap/bilingual decoding there. The ordinary bundled image retains ARIB support. Do not assume the system overlay adds every decoder or that it can be used unchanged on ARM.

## Application behaviour

TaoHub retains FFprobe video codec/profile and audio order. AVS software decoding and BWDIF deinterlacing feed the selected Intel H.264 / HEVC encoder; audio becomes AAC. Full VAAPI decode/Bob is used for supported ordinary codecs, not AVS. A source known to be Guangdian/P16 requires an advertised AVS+ decoder. Original-video mode is rejected for AVS. DRA requires a DRA-capable selected FFmpeg; status reports advertised decoder capabilities, which alone are not a sample playback test.

The bounded AVS sequence probe obtains missing interlace/frame-rate information from demuxed elementary video rather than searching raw TS bytes. The frame rate describes frames: 1080i at 25 frames/s becomes 50p in Auto. Existing decoded scan evidence and known frame rates retain priority. Recording detection now also requests the profile field.

## Upgrade the current two projects

Keep the existing `.env`, data volumes and host FFmpeg installation. Extract updated source files into the existing `harbour-tv` directory. Preserve the first project's system overlay:

```bash
docker compose -p harbour-tv -f compose.yaml -f compose.system-ffmpeg.yaml up -d --build
docker compose -p taohub-second -f compose.yaml -f compose.second.yaml up -d --build
```

The second command intentionally retains the second instance's ordinary bundled media tools. To choose the host overlay for that instance, add `-f compose.system-ffmpeg.yaml` only when you intend to change its codec capabilities.

For the main instance, `bash install.sh --intel --system-ffmpeg` is also supported. The installer automatically retains an already-running system-FFmpeg overlay detected in the deployment folder. On a fresh machine, ordinary `bash install.sh --intel` does not install AVS+/DRA host dependencies.

## Actual checks in this session

The user-selected **湖南卫视-HD**, channel 1620, was detected as AVS+ Guangdian, 1920x1080, 25 interlaced frames/s, E-AC-3/AC-3 audio. H.264 and HEVC both produced 1280x720 at 50 fps with AAC; sample video pixels and decoded audio were present. The first H.264 live attempt also reported an upstream stream interruption, so this is not a claim of uninterrupted long-duration playback. This channel does not establish DRA sample playback.

The new settings were also tested with a local interlaced fixture on the actual Linux host: CPU H.264 `fast`, CPU HEVC `veryfast`, Intel H.264 quality 1 and 4, Intel HEVC quality 7. All five produced 1024x576 at 50 fps with AAC. No paid translation requests were needed.
