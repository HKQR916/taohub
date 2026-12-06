# ATSC caption engine

TaoHub uses the pinned CCExtractor C/Rust decoder for embedded CEA-608 and
CEA-708 text, alongside its existing FFmpeg tools. Source URLs, hashes and
the exact release commit are recorded in SOURCE.json. No decoder is downloaded
at runtime. The recorded opt-in screen patch is described below.

The FFmpeg process already playing the selected channel or recording sends
one extra compressed-video copy as MPEG-TS over stdout. A bounded worker feeds
this to CCExtractor over stdin; no second Tvheadend connection or video decode
is needed. Captions become text cues for the page and native WebVTT rendition.
Decoder failure drains/discards the extra output so video can continue. The
main re-encoded video disables A/53 insertion, preventing duplicate native
tracks and oversized Intel SEI headers; the copied decoder input retains it.

The command accepts only validated CC1–CC4 or 708 service 1–63. Runtime input is
forced to TS and output to stdout. Network inputs/outputs, OCR and hardsubx are
not invoked. A short probe offers detected active services first; standard
alternates remain selectable. Programme sources must retain A/53 caption data.

Translation uses the existing configured provider and budget, with English as
the ATSC source language and Japanese for ARIB. Original-only mode does not
create translation requests. Existing layout JSON values remain compatible.

Build inputs include CCExtractor 0.96.6, GPAC 2.4.0 and build-only Corrosion
0.5.1; Rust dependencies use the release Cargo.lock. The image must retain the
matching archives, Rust vendored sources/licenses and build instructions under
`/usr/local/share/taohub-cc-source`. This source record is not legal certification.

Validation on 2026-11-04: the Linux C/Rust build passed synthetic 608 and
708 start/clear tests, plus an actual FFmpeg 59.94fps copy-clock test with a
mock English-to-Chinese response and WebVTT output. Provider calls and physical
mobile rendering were not exercised by those fixtures. Completed SRT cues are
emitted on screen updates/clear; unusually long-held screens can arrive late.

## Positioned CC export (2026-11-05 candidate)

`taohub-screen.patch`, recorded with its SHA-256 in `SOURCE.json`, adds an
opt-in `TAOHUB_CC_JSON=1` output path to the C 608 / Rust 708 SRT writers.
Normal SRT output is retained. Screen records contain bounded timestamps,
rows, columns, foreground colour, italics and underlining. The JSON-only
708 path accounts for relative/absolute anchors, character-cell spans, left
offsets and left/right/centre justification. No decoder dependency was updated.
This is a screen-grid renderer, not full CEA-708 window animation/effect parity.

`atsc.py` rejects malformed/oversized records and ignores empty EOF grids with
stale show times; a preceding screen retains its finite broadcast hide time.
Original text feeds the same optional translation queue. The browser retains
original positions, placing translated Chinese in a separate lower band (above bottom-row originals
when needed to avoid overlap).
Global appearance overrides do not change ARIB/DVB composition.

Rebuild the CC tools for positioned output; an older CCExtractor falls back to
its existing SRT text output, which cannot recover discarded positions.
Matching images retain the upstream archives/Rust vendor sources, this patch,
`SOURCE.json`, build adapter and notices in `/usr/local/share/taohub-cc-source`.
