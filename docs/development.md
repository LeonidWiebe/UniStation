# Development and source history

Develop the workbench in a clone of
[LeonidWiebe/UniStation](https://github.com/LeonidWiebe/UniStation).
The repository root contains `UniStation/`, `tests/`, `tools/`, `packaging/`
and `docs/`. Do not copy release snapshots between development directories.

In the maintainer's surrounding workspace the canonical checkout is
`workspaces/audit-alpha12`; its `.git` is inside that directory, not in the
workspace root. Root compatibility commands delegate to this checkout.
Only the exact public inventory is sent to GitHub; local task/history records,
profiles, website files and external archives are backed up separately.

Choose one checkout for the source, tests, build tools and public documentation.
Keep retired root trees and release clones in external archives. Local entry
points may delegate to the chosen checkout; keep their implementation there,
so a source update cannot leave another active copy of a build or test tool.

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
manually before checkpoint saving can use the updated policy.

## Save work regularly

Start each package on a short `work/`, `fix/` or `feature/` branch from current
`main`. Save a meaningful commit and push after each completed stage. Run the
helper manually from the checkout root:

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

No daily schedule is enabled by these instructions. The maintainer's earlier
daily checkpoint automation is paused; do not resume it without a new request.

## Manual branch and merge cycle

Start with a clean checkout and choose a new branch name for the task:

```text
git fetch origin
git switch -c work/topic origin/main
```

Make the scoped changes, inspect the diff and perform only the agreed checks.
For files already in the approved inventory, save and send the branch:

```text
python tools/repository_guard.py
python tools/save-project.py --message "Describe the completed change" --push
git diff --stat origin/main...HEAD
git diff origin/main...HEAD
python tools/repository_guard.py --commit HEAD
```

Review the actual branch diff and evidence before advancing `main`. With a
clean checkout and no divergent changes, use a fast-forward:

```text
git fetch origin
git switch main
git merge --ff-only origin/main
git merge --ff-only work/topic
git push origin main
git switch work/topic
```

If the branch or `main` has diverged, stop and review the integration separately.
Do not solve it with force-push or a destructive reset. Verify the remote SHA
after sending; keep the task branch for its history. A source-saving check does
not replace an agreed product test or constitute feature acceptance.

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

When closing a task, move its completed evidence to external versioned storage,
record the actual paths in current local documentation and preserve historical
paths inside immutable logs/manifests. Retain active task packets and profiles.
Published ZIP/EXE contents are build snapshots; update current guides in Git
instead of changing those archived bytes. [Artifact identities](distribution.md).
