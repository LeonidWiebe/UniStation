# Preparing the Windows target payloads

Use Python 3.11 or newer and the standard library. `--prepare-only` reads the
current checkout and the pinned AxisFlow inputs. It does not run FreeCAD,
AxisFlow, NSIS, setup, uninstall, or tests, and it does not compile a
launcher or an installer EXE.

`packaging/installer/config.json` (schema 2) is the common source for the
UniStation version, Windows file version, current-user scope, NSIS 3.12 pin,
and `freecad_bundled: false`. FreeCAD is installed separately. Python ABI,
FreeCAD bounds, profile, and input hashes belong to the selected entry in
`packaging/build-targets.json`. The version in that common config is
`0.1.0-alpha.17`. Preparing or compiling does not replace published bytes.

Both declared Windows targets set `installer.enabled` to true.
`--prepare-only` returns before the compiler and does not require
`--makensis`. Without `--prepare-only`, an enabled target requires
`--makensis` to be an existing file. That check does not hash the compiler.
The NSIS pin in config is not a runtime verification of the launched file.
There is no bypass flag. A target with `installer.enabled` false still errors
before creating an output directory or starting a compiler.

Use a new output directory outside the checkout and outside the input trees.
An existing path is left in place. A symlink or other reparse point on the
output path is refused.

## Commands

Run these from the source checkout. The example directories stand in for the
paths on the machine that holds the inputs.

FreeCAD 1.1 / Python 3.11:

```text
python tools/build-installer.py --prepare-only --target windows-x64-fc11-py311 --input-manifest "D:/external/windows-x64-fc11-py311/INPUT-MANIFEST.json" --output-dir "D:/external/prepare/windows-x64-fc11-py311"
```

FreeCAD 26.3 / Python 3.13:

```text
python tools/build-installer.py --prepare-only --target windows-x64-fc263-py313 --input-manifest "D:/external/windows-x64-fc263-py313/INPUT-MANIFEST.json" --output-dir "D:/external/prepare/windows-x64-fc263-py313"
```

Without `--payload-archive` and `--supplement-root`, the package and
supplement locations are the paths recorded in the input manifest. The two
options only move those inputs to another directory. Expected hashes, the
payload prefix, and the allowed supplement names stay the pins in
`packaging/build-targets.json`.

The upstream Windows ZIP may contain backslash separators written by
PowerShell Compress-Archive. Only after the complete package SHA matches its
versioned pin does the reader normalize those separators. Source archives and
the general ZIP reader retain strict forward-slash paths; traversal, device
names, duplicates and Windows case/path collisions remain errors.

```text
python tools/build-installer.py --prepare-only --target windows-x64-fc263-py313 --input-manifest "D:/external/windows-x64-fc263-py313/INPUT-MANIFEST.json" --payload-archive "D:/external/axisflow-0.3.1-package.zip" --supplement-root "D:/external/fc263-supplements" --output-dir "D:/external/prepare/windows-x64-fc263-py313"
```

The file counts and hashes are the pins in `packaging/build-targets.json`
and the alpha.17 build manifests. The 1.1 package is AxisFlow 0.2.1
`theme_01-lifecycle` (module SHA-256
`f3929710ea803adda740acb99e5b29a7705fd020f8898d937497751f955d335b`).
The 26.3 package is AxisFlow 0.3.1 (module SHA-256
`26bf655af0c58fc9769f9557d60f136e6aef95add9ea7c31af85b009bb0526e8`).
Each package is staged with its `SOURCE-INFO.md` and source ZIP. The example
path above is not itself a pin. Missing payload files are not taken from a
local AxisFlow checkout. The older theme_01 hashes `222678c6…` and
`7daa0ffd…` are not these packages.

## Stages

| Path | Contents |
| --- | --- |
| `stage/UniRuntime` | Current `UniStation/` sources, byte for byte, plus `LICENSE`, `THIRD_PARTY_NOTICES.md`, and generated `package.xml` and `PACKAGE-MANIFEST.json`. |
| `stage/AxisFlow` | Pinned files under the target prefix, plus allowed supplements. Other members of the 1.1 archive are not installed. |
| `stage/UniDocs` | Installer and repository documentation used by setup. |
| `stage/Support` | Rendered startup macro, licenses, user text, and `Installer-source.zip`. |

Generated metadata is separate from the runtime source inventory. TS, QM, and
ICO bytes are copied, not rebuilt. `stage/Support` has no
`Launch-UniStation.exe`, no setup EXE, and no placeholder for either file.
That support set stays incomplete until a later native build.

`target.nsh` is the preview define list for the selected target, including
the FreeCAD runtime bounds, `PYTHON_VERSION`, and `PYTHON_DLL`. `payload.nsh`
is the per-file copy table of the staged files. `PREPARE-MANIFEST.json`
records the target id, version, hashes of the files actually written, the
runtime sources, the package, source archive, `SOURCE-INFO`, supplements, and
git provenance. A dirty working tree is allowed and is written down. The
result is a preparation preview, not a clean release commit or tag.

The checkout `package.xml` is not modified. The generated copy uses the common
UniStation version, subdirectory `./`, the target `pythonmin`, and the target
AxisFlow `version_gte`. FreeCAD 1.1 metadata bounds are 1.1.1–1.1.5 because
FreeCAD compares an extra revision component; startup and the setup probe
still allow only 1.1.1–1.1.4. The metadata value 1.1.5 is not an extension of
supported releases. FreeCAD 26.3 metadata minimum and maximum are both
`26.3.0.20261203`. Runtime checks use version 26.3.0, build revision
`20261203`, and the source commit declared for that target. The two lines are
not collapsed into a range from 1.1 through 26.3.

The startup macro checks `sys.platform`, pointer size, the target Python
minor, and the FreeCAD version before importing AxisFlow or UniStation. For
26.3 it also reads the numeric revision from `App.Version()[3]` and the
source hash from `App.Version()[7]`, and missing data is a failure. The setup
probe of `FreeCADCmd.exe --version` does not prove that commit; it checks the
version string, x64, and the named Python DLL, and it is not a full ABI
probe. An explicit FreeCAD.exe path still does not fall back to another
installation.

## Prepare and compile

`--prepare-only` writes a preparation preview. `PREPARE-MANIFEST.json` is not
a release build manifest. Git provenance in the builder is marked as a
preview: `is_release_commit` is false and `release_tag` is empty, including
when the checkout is a tag. That flag is not a statement that no installer
was built from an earlier commit.

An enabled build, without `--prepare-only`, checks that `--makensis` exists
and then runs it for the launcher and `UniStation.nsi`. Existence of the
compiler file is the check. The config archive hash is not compared to that
file before launch.

FreeCAD's version string is checked by the setup probe. Revision and source
commit are checked by the 26.3 startup macro from `App.Version()`, before
the workbench import. The 1.1 target has no revision or commit pin, so the
macro does not perform that check. The setup probe does not prove the commit.

Use a fresh output directory when the staged inventory changes. Published
EXE, ZIP, and manifest bytes remain as they are. This description is not a
new compile or a new smoke.

## Windows coexistence contract for step 5

The target specification reserves HKCU\Software\UniStation\Setup for 1.1
and HKCU\Software\UniStation\Targets\FC26.3\Setup for 26.3. The alpha.12
uninstaller deletes the entire legacy Setup subtree. Keep both setup and
uninstall keys disjoint across targets. Reject equality and ancestor paths
in either direction by comparing complete components case-insensitively.

Generate the owner, labels and shortcut paths from the selected target.
Keep the 26.3 Start menu folder separate from the legacy UniStation folder,
including Uninstall.lnk and UniStation.url. Before writing, verify the actual
FreeCAD build, ABI and profile even for a manually selected executable.
Resolve custom Mod, state and backup directories, including aliases, and
reject overlap with the other installation.

The alpha.17 `packaging/build-targets.json` assigns separate registry keys
and shortcut names to the two setups. The generated BUILD-MANIFEST records
the pinned inputs, payload and artifact hashes, not those installer fields.
A new run that installs both, removes one, and checks that the other still
launches is not recorded here. Published bytes stay in place.
