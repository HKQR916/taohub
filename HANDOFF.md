# TaoHub — public development handoff

## Current snapshot — 2026-12-06

Application: `work/mheg-review/source/`, version v0.32.7. The layout is retained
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
