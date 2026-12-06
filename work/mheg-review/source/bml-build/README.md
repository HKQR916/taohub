# TaoHub BML receiver build

Published `web-bml` 1.0.1 (MIT), pinned with package-lock.json. The browser and
Node decoder bundles are shipped prebuilt; node_modules is excluded from releases.
Rebuild with `npm ci && node build.cjs` (Node.js 22). Kosugi / Kosugi Maru fonts are
bundled under the SIL Open Font License; see fonts/LICENSE.txt. Other notices are
collected in ../licenses/BML-THIRD-PARTY.txt.

The build makes these local adaptations:

- Accept cleared PAT/PMT reserved section-header bits emitted by Tvheadend's
  remuxer. Original CRC validation remains intact; other sections remain strict.
- Override fast-xml-parser to 5.7.0 to include its XMLBuilder delimiter fix.
- Select the original service ID for mux recovery; IDs are resolved by the server.
- Decode carousel/PSI only (no video PES), emit JSON lines, throttle PCR to 4 Hz.
- Self-contained BML iframe, opaque sandbox, no direct network connections or forms,
  memory-backed receiver storage, no access to application cookies or localStorage.
- Parent messages are accepted only from the parent window; returned video
  rectangles are bounded by the parent. No broadcast-supplied navigation or media
  URL is accepted by the application.

This is partial ARIB BML support, not a certified receiver. User input and NVRAM
are intentionally per receiver instance, discarded on close. Internet functions,
TVLink external navigation and cross-service tuning are unavailable.


### v0.24.2 — Japanese receiver settings

BML calendar methods use Japan Standard Time (Asia/Tokyo) inside the isolated frame; UTC timestamps, stream timing and the main programme guide are unchanged. The menu’s **Data broadcast settings**, also available as **Receiver settings** beside the Remote tab, saves a seven-digit Japanese postal code and an ARIB residence area on this browser/device. Leading zeroes are preserved; a hyphen is accepted. Unset fields remain unset. Saving reloads an active BML receiver without restarting video. Location fields are supplied only to the sandboxed broadcast page.

The prefecture and 12-bit region fields use [ARIB STD-B10 Annex G and Table D-2](https://www.arib.or.jp/english/html/overview/doc/6-STD-B10v4_6-E2.pdf), including the Hokkaido and island variants. They are not JIS prefecture numbers. Region-specific services still depend on the broadcaster’s carousel content.

Validation: JST local calendar/constructor/parse/setter tests preserve UTC epochs and pass with host TZ=Asia/Hong_Kong and TZ=UTC, including midnight/year rollover. Receiver normalization covers Tokyo (14 / 0xAAC), Chiba (13 / 0x1C7), invalid input, and leading-zero postal codes.


### v0.24.4 — landscape page shortcut and BML paint fallback

The mobile **d Data** popup includes a **Landscape** button. It selects and remembers **Landscape page full screen · Data visible**, then opens the page player from the tap gesture. This rotates the page’s player content on a portrait viewport while retaining BML. It does not claim to change the iPhone’s OS orientation or override native video rotation policy. Native fullscreen remains separately selectable.

The isolated BML bundle now races its animation-frame callbacks with a 100 ms fallback timer. web-bml awaits a frame before loading documents and inside `browser.unlockScreen`; skipped frame callbacks could otherwise leave BML stuck even after the server reports carousel reception. Normal callbacks clear their timer and execute only once. Main-page animation timing is unchanged. Startup/runtime errors from the sandbox are shown in the remote status, and reception is distinguished from waiting for the BML page to load.

The fallback unit test covers suspended paint, normal paint, a late duplicate callback and cancellation. A local browser fixture intentionally disables all native iframe animation-frame callbacks; NTV BML still loaded, resized the video plane, and responded to its Red key. This is a targeted reproducer, not physical iPhone verification. The real iPhone report remains to be confirmed after updating.

The deployed Linux container also passed injected audio-gap validation for both H.264 and HEVC: maximum deviation from a continuous 1024/48000-second AAC packet clock was 0.0007 ms. This verifies the clock-gap repair; it does not prove the reported mobile lip-sync problem is fully resolved.


### v0.25.0 — delayed broadcaster d subscription

TBS's startup document subscribes its DataButtonPressed beitem only after startup timers and module locks. The sandbox queues the initial d until the pinned web-bml document exposes an active subscription. Checks run every 250 ms for at most two minutes; an explicit later d starts a fresh bounded wait. Auto-open occurs once for a hidden startup document and does not repeatedly reopen a user-closed page. Verified against the privately captured TBS carousel; the capture is not bundled.

### 2026-11-05 — iOS double-tap prevention

The receiver imports the same original `web/touch-gestures.js` guard as the
main app. It cancels the second iOS touch gesture before WebKit zoom recognition
and replays one ordinary mouse activation for repeated controls. Its own document
also applies touch-action:manipulation; the opaque sandbox and CSP remain intact.
Rebuilt with the existing lockfile: decoder / dependency / license output unchanged,
frame bundle updated. Event tests cover repeated activations and cancellation;
physical iPhone/iPad Safari and PWA zoom behavior remains to be confirmed.

## Global receiver and optional communication (2026-11-05 candidate)

Receiver postcode/prefecture/region are now revisioned **server-wide** settings.
Only administrators save; authenticated/allowed viewers read the shared values.
Device-local legacy receiver data is neither uploaded nor deleted implicitly.
Unset remains unset until an administrator saves a region. Changing the shared
revision reloads an open BML frame; Tokyo time and memory-only NVRAM remain.

`network.js` supplies the pinned web-bml `IP.get` and
`IP.transmitTextDataOverIP` callbacks through validated parent messages. The
iframe retains `connect-src 'none'`, `form-action 'none'` and opaque origin.
Networking defaults off, with separate exact-origin administrator allowlists
for reads and HTTPS interactive submissions. The parent shows each POST
destination/form body in a confirmation dialog and obtains a one-use,
short-lived server approval bound to that payload and receiver generation.
No real votes/submissions are sent as part of automated validation.

The backend verifies current playback ownership/ACL, receiver generation and
policy before DNS/connect/read/return. DNS addresses are checked and pinned;
private/special IPv4/IPv6, credentials, nonstandard ports, redirects, cookies
and custom headers are rejected. Limits: four network/DNS jobs, one network
request per playback at a time, 30 per minute, 4 KiB POST, 1 MiB response;
frame bridge caps outstanding requests and total received data. TLS verification
remains on. MHEG networking, payments, arbitrary forms, ICMP, permanent storage,
external-app launching and authentication/cookie-based services remain outside
this adapter. Broadcasters may require unsupported receiver features or a
Japanese server address; enabling communication does not guarantee each service.

Rebuilt with the existing package-lock and unchanged dependency versions; the
Node TS decoder bundle is unchanged, while `web/bml-frame.html` includes the
new bridge. Test `tests/test_bml_network.cjs` as well as receiver/date/clock tests.


## Account NVRAM persistence — 2026-11-05

This change supersedes the historical memory-only NVRAM notes above for signed-in
accounts. The receiver still has no direct app storage, cookie, network or filesystem
access. Its bounded memory shim sends cell changes through the validated parent
bridge. Before carousel playback the parent loads server cells for the current
account/upstream/channel. Location remains a separate account profile and does not
accept broadcaster-written receiverinfo as a settings change. Broadcaster database
cache and other non-NVRAM keys remain ephemeral. Anonymous receivers stay memory-only.

Server saves require the exact playback owner and current ACL/receiver generation.
Limits: 512 cells / 64 KiB per service, 128 services / 1 MiB per account, 512-character
keys / 8 KiB values. Cell patches merge independent changes; the last accepted write
wins for the same cell. Devices already open on the same service do not receive
live synchronization; reopen d Data to reload saved state. Storage is per TaoHub
instance, not replicated between hosts or ports. Failed saves are reported in the
receiver status. Closing d Data flushes queued changes, pagehide attempts a beacon;
an abrupt network loss or browser termination can still lose the latest write.

Rebuilt from the existing lockfile. Decoder and third-party notices are byte-identical;
only the isolated frame bundle changes. No broadcast NVRAM contains application
credentials. No real interactive submission was used for these tests.

### v0.30.3 — saved Always Allow (2026-11-05)

The parent/transport policy now supports an administrator-saved `always_allow`
boolean (off for old/new settings). When networking and this option are on,
public HTTP(S) GET/POST bypass the origin lists and the parent confirmation /
one-use approval, including HTTP broadcaster beacons. Network disable, playback
ownership/ACL/generation checks, policy revocation, pinned public DNS, request
limits, response limits and the opaque frame CSP are retained. No dependency or
generated BML bundle changed: this option is implemented in the existing parent
and backend bridge. Automated tests use synthetic submissions only.

### v0.30.4 — NHK and commercial broadcaster networking

The backend adds one narrow Always Allow compatibility response: NHK's empty
HTTP root POST (`Denbun=`), upstream status 470 and exact response byte `1`,
is exposed as 200 to the existing bridge. Raw status and the compatibility marker
remain in API diagnostics; nonempty submissions, query/path variants, other
origins and other error responses are unchanged.

`network.js` also implements ARIB confirmIPNetwork TCP mode through the parent
CHECK operation. TV Asahi actually requests d.tv-asahi.co.jp, type 0, 3000 ms.
The backend connects to pinned public TCP/80 without sending application data;
ICMP remains unsupported. Bounds, ownership/ACL/generation, revocation, rate
limits and DNS restrictions apply. The frame was rebuilt with the existing
lockfile; decoder and third-party license hashes did not change. A transport-only
HTTPS DNS fallback handles all-fake 198.18/15 answers and validates the returned
public addresses; direct fake/private destinations remain blocked.

KonomiTV's reference proxy:
https://github.com/tsukumijima/KonomiTV/blob/master/server/app/routers/DataBroadcastingRouter.py

### v0.30.5 — serialize remote resources

The parent intentionally brokers one network operation at a time. The frame now
queues at most 64 accepted requests instead of concurrently sending eight and
losing replies from the busy parent. FIFO progress covers GET/POST/CHECK, error,
malformed response, disable/re-enable and the 8 MiB download cutoff. The original
128-request ceiling and backend limits remain. A canceled active request retains
its wire slot until its response/timeout so re-enable cannot race the parent.
The in-frame resource cache receives a private cache hint to deduplicate shared
assets; application HTTP remains no-store and the frame's memory/cache is not
persisted. The fixed-lock build changes only the frame; decoder and third-party
license output remain byte-identical.
