# Testing status — accepted working sources

Updated 13 December 2026. Static inspection, automated execution and manual
acceptance are recorded separately.

## Dual-runtime native probes

G0 passed on source commit `d5f5c5d`, first with FreeCAD 1.1.4 / Python 3.11.14 /
Qt 6.8.3, then FreeCAD 26.3.0 / Python 3.13.18 / Qt 6.11.3. Both isolated
processes exited with code 0. Module discovery, Draft to UniStation activation,
profile paths and eight pinned native DLLs per target were checked. This was
a loading gate; geometry, Task Dialog lifecycle and user input were not tested.
AxisFlow binaries and project sources were unchanged.

[`tests/task_dialog_lifecycle.FCMacro`](../tests/task_dialog_lifecycle.FCMacro)
passed its four explicit G1 cases on each target, first FreeCAD 1.1.4, then
26.3.0, using source commit `f5caef8` and fresh isolated profiles. Both processes
exited with code 0; blocked cases and cleanup errors were empty. The cases cover
Line lifecycle, standalone Locate, Change Attributes and delayed cancellation
after owner replacement, with real documents, native task content and QWidget
pointers. Foreign tasks and the new owner survived stale teardown; repeated
command starts and document deletion completed cleanly. All 101/100 installed
payload files retained their hashes. No unit run, QtTest or OS input was added.

The legacy delayed-cancel path had already closed the old global form before
the queued cancellation; in 26.3 both document forms still existed. Both paths
preserved the new owner. These results cover the four named lifecycle cases,
not drawing geometry, gestures, Undo/Redo, full ABI, manual acceptance or full
regression. Internal native callback/observer lists were not enumerated.
G2 and later batches have not run. The probe remains separate from the
`axisflow-core` filter; a repeat requires new GUI agreement and a new run id.

G2 was run on source commit `2d33971` in FreeCAD 1.1.4: 15 cases passed,
`wire_center_arc` failed and four following cases were blocked. FreeCAD 26.3
was not started. The process exited with code 0, but the suite failed; cleanup
reported no errors, documents or active input. The failure occurred while
unpacking absent Wire preview guides. The recorded diagnostics did not capture
the Arc radio state, so a missed mode click and an undelivered viewport move
cannot yet be distinguished. The original failed result remains unchanged.

The named Wire case now targets the radio style's click area, asserts checked
state and session mode, establishes viewport focus and records these states.
Its radio click was exercised by the targeted retry below. The gate permits a pinned subset of
the original 20 G2 names for a targeted retry; it cannot select other cases.
The targeted retry on source `52df7bd` stopped in its first case: the radio
click worked, but the test wrongly rejected focus on `Gui::View3DInventorViewer`
instead of the OpenGL child. No preview move had been sent at that assertion.
The other four cases were blocked; 26.3 was not started. The process exited
with code 0 and clean cleanup. The earlier 15 successes were not repeated.

The local focus check now accepts the exact native identity of the viewport's
`focusProxy()` and records both pointers. This further test repair has not run.
The proposed continuation remains the failed case plus four blocked cases in
1.1.4, then, only on success, the full original 20 in 26.3. The 15 successful
1.1.4 case bodies and common input helpers are unchanged and will not be repeated.

The 20-case subset covers the six default commands, Wire arcs and closure,
tilted/live compass planes, Move/Copy, Undo/Redo, save/reopen and deliberate
rollback failures. The gated mode of `tests/qt_input.FCMacro` uses
the installed isolated Mod, with `tests/runtime_gate.py` checking process,
profile, payload and native DLL identity. It stops on the first failed case
and preserves primary errors and cleanup failures. Geometry assertions count
Part features separately from document metadata; rollback checks retain the
pre-existing object inventory. Circle/Arc plane cases also change the live
compass after point acceptance. Deferred key-in cases remain excluded.
Fresh profiles and new explicit GUI/input-readiness agreement are required.
No unit tests were run in this stage. G2 is not accepted as a completed suite.

## Document Task Dialog guards

The first 13 tests in `tests/test_task_dialogs.py` passed with system Python
3.11.13. After fixing delayed Change Attributes cancellation, a separately
agreed two-test repeat passed, including the new owner-replacement case.
Fourteen distinct tests were covered across the two runs.
They use App/Gui/widget doubles and the actual teardown function bodies from
geometry input, Locate and Change Attributes. Both API families, document
switching/deletion/name reuse, foreign forms and idempotent cleanup are covered.
FreeCAD, Qt and AxisFlow are not imported, and no GUI is started. These results
do not establish native lifecycle or FreeCAD 26.3 runtime compatibility.

## FIX-003: two-vertex arc closure

The working-source fix permits a line and a closing circular arc with two
distinct vertices. The straight-close requirement remains three vertices.

On 12 December, all 27 tests in `tests/test_wire.py` passed with Python 3.11.13.
The first FreeCAD 1.1.4 / Python 3.11.14 / Qt 6.8.3 run passed three of four
selected scenarios: `wire_closed_button`, `wire_center_arc` and
`wire_insufficient_points`. The extended arc check passed the two-edge closed
Part.Wire, exact radius/length, preview, compass-mode restoration and Undo/Redo.

`wire_closed_first_point_world` initially stopped at its old all-document
object count. Its fixture was corrected to require exactly one geometry object,
valid closed geometry and three edges, separately from document metadata.
The agreed one-case retry passed (1/1). It confirmed one Wire plus the four
support objects UstnColorPalette, UstnLineWeightTable, Layer and LayerContainer.
All four distinct selected scenarios therefore passed across the initial run
and this targeted retry; the first four-case run remains recorded as 3/4.

Production and Python test files did not change after the successful 27-test
run, and the other three Qt functions did not change before the retry.
These are targeted automated checks, not a complete regression or a new
manual acceptance. Prior results below retain their original scope; existing
installers do not contain this source change.

## Local alpha.13 candidate — 8 December 2026

The 8 December post-audit source snapshot was packaged in a local Windows
candidate; subsequent FIX-002/003 source changes are separate. [Changes and limits](release-v0.1.0-alpha.13.md) ·
[Draft Layer workflow](layers-draft.md). Prior source checks retain their scope.
The alpha.13 installer passed manual testing on 8 December in the recorded
scope; individual steps and the environment were not listed. Full regression
and every installed-feature scenario are not claimed. This documentation
update did not repeat those runs.
[Acceptance](#local-checkout-after-alpha12).
Alpha.12 remains the published release.

## Prior targeted feature checks, 25 November 2026

| Change | Python 3.12.10 | FreeCAD 1.1.4 Qt | Result |
| --- | --- | --- | --- |
| Line continuation | 22/22 | 2/2 on retest | Endpoint anchors the next segment, compass and preview; checkbox controls completion. |
| Wire circular segments | 14/14 | 1/1 | Both preview stages, polar mode/restoration, Arc → Line reset and exact circular geometry. |

The Qt environment used FreeCAD 1.1.4, Python 3.11.14 and Qt 6.8.3 in separate
profiles. The first Line Qt run failed assertions counting document metadata;
the successful retest corrected that count. Both changes also passed manual
checks in the recorded scope. These checks cover working sources included in
alpha.12, not every release scenario.

## Installer

Alpha.12 setup and launcher compiled with NSIS 3.12, without warnings. Static
inspection covers 127 payload files, 59 current UniStation source files,
34 unchanged AxisFlow files, both asInvoker manifests and 14 icon frames per EXE.
Reading the executable as an archive/PE does not execute setup or uninstall.

The alpha.11 installer passed manual testing on 24 November in the recorded
scope. The 2 December manual alpha.12 smoke check passed
covering installation, shortcut launch, and the installed Line and Wire commands.
No full regression, /S coverage, forced cleanup/recovery or all DPI/icon variants
are claimed. [Scenario](../packaging/installer/USER-CHECK.md).

## Local checkout after alpha.12

- TEST-003/004 passed 77/77 axisflow-core, 9/9 CircleResultTests and 3/3 targeted
  Qt scenarios. [Review](#local-checkout-after-alpha12).
- With Undo disabled, rollback passed 6/6 Qt scenarios. Command startup failure
  handling passed 5/5. [Rollback](#local-checkout-after-alpha12) ·
  [Startup failures](#local-checkout-after-alpha12).
- Draft Layer integration passed 39/39, appearance recovery 14/14, and the agreed
  Settings/FCStd workflow 7/7 in FreeCAD 1.1.4. [Workflow acceptance](#local-checkout-after-alpha12).

- FIX-002 passed eight distinct macro scenarios across targeted runs and
  one separate Qt rejection scenario. The earlier combined-run crash
  was not reproduced in the isolated dependency scenario. [Acceptance](#local-checkout-after-alpha12).

## Earlier results and limits

Earlier revisions operated in FreeCAD 1.1.1 and 1.1.3; recent feature checks
used 1.1.4. A complete alpha.12 run across 1.1.1–1.1.4 is not established.
The alpha.4 allowlisted unit run had 58/67 passing, 5 failures and 4 errors in
legacy Circle/Arc tests. It is a historical result, not a fresh alpha.12 run.
[Historical report](alpha4-unit-result.json). The recorded Circle lifecycle,
Reset, Palette/Locate and key-in limitations remain open.
[Status](status.md).

Further automated checks require explicit approval for a concrete set and
declaration of whether FreeCAD/GUI will run. A completed earlier acceptance
does not authorize a new run.

The initial 12 December FIX-002 source merge used static syntax and content
checks only; its earlier accepted runtime results retain their scope.
The separate FIX-003 runs on that date are listed at the top of this page.
Documentation/storage maintenance does not repeat either set of product tests.
