# Current status — 18 December 2026

The alpha.15 Windows prerelease contains the accepted FIX-002/003 work, native
Draft layers, task-dialog ownership changes, the G4 document-close fixes and
the stabilized attribute/palette/Draft recovery changes.
Two installers are built from the same sources for FreeCAD 1.1.1–1.1.4 and
26.3.0 revision 20261203; their AxisFlow builds and installation identities are
separate. Previous alpha.12 and local alpha.13 artifacts are unchanged.
[Source/installer matrix](distribution.md).

Alpha.15 is the published prerelease. It includes Line continuation, exact
circular Wire segments, toolbar-width restoration, FreeCAD/Windows icons and
updated uninstall behavior.

Line and Wire passed targeted feature checks. The 2 December manual alpha.12 smoke check passed installation, shortcut
launch, Line and Wire in the recorded scope. [Testing](testing.md).

Implemented: drawing and supported whole-object Move/Copy, FCStd layers and
modeless manager, assignment, persistent ByLayer attributes, Global Display /
Global Freeze, Lock in supported UniStation operations, Plot, Change Attributes,
256-color Edit Palette with JSON Load/Save, and direct planar XY PDF output.
Five toolbars, English/Russian UI, shared Draft/AxisFlow snaps and live attributes.

Windows x64 checks G0–G2 covered FreeCAD 1.1.4 and 26.3.0 revision 20261203.
G3a passed on both versions with the AxisFlow theme_01 lifecycle backport
and AxisFlow 0.3.1 respectively. This includes groups, edits and the earlier
accepted live runs on those binaries. The cause of the earlier 1.1.4 crash
with the original AxisFlow remains open. See [test results](testing.md).

The historical Circle incident is tracked separately.

Windows G4 passed its six real-input scenarios on FreeCAD 1.1.4 and on 26.3.0.
On 26.3 the first attempt reproduced Access violation after Save with an active
Line; the close-save filter was then enabled for 26.3 and the targeted repeat
passed with exit code 0 and clean teardown. The original failed attempt is kept.
[G4 test status](testing.md#interactive-document-close-on-windows).

Earlier product functionality was
tested in 1.1.1; alpha.12 has not received a complete 1.1.1 regression. Feature
acceptance, static package inspection and installer execution are separate.
[Testing](testing.md).

## Earlier local alpha.13 candidate — 8 December 2026

The 8 December post-audit source snapshot is packaged in a local Windows
candidate. Later FIX-002/003 changes are source-only. [Changes and limits](release-v0.1.0-alpha.13.md) ·
[Draft Layer workflow](layers-draft.md). Prior source checks retain their scope.
The alpha.13 installer passed manual testing on 8 December in the recorded
scope; individual steps and the environment were not listed. Full regression
and every installed-feature scenario are not claimed. This documentation
update did not repeat those runs.
[Acceptance](testing.md).
Alpha.12 remained the published release before alpha.14.

## Working changes after alpha.12

The alpha.14 sources use native Draft Layer membership.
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
| Installation | Alpha.15 has separate Windows installers for 1.1 and 26.3 with target-specific pins; installation, coexistence and rollback limits are recorded in the release notes. The EXEs are unsigned. Addon Manager delivery remains a future step. |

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
