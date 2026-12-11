# Source installation releases

GitHub Releases carry one source package for Ubuntu and Synology. This is not
a prebuilt Docker image or a Debian package. Docker builds the existing media
pipeline locally, using the selected installer options. Required source, vendor,
fonts, photos, prebuilt web assets and license notices remain in the archive.

## Build from reviewed source

Run tests for tools and the affected installer paths, review publication boundaries,
and commit the intended batch first. Build from that immutable commit:

```bash
python3 -m unittest discover -s tools/tests
python3 tools/build_release.py --ref HEAD --tag v0.32.7.1 --out work/release-output
```

Use a new output directory. The builder refuses to replace existing assets.
It uses Git's committed application subtree, never a worktree directory walk.
The package layout is `harbour-tv/`, suitable for `cd harbour-tv` and the existing
`install.sh` / `install-synology.sh`. Git's nested source layout is unchanged.

Outputs:

- `taohub-v0.32.7.1.tar.gz`: gzip level 9, commit-timestamp tar entries and a deterministic gzip header, application source.
- `install-taohub.sh`: version-pinned downloader with the archive SHA256 embedded.
- `SHA256SUMS`: SHA256 for the archive, downloader and release metadata.
- `release.json`: source commit, application tree, release tag, archive hash and count.

The downloader requires Bash, curl, tar, sha256sum, mktemp and awk. It uses HTTPS,
verifies the pinned hash, checks archive paths/types and refuses existing target
directories. It dispatches to the Ubuntu or Synology installer, forwarding arguments
without evaluating them. `--download-only` verifies/extracts without running either
installer. Staging is removed on exit; an extracted installation is retained for
inspection if the underlying installer fails. It never deletes an old installation.
The user must keep the original settings, Compose project/overlays and data when
upgrading. The new-install shortcut is not an in-place updater.

## Publish and verify

Create a draft release targeting the exact reviewed commit, attach all four assets,
and verify their names, checksums and contents before publishing. Do not overwrite
an existing release/tag/asset. Keep each release downloader pinned to its own tag;
the public `/releases/latest/download/install-taohub.sh` link selects the latest
published downloader, which then fetches its matching versioned archive.

After publishing, test the public latest link and `--download-only` in an isolated
folder. Verify the release tag resolves to the packaged commit, the archive files
match that commit's application tree, and no private runtime state or build caches
were included. Download verification does not prove a physical DSM installation,
GPU support, or full source compilation on every supported architecture.

GitHub's link format is documented in
[Linking to releases](https://docs.github.com/en/repositories/releasing-projects-on-github/linking-to-releases).
