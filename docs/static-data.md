# Source files and external data

This repository contains UniStation sources, test scenarios, build tools,
required source assets and public documentation. The exact publication
inventory is `packaging/source-files.json`. [Development workflow](development.md).

## Working data and immutable records

| Data | Role |
| --- | --- |
| This checkout | Mutable own sources, test scenarios, build recipes and public documentation; tracked by Git. |
| Active task records and profiles | Mutable local working state; outside the public source inventory. |
| SDK/runtime downloads and third-party trees | Versioned external inputs; retain their source/version and SHA-256. |
| Distributions and completed runs | Immutable build/run snapshots, including failed attempts. |
| Current acceptance/status documents | Explain what later review or retesting established; do not rewrite old snapshots. |

A failed first run remains failed in its original JSON even if a later retest
passes. An installer manifest records build-time facts even if manual testing
is accepted later. A current source commit need not match an older distribution.
[Source/installer matrix](distribution.md#source-and-artifact-identities--12-december-2026).

FreeCAD portable distributions, SDKs, third-party source trees, downloaded
archives, completed installers, immutable snapshots and raw test output are
external data. They are not committed here. Installers and their manifests
belong in GitHub Releases. Profiles and private drawings stay local.

On the maintainer's workstation all new static data is stored in
`C:/projects/ustatic/`, using `research/`, `dist/`, `handoff/` and `test-output/`.
Active task records, temporary work, website files and mutable profiles remain
in the surrounding local workspace, outside this repository's public inventory.
Other contributors may use their own external storage paths.

Keep profile-bound modules and live rollback state where their consumers
expect them. Moving those requires checking the launcher/restore bindings;
do not treat a live profile as a disposable SDK copy. Completed isolated run
directories, including their captured profiles, are archived as run evidence.

Store reusable test runtimes and pristine configuration snapshots with the
other external inputs. Prepare each run in a separate writable profile with
its own logs and documents. When relocating an input, verify its SHA-256 and
update the active manifest and launcher paths. Preserve the paths recorded
in archived runs. Use a static preflight to verify the new bindings before a
runtime check.

Retired development trees and publication clones are external archives too.
Preserve their uncommitted changes, index, refs and complete file snapshots
before removing them from the workspace. Keep linked Git worktrees together;
if relocated, repair their links and verify the original branch/index state.
Do not use an archived release checkout as an additional development base.

Supply build dependency and output paths explicitly. Check pinned hashes before
using external inputs. Never overwrite published installers, source archives,
manifests or completed evidence when updating working documentation.
Historical paths in those immutable files remain historical values.

Git history preserves committed source changes. It does not back up ignored
files, uncommitted changes or the external static-data store; back those up
separately. Repository source updates do not execute FreeCAD or tests and do
not establish acceptance of a newly built installer.
