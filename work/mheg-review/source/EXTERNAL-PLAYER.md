# Open in VLC / HLS & Original TS Playback

Start a channel or recording, then choose **Open in VLC** beside the playback
actions. Install VLC on the **viewing device** first. The player dialog keeps
**Download playlist**, **Copy HLS link** / **Copy stream link**, **Resume in
TaoHub**, stream format switching (when permitted), and desktop setup available
if launching is blocked.

## Stream modes (Playback settings → Open in VLC)

- **Original TS · No transcoding (all tracks · default)**: Default mode for
  unrestricted accounts (named administrators or accounts/guests without lower
  bitrate, resolution, fps, or codec limits) on both **live TV** and
  **recordings**:
  - When selected, selecting a live channel or recording immediately opens a
    lightweight standby `PassthroughSession` via `POST /api/vlc-session` without
    running `ffprobe` or starting FFmpeg, so **Open in VLC** is clickable right
    away before any transcoding begins.
  - **Live TV** relays Tvheadend's single-service `profile=pass` MPEG-TS stream
    directly, keeping all original video, audio, subtitle and data tracks untouched.
  - **Recordings** relays the original recording file with HTTP byte-range (`Range` /
    `206`) seeking support.
  - If you stay in TaoHub instead of opening VLC, `/api/play` and
    `/api/recordings/play` transparently adopt that unclaimed standby session via
    `replace` to start browser playback; once VLC claims the raw stream, they keep
    browser transcoding stopped (`passthrough: true`). Restricted accounts stay on
    transcoded HLS automatically.
- **Transcoded HLS**: Exports the active session's transcoded HLS stream with
  the selected quality, audio/subtitle choices and existing account limits.

No additional playback slot or Tvheadend connection credentials are exported.

## Platforms

| Device | Launch method | First-time setup |
|---|---|---|
| iPhone / iPad | `vlc-x-callback://x-callback-url/stream?url=…` | Install VLC; allow the browser to open it |
| Android browser | Explicit `intent:` for `org.videolan.vlc` (`application/vnd.apple.mpegurl` for HLS, `video/mp2t` for Original TS) | Install VLC; allow external apps |
| Windows | TaoHub's `taohub-vlc:` handler | Download `windows.ps1`; run `powershell -NoProfile -ExecutionPolicy Bypass -File .\windows.ps1` |
| macOS | TaoHub's `taohub-vlc:` handler → VLC AppleScript `OpenURL` | Download `macos.command`; run `bash macos.command` |
| Linux | TaoHub's `taohub-vlc:` handler → VLC argument vector | Install VLC, Python3, xdg-utils; download `linux.sh`; run `bash linux.sh` |
| Android / Android TV client | Fresh explicit Android VLC Intent | Updated client0.5.1 and server; TV Playback menu → Open in VLC (HLS) |

> If you previously installed an older desktop launcher before **Original TS**
> support was added, download and run the setup script once again on your viewing
> computer so it accepts `/ts/.../stream.ts` URLs as well as HLS playlists.

Desktop setup changes only the user's dedicated TaoHub launcher/protocol.
It does not install VLC, enable a local HTTP service or change default video file
associations. Windows VLC is found in standard install locations or PATH; macOS
expects VLC in Applications. Browser confirmation, macOS Gatekeeper/Automation
prompts, app-not-installed or managed-device policies can still block launching.
Windows/macOS launchers require physical-OS verification; Linux was tested with
isolated fake VLC/xdg-mime commands, not a real desktop association.

To remove setup, add `-Uninstall` on Windows or `--uninstall` on macOS/Linux.
An old session may expire while you install the launcher: **Reconnect** in TaoHub
before trying again. Downloaded playlists can also be opened in VLC directly,
without registering a desktop launcher.

## EPGStation compatibility

EPGStation also requires desktop custom-protocol setup: its official Windows
example registers `cvlc://` via a batch/registry handler; its macOS example uses
an AppleScript app. The existing desktop launcher selector can reuse that
registration instead of installing the TaoHub handler. This preference is saved
on this device only; no stream URL/token or other user's settings are saved.

The official legacy macOS example prepends HTTPS, so it cannot correctly handle
HTTP/LAN stream URLs. Choose the TaoHub launcher for HTTP on macOS. Windows/Linux
compatibility emits the EPGStation-style `cvlc://` plus full URL; actual legacy
handler/browser behaviour varies and has not been verified on physical systems.
Mobile defaults remain VLC's supported scheme/explicit Intent.

- [EPGStation Windows setup](https://github.com/l3tnun/EPGStation/blob/master/docs/windows-url-scheme.md)
- [EPGStation macOS setup](https://github.com/l3tnun/EPGStation/blob/master/docs/mac-url-scheme.md)
- [EPGStation configurable scheme substitution](https://github.com/l3tnun/EPGStation/blob/master/client/src/shared/settings/urlScheme.ts)

## Session and playback behaviour

The URL is a session-scoped HLS capability, not an API login or upstream password.
It remains private even if no browser cookie is required. No token is saved to
browser storage; copying/downloading explicitly puts it in your clipboard/file.
The usual idle cleanup applies when neither browser nor VLC requests media.
Changing source/channel, Stop, logout from this page, sleep timer expiry and
owner/source/channel revocation continue to end or deny playback.

The web player stops fetching/playing during handoff. It does not automatically
reconnect over VLC if a queued web-player error arrives. Reconnect or **Resume in
TaoHub** explicitly returns playback to the browser and ends the old session.
VLC's recording playhead is independent; TaoHub resumes its last web position.

VLC must reach the TaoHub address shown in your browser. Browser-only reverse
proxy / Cloudflare Access login cookies cannot be transferred automatically.
Web-only BML/MHEG interfaces, DOM overlays and web font/layout choices remain
in TaoHub; burn-in subtitles remain part of the video and HLS WebVTT support
also depends on the receiving VLC version. No promise is made that VLC bypasses
unsupported codecs or provides identical native subtitle styling.

## References checked 2026-12-04

- [VideoLAN iOS URL handler](https://github.com/videolan/vlc-ios/blob/master/Sources/Helpers/Network/URLHandler.swift)
- [VideoLAN Android manifest](https://github.com/videolan/vlc-android/blob/master/application/vlc-android/AndroidManifest.xml)
- [Chrome Android Intents](https://developer.chrome.com/docs/android/intents)
- [VideoLAN macOS AppleScript commands](https://github.com/videolan/vlc/blob/master/modules/gui/macosx/Resources/vlc.scriptSuite)
- [VideoLAN desktop MIME/scheme registration](https://github.com/videolan/vlc/blob/master/share/vlc.desktop.mimetypes)

No VLC binary or upstream source is bundled. Desktop setup and the launch adapter
are TaoHub-owned code; VLC's name identifies the installed playback application.
