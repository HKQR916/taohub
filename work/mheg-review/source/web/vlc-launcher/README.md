# TaoHub desktop VLC launchers

Self-authored per-user protocol setup. Not VLC installers or copied VideoLAN code.
Only HTTP(S) TaoHub session-token HLS master/index paths are accepted. No shell
execution of a received URL, arbitrary VLC command flags or local media paths.
See ../../EXTERNAL-PLAYER.md relative to this source folder (the setup files are
served individually; this README is source documentation only).

Windows uses PowerShell plus HKCU registration; macOS creates a user Applications
AppleScript app; Linux requires Python3 and xdg-utils. Physical Windows/macOS
execution remains unverified. No setup was executed on the user's desktop.
