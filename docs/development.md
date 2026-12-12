# Development and source history

Develop the workbench in a clone of
[LeonidWiebe/UniStation](https://github.com/LeonidWiebe/UniStation).
The repository root contains `UniStation/`, `tests/`, `tools/`, `packaging/`
and `docs/`. Do not copy release snapshots between development directories.

## Configure a clone

Use Git and Python 3.11 or newer. From the repository root:

```text
git config core.hooksPath packaging/git-hooks
git config push.default simple
git config pull.ff only
python tools/repository_guard.py
```

The guard validates an exact, reviewed inventory in
`packaging/source-files.json`, permitted source types, size limits, common
credential patterns and local Markdown link targets. The commit hook checks
the staged tree; the push hook checks every outgoing commit, including
intermediate trees. This is a source inventory check, not a product test or a
complete secret scanner. Never bypass these hooks for routine publication.

New or removed files require a deliberate inventory update and manual review.
Keep the list sorted. A policy/inventory change must be reviewed and committed
manually before scheduled checkpoint saving resumes.

## Save work regularly

Start each package on a short `work/`, `fix/` or `feature/` branch from current
`main`. Save a meaningful commit and push after each completed stage. A daily
local checkpoint can also run:

```text
python tools/save-project.py --push
```

The command saves only the approved file set to the current work branch. It
refuses staged changes, modified publication policy, unresolved Git operations,
an unexpected remote or a protected/release branch. Unknown non-ignored files
block saving. It does not merge, rewrite history, execute tests, build software,
publish a release or change another checkout. A checkpoint records work in
progress; it is not acceptance. GitHub contains only commits actually pushed.

Use a descriptive `--message` for a completed stage; use `--check-only` to
validate without staging, committing or sending anything. Keep credentials in
the operating system's Git credential manager, outside the repository.

## Review and release

Review the branch diff and the actual check evidence before merging into
`main`. Preserve existing tags and release assets. Product tests, FreeCAD and
GUI sessions need an explicitly agreed run; no automatic product CI is enabled
by this source-saving setup. Do not attach old test counts to a new commit.

Build a new distribution from a clean, identified commit. Record the source
commit, dependency hashes and performed checks; create a version tag and attach
the installer, manifest and checksums to a GitHub Release. Publish alpha.13 only
as a separate release decision: source updates do not replace the alpha.12
download or alter an existing installer. [Build recipe](../packaging/installer/BUILD.md).

## What stays outside Git

Keep runtime downloads, SDKs, third-party trees, installers, archives, user
profiles, drawings, raw test output and internal task records outside the public
source inventory. Keep necessary `.qm` translations and `.ico` source assets.
[Storage policy](static-data.md) · [Contribution rules](../CONTRIBUTING.md).
