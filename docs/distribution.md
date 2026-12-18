# Distribution

## Alpha.17 published release — 18 December 2026

`v0.1.0-alpha.17` is the installer-language correction release. It fixes NSIS
input decoding with `/INPUTCHARSET UTF8` for both installers and the native
launcher; previously custom Russian `LangString` values appeared as mojibake
while built-in MUI translations stayed correct. It was built from clean commit
`d0bbd24dec7c65c663e9a25e0cd83706b8c2430a`; annotated tag object
`4eea4f07a703bc7f600491bf5ae78c6516a6971c`. Alpha.16 and earlier artifacts
are unchanged.

| Asset | SHA-256 | Size |
| --- | --- | --- |
| [Windows setup for FreeCAD 1.1.1–1.1.4](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.17/UniStation-0.1.0-alpha.17-win64-fc1.1-setup.exe) | `5b0f8d74b613359417bc14d28f28970b04f6cd4d227b773d28dc51976193b73b` | 3 750 366 |
| [Windows setup for FreeCAD 26.3.0 rev 20261203](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.17/UniStation-0.1.0-alpha.17-win64-fc26.3-setup.exe) | `8ad8a89ffdb565dc6d54d9af047956b6004f8f4c3f96ebf2eb289c1d41f5225e` | 3 898 972 |
| [Source ZIP](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.17/UniStation-0.1.0-alpha.17-source.zip) | `87975e73af8688aaaf7bb4af5df249b8ec88cb87b521f149cba3ec12d08b01a5` | 563 197 |
| PUBLISH-ATTESTATION.json | `265a8a0d2837c6707676434222d772f037984356a5626a7657ba3cad752dca01` | 1 797 |

The release also carries each target's BUILD-MANIFEST.json, `.exe.sha256` and
SHA256SUMS.txt. Both manifests record `provenance_kind=clean-commit`,
`dirty=false` and the release commit. Packaging tests passed 26/26; installer
smoke upgraded 1.1 from alpha.16 and installed/removed 26.3 beside it without
changing 1.1. The UTF-8 fix is applied at compilation. On 18 December 2026 the
user visually confirmed that the Russian text in the alpha.17 wizard renders
correctly, so the reported installer-language defect is closed.
[Release notes](https://github.com/LeonidWiebe/UniStation/releases/tag/v0.1.0-alpha.17).

## Alpha.16 published release — 18 December 2026

`v0.1.0-alpha.16` contains the audit-remediation changes for ownership-safe
compensation, isolated restoration steps and recovery warning handling, plus
the builder provenance and compiler/document checks. It was built from clean
commit `3e83fede7eda5f5fff7a6ee67ecc50e213fe0944`; annotated tag object
`8f534fcf4d91d66805bf6e829f8777354426ceb6`. Alpha.15 and earlier artifacts
are unchanged.

| Asset | SHA-256 | Size |
| --- | --- | --- |
| [Windows setup for FreeCAD 1.1.1–1.1.4](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.16/UniStation-0.1.0-alpha.16-win64-fc1.1-setup.exe) | `768e4e5309e45f1d7dde1027b2fcab2d8afd471df12057a2b90e98acf286fb48` | 3 749 835 |
| [Windows setup for FreeCAD 26.3.0 rev 20261203](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.16/UniStation-0.1.0-alpha.16-win64-fc26.3-setup.exe) | `8c734af02be4307e2775b2b7c0a02fe0b0ad23b7b2a99b8acdddff27979c59bb` | 3 898 702 |
| [Source ZIP](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.16/UniStation-0.1.0-alpha.16-source.zip) | `7834b340ed25160f62cb571ea50681d54688e413835c9d1107257879d34710f3` | 561 997 |
| PUBLISH-ATTESTATION.json | `380b2d9dd7e0f30bf505e008928d346fa98f66b5fb6c98fee709307bf63db7ae` | 1 797 |

The release also carries each target's BUILD-MANIFEST.json, `.exe.sha256` and
SHA256SUMS.txt. Both BUILD-MANIFEST files record `provenance_kind=clean-commit`,
`dirty=false`, the same compiler SHA-256 `b043e554…98eff` and the release
commit. Both embed `docs/installation.md` naming alpha.16. The publication
attestation records tag-object identity, commit and asset digests.

Verification for this cut: axisflow-core **123/123**; packaging **25/25**;
FreeCAD 1.1.4 hidden GUI palette_editor **7/7**, levels_ui **7/7**,
change_attributes **14/14**, layer_recovery **25/25**. FreeCAD 26.3 targeted
Keep RGB passed and the 19 legacy applicable recovery cases passed; the newer
fast A→B→A hidden-document-switch case remains unconfirmed on 26.3. The
alpha.16 installer smoke upgraded 1.1 from alpha.15, then installed 26.3
beside it and removed only 26.3 while the 1.1 state, shortcut and files stayed
intact. [Release notes](https://github.com/LeonidWiebe/UniStation/releases/tag/v0.1.0-alpha.16).

## Alpha.15 published release — 18 December 2026

`v0.1.0-alpha.15` was built from the clean commit
`8f6eb43b412e32b0e8abe889321778e3dc1d7c23`. It includes the accepted
attribute/palette write rollback and Draft appearance recovery stabilization.
Alpha.14, its tag and its assets remain unchanged.

| Asset | SHA-256 | Size |
| --- | --- | --- |
| [Windows setup for FreeCAD 1.1.1–1.1.4](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.15/UniStation-0.1.0-alpha.15-win64-fc1.1-setup.exe) | `82053a7b1c3ff07fb4c2a83de9ea332c7232e0589b44fb4823d3223f339dfb7f` | 3 747 205 |
| [Windows setup for FreeCAD 26.3.0 rev 20261203](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.15/UniStation-0.1.0-alpha.15-win64-fc26.3-setup.exe) | `b1ef694aade72c579aaa01ed9a387b0d1268d3669d6c752b0bb9875ed5539a81` | 3 896 023 |
| [Source ZIP](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.15/UniStation-0.1.0-alpha.15-source.zip) | `604992a1dc96e3865e770305613a3f35d9d7fa33796e25cbe2c359445e83a0f5` | 558 350 |

The release also carries each target's BUILD-MANIFEST.json, `.exe.sha256` and
SHA256SUMS.txt. Both targets keep their separately pinned AxisFlow builds and
installation identities. Verification for this release: axisflow-core 119/119;
FreeCAD 1.1.4 hidden GUI palette_editor 6/6, levels_ui 7/7,
change_attributes 14/14, layer_recovery 24/24; FreeCAD 26.3 targeted Keep RGB
passed and adapted layer_recovery passed 19/19 applicable cases. The 1.1
installer upgraded a local alpha.14 install; 26.3 installed beside it and was
removed without changing the 1.1 state, shortcut or files. Installer EXEs are
unsigned; an installed-shortcut GUI launch and forced-failure recovery were
not rerun for this release. [Release notes](https://github.com/LeonidWiebe/UniStation/releases/tag/v0.1.0-alpha.15).

## Alpha.14 published release — 18 December 2026

`v0.1.0-alpha.14` was built from the clean main/tag commit
`376ea7ae2a5b69355b5869da0df7b3bfa58250d3`. The source ZIP, tag and release
attachments identify that commit; the tag itself is unchanged.

| Asset | SHA-256 | Size |
| --- | --- | --- |
| [Windows setup for FreeCAD 1.1.1–1.1.4](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.14/UniStation-0.1.0-alpha.14-win64-fc1.1-setup.exe) | `c6c239a1c2e2d796e606943d815d3e50c0625cdcd48c8f4867f8a6e972f08ab6` | 3 732 694 |
| [Windows setup for FreeCAD 26.3.0 rev 20261203](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.14/UniStation-0.1.0-alpha.14-win64-fc26.3-setup.exe) | `9370e2327fd6e7eaf6f0267ac502d43bef0affdc7d040b804d0eabeaa86677b7` | 3 881 646 |
| [Source ZIP](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.14/UniStation-0.1.0-alpha.14-source.zip) | `a67e8a93b4294d55da13e774c26ac97ef57b397855aa595de6165f9b976d1a3a` | 541 931 |

The release also carries each target's BUILD-MANIFEST.json, `.exe.sha256` and
SHA256SUMS.txt. The 1.1 installer pins AxisFlow 0.2.1 `theme_01` lifecycle
backport (`AxisFlow.pyd` SHA-256 `f3929710…d335b`); the 26.3 installer pins
AxisFlow 0.3.1 (`26bf655a…526e8`). Both installers carry 63 common UniStation
runtime source files and their own generated metadata. They use separate
registries/Uninstall entries; 26.3 also has a separate Start-menu folder.
[Release notes](https://github.com/LeonidWiebe/UniStation/releases/tag/v0.1.0-alpha.14) ·
[G4 outcome](testing.md#interactive-document-close-on-windows).

Targeted checks: G4 six Windows scenarios on 1.1.4 and six on 26.3.0 in the
recorded scope; axisflow-core 107/107; packaging 24/24. The 1.1 installer
upgraded a local alpha.13 install with matching payload hashes. The 26.3
installer was installed into an isolated Mod, verified and uninstalled.
Installed-shortcut GUI launch, full regression and forced-failure recovery
were not re-run in this installer smoke. Installers are unsigned.


<a id="source-and-artifact-identities--12-december-2026"></a>

## Source and artifact identities — 13 December 2026

| Item | Identity and contents | Recorded verification |
| --- | --- | --- |
| Functional baseline | `940a323` includes native Draft Layer and FIX-002/003. | Targeted source checks, including 27 Wire Python tests and four distinct Qt cases across the first run and its one-case retest. |
| Windows integration | Main `d5f5c5d` and G3a driver commit `588785e` share 63 workbench source files. | G3a passed on 1.1.4 with the AxisFlow theme_01 lifecycle backport and on 26.3.0 revision 20261203 with AxisFlow 0.3.1. [Testing](testing.md). |
| Published installer | `v0.1.0-alpha.12`, release/tag commit `99a53bc`; 59 UniStation runtime source files. | Installation, shortcut launch, Line and Wire manual smoke passed on 2 December in the recorded scope. |
| Local installer | `0.1.0-alpha.13`, built on 8 December from an accepted working-tree snapshot; 62 runtime source files. Includes Draft Layer and startup/rollback fixes, predates FIX-002/003. | Installer manual check passed on 8 December in the recorded scope; not a full regression. |

The source package metadata still reads alpha.13; it does not identify every
later working-tree revision. Use the Git commit for working sources and the
build manifest plus checksums for an existing installer. Current main is not
byte-identical to either installer payload. [Alpha.13 notes](release-v0.1.0-alpha.13.md)
and [current checks](testing.md) distinguish those scopes.

## Working source and installer comparison — 17 December 2026

The working checkout uses 63 UniStation runtime source files. Compared with
alpha.12, four runtime files are new and 20 differ. Compared with alpha.13,
one is new and five differ. Both comparisons use the `runtime_source_hashes`
in the corresponding build manifest. Runtime files are counted separately
from AxisFlow, generated metadata, and the other installer payload files.
The installers and source ZIPs match their own recorded SHA-256 values.

The local G4 source candidate and the prepared FreeCAD 26.3 profile have
separate run manifests that identify the exact workbench files and AxisFlow
binary in each profile. G4 later passed on FreeCAD 1.1.4 and 26.3 in the
recorded targeted scope. [Current checks](testing.md#interactive-document-close-on-windows).

The G3a preparation manifest records the SHA-256 of each workbench input.
The SHA-256 of its `runtime_source_hashes` map is
`273baee0225ba05d0448969c14420fe8d3cf21bc46fa0c5368ac79345eaae6cb`
using Python `json.dumps(mapping, sort_keys=True, separators=(',', ':')).encode()`.
This covers the common sources only. Each target has its own generated
metadata and AxisFlow binary.

Installer SHA-256 identities:

- Alpha.12: `134189f242ca70e5b86ce446edd22b829d9e7ba3d83e339bea3c7d33bee78fca`.
- Local alpha.13: `b382a74e461c9f42510b87fcc8f42f153000a5d0f5cb22bacba5ebe000999d73`.

## Earlier published download

Use the [alpha.12 Windows installer](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.12/UniStation-0.1.0-alpha.12-win64-setup.exe).
[Release notes](release-v0.1.0-alpha.12.md) · [Installation](installation.md).

The release provides the existing setup EXE, a complete source ZIP matching the
tag, the original BUILD-MANIFEST.json and SHA256SUMS.txt. Publication does not
rebuild or replace the EXE. Documents inside it remain the build-time snapshot;
the repository and release description record current status.

The per-user wizard offers component selection, FreeCAD detection/version checks,
shortcuts and a parent Mod directory, default `%APPDATA%\FreeCAD\v1-1\Mod`.
FreeCAD is external. Selected AxisFlow includes its unchanged theme_01 binary,
LGPL text and full corresponding source ZIP. The Git repository has no AxisFlow
binary. [Build instructions](../packaging/installer/BUILD.md).

Each released runtime matches its own build manifest; compare it with its own
source snapshot, not with a later main checkout. Only AxisFlow is taken from
the hash-pinned alpha.2 archive when rebuilding. Old versions and tags remain
available unchanged. Addon Manager delivery is not yet provided.

Alpha.11 installer manual acceptance and the accepted Line/Wire feature checks
retain their scopes. Manual alpha.12 installation, shortcut launch, and the
installed Line and Wire checks passed on 2 December.
