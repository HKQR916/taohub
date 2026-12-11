# GitHub synchronization

Repository: https://github.com/HKQR916/taohub, branch `main`.

The user authorized Codex to commit and publish each completed, verified batch
of authorized changes. This replaces the earlier no-GitHub instruction and does
not authorize deployment or publishing runtime/private information. No background
filesystem watcher is installed. Changes made outside the active task must still
be reviewed for scope and ownership.

## Before publishing

1. Read AGENTS.md and inspect Git status, upstream and the task's diff.
2. Run checks appropriate to the actual change. Source runtime tests run from
   `work/mheg-review/source/`; this workspace layout must remain intact.
3. Run `python3 tools/github_sync.py audit`, then `prepare --path PATH` for the task-owned files (repeat --path as needed).
   Use `--all-reviewed` only after reviewing the complete candidate batch. This fetches public
   main, refuses a moved/unreconciled upstream, reviews exact candidate paths and
   high-confidence credential patterns, stages only the reviewed allowlist and
   writes `.git/taohub-sync/plan.json`. Inspect `git diff --cached --stat` and the
   staged text diff. Pattern scanning is not a complete secrets/legal guarantee;
   review the actual content, assets, provenance and notices too.
4. Keep `.env`, real connection/access/translation settings, receiver/account
   state, deployment metadata, captures, recordings, TLS/SSH material, archives,
   caches and node_modules excluded. Required package/source JSON and TypeScript
   must remain. Originals of local operational notes stay outside tracked paths.

## Native Git publication

After task verification and staged review, Codex can run:

```bash
python3 tools/github_sync.py publish --path PATH --message 'Describe the completed change'
```

Repeat --path for this batch's files. `--all-reviewed` is for a fully reviewed
snapshot/import, not an excuse to include someone else's work. The helper refuses
staged changes outside the selected batch, preserves unrelated worktree edits,
checks authentication before committing, and uses ordinary non-forced Git push.
It records the resulting commit/remote/tree in `.git/taohub-sync/receipt.json`.

Native Git authentication must be configured once on this workstation. The
GitHub connector's access does not automatically authenticate local Git. Credentials
belong in the user's GitHub CLI/keyring configuration, never this repository.
The initial import's large font transfer through the connector did not complete;
small text-blob creation was verified, but no branch was changed through that API.
Use native Git for the complete large snapshot.

## Publishing through the connected GitHub plugin

The GitHub connection has repository write access; CLI Git authentication is a
separate capability and is not required for this workflow. Do not extract or save
connector credentials. Use Git Data API tools to publish the reviewed index:

- Read immutable staged blobs by SHA with `git cat-file`, not mutable worktree
  files. Upload binary/large blobs with create_blob(base64); never print the
  payload. A Node REPL can read the Git object directly; functions.exec can pass
  its returned data to the GitHub tool without emitting the body to the chat.
- Construct the full tree with reviewed paths, exact modes and blob SHAs (small
  UTF-8 text can use inline content). Its returned SHA must equal plan.tree_sha.
- Fetch main again before writing. If it changed, stop and reconcile the new
  commit. Create the commit with the inspected base as its parent and update
  main with expected_sha, force=false. Never overwrite unrelated remote changes.
- Fetch the resulting public commit locally. Before changing the local branch,
  confirm its tree equals the reviewed index tree and the worktree still matches
  staged files. Then fast-forward main to that descendant commit, keeping files
  and ignored private state intact. Verify a clean tracked tree and matching
  local/remote heads. Leave newly modified worktree files untouched if another
  edit arrived during publishing; report and handle the next batch separately.

If authenticated CLI Git is available, a normal reviewed commit and fast-forward
`git push origin main` is also allowed. There is no forced update. On an error,
keep local work and report the real state. Do not call a failed or partial upload
successful. Publication receipts/plans belong in `.git/`, not committed source.

## Automatic Release after each completed batch

The user's 2026-12-11 standing authorization includes a GitHub Release and shared
Ubuntu/Synology source package for every completed, verified batch, including docs.
`publish` now calls tools/publish_release.py after the source push. Source success
and Release success are separate; a failed Release must not be reported complete.

The publisher reads the current application version from the committed application
README. It allocates a new package revision (for example v0.32.7.2), reserves draft
and orphan-tag numbers, and packages that same immutable main commit. It checks
all source blobs/modes/timestamps, all four asset hashes/sizes, the public latest
installer, the versioned archive checksum and the extracted files. It uses only
`--download-only`, never installs or restarts services during publication checks.

Interrupted runs retain their draft. Retry after resolving the actual error:

```bash
python3 tools/publish_release.py --commit HEAD
```

A retry reuses the same commit's release, uploads only missing assets and refuses
mismatching existing assets. It does not force tags or clobber published files.
Receipts/evidence are under .git/taohub-sync and .git/taohub-releases (not source).
The authenticated GitHub CLI is used for attachments; credentials stay outside Git.
The helper finds gh on PATH or the previously configured workstation CLI path.

All three public READMEs keep the stable latest downloader URL, whose generated
script pins the matching archive tag/hash. No per-release README filename rewrite
is needed. Manual Git/connector publication still requires running this publisher.
Do not add a new completion-only documentation commit just to record a receipt:
that would be another release batch. Report the actual result in final and use
local receipts for the current publication audit. No watcher/cron is installed.
