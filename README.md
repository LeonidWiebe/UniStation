# UniStation

## Windows prerelease alpha.17 — 18 December 2026

Two Windows x64 installers are published: one for FreeCAD 1.1.1–1.1.4 and one
for FreeCAD 26.3.0 revision 20261203. They share the same UniStation sources
and use separately pinned AxisFlow builds. The alpha.17 sources include native
Draft layers, FIX-002/003, the G4 document-close fixes, atomic attribute/
palette write recovery and the stabilized Draft appearance recovery. Earlier alpha.12 and local alpha.13 installers remain unchanged.

**[Download alpha.17 for FreeCAD 1.1.1–1.1.4](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.17/UniStation-0.1.0-alpha.17-win64-fc1.1-setup.exe)** ·
**[Download alpha.17 for FreeCAD 26.3.0](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.17/UniStation-0.1.0-alpha.17-win64-fc26.3-setup.exe)** ·
[Release notes](https://github.com/LeonidWiebe/UniStation/releases/tag/v0.1.0-alpha.17).

G4 passed all six real-input scenarios on Windows for FreeCAD 1.1.4 and
26.3.0 in the recorded targeted scope. The audit-remediation allowlist passed 123/123, packaging passed 24/24, and
the updated hidden-GUI stabilization suites passed on 1.1.4 (palette_editor
7/7, levels_ui 7/7, change_attributes 14/14, layer_recovery 25/25); 26.3
legacy applicable cases passed. These are targeted results, not a claim of
complete regression across every FreeCAD build or arbitrary ABI combination.
The user visually confirmed that the corrected alpha.17 installer text displays
normally. [Testing](docs/testing.md).

[Working source and installer identities](docs/distribution.md).

[Русский](README.ru.md) · [Website](https://ustation.ru/en/)

I am building UniStation for my own work with the help of AI tools and sharing
it with anyone interested. It is an experimental FreeCAD workbench for people
used to MicroStation and AutoCAD. AxisFlow provides AccuDraw-like precision input.

Select UniStation/AxisFlow, FreeCAD, documentation/shortcuts and the parent Mod
directory. FreeCAD is installed separately. The default Mod directory is
`%APPDATA%\FreeCAD\v1-1\Mod` for 1.1 and `%APPDATA%\FreeCAD\v26-3\Mod` for 26.3.
The shortcut opens FreeCAD with the workbench active. [Installer guide](docs/installer.md).

## Available

- Drawing and supported whole-object editing with AxisFlow and shared Draft snaps.
- Line continuation, enabled by default: each endpoint anchors the next segment.
- Wire with straight and exact circular arc segments in one object.
- FCStd layers, modeless manager, assignment, Global Display/Freeze, supported
  Lock behavior, Plot, persistent ByLayer attributes and Change Attributes.
- Edit Palette with 256 indexed colors and JSON Load/Save; direct planar XY PDF.
- Five toolbars, English/Russian UI, coordinate input and live drawing attributes.
- Updated FreeCAD/Windows icons and floating-toolbar width restoration.

[Usage](docs/usage.md) · [Status and limits](docs/status.md).
Rectangle/Freeform and Scale/Rotate/Mirror/Array remain disabled. Move/Copy need
preselected supported whole objects. Per-view layers, protection outside
UniStation, external layer libraries and TechDraw are deferred.

## Compatibility and checks

Windows x64. The 1.1 installer targets FreeCAD 1.1.1–1.1.4 / Python 3.11; the
26.3 installer targets FreeCAD 26.3.0 revision 20261203 / Python 3.13. Focused
Windows checks used 1.1.4 with the lifecycle-backport AxisFlow and 26.3.0 with
AxisFlow 0.3.1. Complete coverage of every point release and arbitrary ABI
combinations is not established.

Line continuation passed 22/22 targeted Python tests and 2/2 Qt scenarios;
Wire arcs passed 14/14 and 1/1. Both manual feature checks passed in their scope.
The alpha.11 installer passed its manual check; alpha.12 installation, shortcut
launch, Line and Wire passed the user's check on 2 December 2026. No fresh tests or GUI
runs were performed for publication. EXE is unsigned. [Testing](docs/testing.md).

Full removal now selects both managed components and automatically sends backup
data to the Recycle Bin after removing the last component. Cleanup errors show
the remaining path. [Removal details](docs/installer.md#upgrade-and-removal).

## Plans and source

Local project configuration/search paths, external layer libraries, cell/shared
cell libraries, references management and saved views. Current delivery is a
workbench; a future FreeCAD fork is possible.

[Build](packaging/installer/BUILD.md) · [Changes](CHANGELOG.md) ·
[Contributing](CONTRIBUTING.md). AxisFlow and old releases remain unchanged.
UniStation: **GPL-3.0-only**. AxisFlow: **LGPL-2.1-or-later**.
[LICENSE](LICENSE) · [Notices](THIRD_PARTY_NOTICES.md).

[Development and source history](docs/development.md).
