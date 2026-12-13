# Preparing the Windows target payloads

Use Python 3.11 or newer and the standard library. Preparation reads the
current checkout and the pinned AxisFlow inputs. It does not run FreeCAD,
AxisFlow, NSIS, setup, uninstall, or tests, and it does not compile a
launcher or an installer EXE.

`packaging/installer/config.json` (schema 2) is the common source for the
UniStation version, Windows file version, current-user scope, NSIS 3.12 pin,
and `freecad_bundled: false`. FreeCAD is installed separately. Python ABI,
FreeCAD bounds, profile, and input hashes belong to the selected entry in
`packaging/build-targets.json`. This preview keeps version `0.1.0-alpha.13`
and file version `0.1.0.13`. It is not a new alpha.13 release and it does not
replace published alpha.12 or the local alpha.13 artifacts.

Both declared Windows targets have `installer.enabled` set to false. The
builder accepts only `--prepare-only`. Without that flag it reports
`installer.enabled` and stops before creating an output directory or starting
a compiler. There is no bypass flag. `--makensis` is not required here and is
not executed.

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
python tools/build-installer.py --prepare-only --target windows-x64-fc263-py313 --input-manifest "D:/external/windows-x64-fc263-py313/INPUT-MANIFEST.json" --payload-archive "D:/external/AxisFlow-0.3.0-win64-FC26.3.zip" --supplement-root "D:/external/fc263-supplements" --output-dir "D:/external/prepare/windows-x64-fc263-py313"
```

The 1.1 archive already contains its corresponding source ZIP and
`SOURCE-INFO.md`: 34 AxisFlow files, build `theme_01`. The 26.3 archive has
31 files. Its `SOURCE-INFO.md` and source ZIP are supplements, copied
byte for byte, and the staged AxisFlow tree then has 33 files. Missing
payload files are not taken from a local AxisFlow checkout.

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

## Gates before steps 3–6

This preview does not declare FreeCAD 26.3 support and it is not a manual
acceptance. `PREPARE-MANIFEST.json` is not a build manifest: it records
`preparation-only` and false for tests, GUI, installer, and native build
execution.

- Step 3 adapts the GUI to the two FreeCAD lines.
- Step 4 runs the agreed integration checks.
- Step 5 separates registry, shortcut, and removal identities.
- Step 6 builds two installer EXEs from one clean commit.

Use a fresh output directory when the staged inventory changes. Published
EXE, ZIP, and manifest bytes remain as they are.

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

Both installers remain disabled. Verify coexistence in an isolated VM,
including installation of 26.3 alongside alpha.12 followed by removal with
the original alpha.12 uninstaller. Check the surviving keys, shortcuts,
module hashes, settings and backups, then launch and update 26.3. Cover
alpha.13 separately, both installation and removal orders for the new pair,
and recovery after an interrupted update.
