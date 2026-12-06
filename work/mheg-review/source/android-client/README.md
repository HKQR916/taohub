# TaoHub Android / Android TV client 0.5.1

Independent client for an existing TaoHub server. It does not run Tvheadend,
FFmpeg or the server on the TV. Client and server version numbers are separate.

## Open in VLC (0.5.1)

With the updated TaoHub web/server, Playback → Open in VLC (HLS) hands the current
session to VLC installed on the TV. Touch WebView clients also handle the web
button. Only same-origin, session-scoped HLS links are accepted. Intent extras,
components and credentials are never forwarded; a fresh explicit VLC Intent is
constructed. No native JS bridge or new device permission is added. Old0.5.0
clients do not handle the new launch links. Stop/reconnect ends the same session.
Physical VLC launch/TV behaviour still needs device verification.

## Experimental native live playback (0.5.0)

The regular TV player remains the default. Start a live MPEG-2/AAC channel,
then Settings → Native live test (2 minutes) → Start two-minute test.
The old player stops before the separate native session is created. Stop / Back
returns to TaoHub; select the channel again for normal playback.

The backend must contain native_decode.py and the new server handlers, with
TAOHUB_NATIVE_TEST=1 explicitly enabled. This is not available on older servers.
The current policy requires a signed-in administrator whose limits permit
40 Mbps / 2160p / 60 fps and both existing codec choices. An operator can explicitly
authorize the two-minute administrator diagnostic budget with
TAOHUB_NATIVE_TEST_ADMIN_DIAGNOSTIC=1; this does not edit normal account limits. Other users retain the original player and limits.

This first proof supports one MPEG-2 video and exactly one AAC audio track,
one service only, at most 40 Mbps, 4096×2160 and 30 encoded frames/sec. It has a
fixed 120-second deadline and uses the existing session / channel ACL checks.
The TV chooses a platform hardware video decoder, displays its actual name,
and uses AudioTrack's playback head to schedule video and ARIB presentation.
The server relays the selected TS and verifies headers; it does not run a video
encoder. Header inspection still uses a finite FFprobe process.

ARIB and BML use JavaScript software on the TV, not the video chip. d Data
opens the local carousel in the existing opaque frame; network and persistent
receiver storage are disabled in this prototype. Bitmap caption data units,
DVB/MHEG client decoding, other video codecs, multi-audio and recordings are
not supported here. Use the regular player for those capabilities.
The offline synthetic pass does not prove live Sony compatibility, 1080i
field-rate deinterlacing, audio latency or caption synchronization. The live
native MediaExtractor/MediaCodec path still requires physical-TV verification.

Install TaoHub-TV-0.5.0-native-test-20261125.apk over the existing TV edition.
The same application ID and signing key preserve the saved server and login.

## Experimental offline decoder laboratory

Settings → On-device decoder test runs a packaged synthetic ARIB/BML decoder
without a server. Active playback is stopped only after you choose Stop and run.
Before connecting to a server, the native ⋮ menu also offers the test. Back
returns to TaoHub. Decoder names/hardware flags above the test are read from
Android; they do not establish actual video playback compatibility.

This optional test uses JavaScript software decoders on the device CPU and
keeps its BML iframe opaque/offline. It does not switch live television to
client decoding. DVB/MHEG client decoding remains unimplemented; the separate live experiment above is opt-in.
See [lab build and limitations](decoder-lab/README.md).

## Android TV / Google TV edition

Install `TaoHub-TV-0.5.0-native-test-20261125.apk` on Android 8.0+ with a working Android
System WebView. Enter the **TaoHub website** URL, not the Tvheadend URL. Include
`http://` explicitly for LAN HTTP; addresses without a scheme default to HTTPS.
The website URL, cookies and local storage remain private to this app.

The TV edition now uses Android native views for the channel drawer, favourites,
recording list, search, login, playback controls and settings. It no longer
uses the 0.2.0 web toolbar or spatial navigation between arbitrary web elements.
The existing WebView is retained as the full-screen video/caption/data-broadcast
renderer and session runtime. The separate opt-in native live experiment is described above.

- On launch: a native channel drawer on the left and an intact player preview
  on the right, with Live, Favourites, Recordings, Search and Settings.
  Browse with Up/Down; OK tunes once and closes the drawer. The selected native
  row is retained across catalogue refreshes using the channel ID. Duplicate
  display names cannot select another channel by position/name.
- Tags opens All tags, Untagged and the named tags used by your visible channels.
  The selected tag filters Live and Favourites together with Search. CH+/CH-
  stays inside that tag (and Favourites when selected). Choosing Tags from
  Recordings returns to Live; recording rows are not assigned channel tags.
  Filtering does not tune/stop playback or alter shared visibility/preferences.
  The tag choice is in-memory for the current client page, not a server setting.
- Watching: Up/Down/Left or Back opens the channel drawer. OK/Right opens a
  native control strip. Controls hide after six seconds of inactivity. Hardware
  Channel+/Channel- tunes adjacent channels in the shared visible catalogue;
  Play/Pause also works. A pointer remote can click native controls/list rows.
- Native controls: Channels, Play/Pause, Subtitles, Quality, d Data and More.
  More includes reconnect, audio, favourite, sleep timer, recording ±30s, stop
  and connection settings. Quality/subtitle choices use the server's available
  options and the existing per-channel/recording preference and restart paths.
- Back: controls/data remote → watching → channel drawer → exit confirmation.
  Confirmed exit waits for existing cleanup, with a five-second UI fallback.
  Back in sign-in uses normal history / exit; Home retains the OS behaviour.
- d Data: native menu provides receiver mode, colours, numbers, receiver Back
  and Close. In receiver mode arrows/OK/numbers/physical colour keys operate
  the original BML/MHEG receiver; Android Back leaves receiver mode. To reach
  colour/number controls on a basic remote: Back, OK, d Data. Broadcaster POST
  consent uses a native Send once / Cancel dialog, defaults focus to Cancel,
  and validates the original request identity before invoking its callback.
  It never automatically approves a broadcaster request.
- Sleep timer uses the existing default-off timer. Presets or custom 1–1440
  minutes can be started explicitly; saving a default does not start it.
- Native sign-in fills the existing website login form and submits its existing
  authentication flow. The password is cleared from the native field after
  submission. Remember sign-in uses the website's existing cookie policy.
  Switching accounts releases the existing playback before opening login.

Server-wide administration, receiver location/network policy, detailed EPG,
font/language administration and downloads remain available through the ordinary
website. Native UI text is currently English with Android system fonts; it does
not claim to reproduce the website's custom font files. No server deployment is
needed. The server runtime must expose the existing v0.31.x catalogue/play hooks;
an unrelated website is not converted into a TV app.

## Upgrade and phone build

TV application ID remains `com.taohub.client.tv`, versionCode 5, versionName
0.4.0. The distributed TV APK uses the **same private signing key as TV 0.2.0**;
install over it to keep the saved URL/login. Do not uninstall first. It remains
separate from the original 0.1.0 phone application `com.taohub.client`.

The source still defaults to `com.taohub.client` and retains the ordinary phone
WebView UI unless Android reports TV mode/Leanback. The `.tv` edition always
uses native TV mode, including when installed on a phone/tablet for testing.
The original phone signing key is required for upgrades to the original phone
package. The native top-right phone menu still changes address/reloads/opens the
external browser. Downloads use an external browser and may need another login.
No background playback service, casting service or additional codecs are added.

## Boundaries

Only INTERNET permission is declared. No native JavaScript interface, file or
content access, camera/microphone/storage permissions, mixed-content exception
or TLS bypass. The packaged renderer adapter is injected only into the saved
origin. Native evaluation is origin checked; it exchanges bounded text/options
and validated actions. Catalogue rows are capped at 2,000 per section, options
at 100 per selector, and native snapshot parsing at 6 MB. Untrusted labels are
plain TextViews, not HTML or executable URLs. No upstream credentials are sent
to the TV client by this adapter.

The original HLS, account ACL/session ownership, shared play/preferences,
reconnect, captions, server-side sleep deadline and BML/MHEG sandbox/storage
bridge remain in use. The original player DOM node is retained, so caption and
broadcast layers are not copied or reconstructed. The adapter does not expose
iframe contents or native storage. Connection errors and HTTP authentication
retain the original protected native handling.

## Build

Use JDK17+, `zip`, Python3 and SDK platform35 / build-tools35.0.1:

```bash
bash test.sh
python3 tests/run_tv_browser.py
python3 tests/run_tv_app.py
TAOHUB_APPLICATION_ID=com.taohub.client.tv bash build.sh
```

Set ANDROID_SDK_ROOT. Without signing variables the output is unsigned.
Set TAOHUB_KEYSTORE, TAOHUB_KEYSTORE_PASS_FILE and TAOHUB_KEY_ALIAS to private
paths/alias to produce an installable signed APK. Keep the TV key for future
updates; never put its password in commands, source or the source archive.
Build output stays in ignored `build/`.

ARM Linux local builds reuse the toolchain recorded in SDK-SOURCE.json:
TAOHUB_BUILD_TOOLS_DIR selects native distro aapt2/zipalign plus official
SDK D8/apksigner. TAOHUB_RESOURCE_ANDROID_JAR points to official platform34
resources because the older ARM aapt2 cannot read platform35 compact tables.
Java still compiles against35, min SDK26 / target35 remain unchanged. No JDK,
SDK or build-tool library is redistributed in the APK.

## Verification limits

URL/manifest checks, pure JVM native overlay state tests, browser adapter/login
fixtures and a real web-index/script integration fixture run locally. APK
compilation, signature, alignment and upgrade certificate are checked separately.
These do not validate Android focus rendering or a physical remote. No emulator
or Android TV was connected: actual native layout, IME, hardware keys, WebView
video/subtitles/data broadcast, suspend/resume and long playback remain device
verification items. No production server is restarted by this client change.
