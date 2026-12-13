# Current status — 13 December 2026

The FIX-003 baseline is 940a323. Main at d5f5c5d includes the document
task dialog changes. The G3a test driver at 588785e uses the same workbench
sources. The published alpha.12 and local alpha.13 installers predate both fixes.
[Source/installer matrix](distribution.md#source-and-artifact-identities--13-december-2026).

Alpha.12 is the published prerelease, with Line continuation and exact circular
Wire segments, toolbar-width restoration, FreeCAD/Windows icons and updated
uninstall behavior. [Release notes](release-v0.1.0-alpha.12.md).

Line and Wire passed targeted feature checks. The 2 December manual alpha.12 smoke check passed installation, shortcut
launch, Line and Wire in the recorded scope. [Testing](testing.md).

Implemented: drawing and supported whole-object Move/Copy, FCStd layers and
modeless manager, assignment, persistent ByLayer attributes, Global Display /
Global Freeze, Lock in supported UniStation operations, Plot, Change Attributes,
256-color Edit Palette with JSON Load/Save, and direct planar XY PDF output.
Five toolbars, English/Russian UI, shared Draft/AxisFlow snaps and live attributes.

Windows x64 checks G0–G2 covered FreeCAD 1.1.4 and 26.3.0 revision 20261203
with their respective AxisFlow builds. In G3a, seven distinct checks were
accepted on 1.1.4. FreeCAD subsequently crashed after an incoming link was
added during Move. The cause remains open. A traced run reached Copy and crashed after cancellation from the move
callback. All G3a checks on 26.3 remain unverified. See [test results](testing.md).
The historical Circle incident is tracked separately.

Earlier product functionality was
tested in 1.1.1; alpha.12 has not received a complete 1.1.1 regression. Feature
acceptance, static package inspection and installer execution are separate.
[Testing](testing.md).

## Local alpha.13 candidate — 8 December 2026

The 8 December post-audit source snapshot is packaged in a local Windows
candidate. Later FIX-002/003 changes are source-only. [Changes and limits](release-v0.1.0-alpha.13.md) ·
[Draft Layer workflow](layers-draft.md). Prior source checks retain their scope.
The alpha.13 installer passed manual testing on 8 December in the recorded
scope; individual steps and the environment were not listed. Full regression
and every installed-feature scenario are not claimed. This documentation
update did not repeat those runs.
[Acceptance](testing.md).
Alpha.12 remains the published release.

## Working changes after alpha.12

Current working sources use native Draft Layer membership.
UniStation keeps each element’s own appearance separately. On return from Draft,
it restores that appearance automatically by default, with an option to ask
when the two appearances differ. Integration passed 39/39, recovery 14/14 and
the workflow through Settings and Draft 7/7 in FreeCAD 1.1.4. The local checkout
also has accepted fixes for command startup failures, rollback with Undo disabled
and TEST-003/004. [Layer workflow acceptance](testing.md) ·
[Testing status](testing.md).

## Known limits

| Area | Limit |
| --- | --- |
| Layers | Protection outside UniStation, per-view visibility and external layer libraries are deferred. Lock applies to supported operations, not arbitrary FreeCAD tools. |
| PDF | Supported planar XY geometry only; direct vector output respects Plot/Global Freeze. TechDraw integration is deferred. |
| Drawing / transforms | Rectangle/Freeform and Scale/Rotate/Mirror/Array are disabled. Move/Copy require supported preselected whole objects. |
| Circle lifecycle / AF-002 | Historical native access violation during lifecycle checks remains unresolved; ownership was not established. Finish/cancel Circle before switching documents/workbenches as a precaution, not a proven fix. |
| Reset / key-in | Corrected right-click Reset has no separate complete acceptance; earlier coordinate-entry/focus scenarios remain open. AxisFlow is primary point input. |
| Palette / Locate | Earlier Undo/failure/read-only, JSON validation and compound-click observations remain recorded; publication does not establish their resolution. |
| TEST-003/004 | Earlier accepted source fixes: unit results were 77/77 and 9/9, with three targeted Qt scenarios passing. These are historical targeted results, not a fresh full run of main. |
| Installation | Alpha.12 installation, launch from its shortcut, Line and Wire passed a manual check on 2 December. Earlier installer checks retain their recorded scope. Complete regression and forced failure recovery remain open. The EXE is unsigned. Addon Manager delivery remains a future step. |

FIX-002 adds support for eligible objects in ordinary FreeCAD groups, including
objects that also belong to a Draft Layer. The working checkout passed targeted
acceptance. [Acceptance](testing.md).

These changes were merged into the working checkout on 12 December after
the alpha.13 build. Existing installers were not rebuilt or republished.
FIX-003 is implemented in the working sources: a circular arc can close a Wire
with two distinct vertices, while straight closing still needs three.
The 27 Python tests and four distinct targeted Qt scenarios passed across
the initial run and a one-case fixture retest. This is not a full regression
or a new installer. [Check status](testing.md#fix-003-two-vertex-arc-closure).
PDF work is deferred until the drawing workflow needs printing.
Project configuration, external layer libraries, cells, references and saved
views remain planned. [Development workflow](development.md).
The project is currently a workbench; a future FreeCAD fork is possible.
