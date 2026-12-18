# Testing status — accepted working sources

Updated 16 December 2026. Static inspection, automated execution and manual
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
G2, G3 and G4 have recorded results in the sections below. Those results are
not a new run. The probe remains separate from the `axisflow-core` filter;
a repeat requires new GUI agreement and a new run id.

G2 case results were accepted on tested source `f839945`, with a documented
log-review qualification for 26.3. In FreeCAD 1.1.4 the agreed targeted five
cases passed (5/5); the prior 15 successes on `2d33971` were not repeated.
Together these cover 20 distinct case IDs across runs, not a new complete
single-run 20/20. The original failed attempts remain recorded.

FreeCAD 26.3 executed all 20 requested cases successfully (20/20). Both
processes exited with code 0, with no blocked cases, cleanup errors, remaining
documents or active input. All 101/100 installed payload hashes were unchanged.
The selected checks cover the six default commands, Wire arcs/closure, current
compass planes for Circle/Arc with accepted world points retained, Move/Copy,
Undo/Redo, save/reopen and deliberate rollback failures.

The 26.3 launcher retained status `failed`: its broad `Err:` log filter matched
three test-side `DeprecationWarning` messages for `Part.Conic.Center`, advising
`Location` before removal in 27.2. Review found exactly these three messages,
no other errors or tracebacks; all assertions and cleanup had passed. Technical
acceptance of the actual case results is recorded separately, without rewriting
the raw launcher failure or rerunning the successful cases. The deprecated
test reads and warning classification remain harness cleanup work.

Attempt 01 in 1.1.4 had 15 passed, one failed Wire preview case and four blocked.
Attempt 02 confirmed the radio style hit area but stopped on an incorrect
focus assertion in the test. The final targeted attempt accepts the viewport's
exact native `focusProxy()` and passed. Only `wire_center_arc` changed; earlier
successful case bodies and common input helpers were preserved. AxisFlow and
all 63 product runtime files were unchanged. Deferred key-in remained excluded.
No unit, Linux, installer or manual acceptance run was performed in G2.
These are targeted native results, not full regression or complete 26.3 support.

G3a passed its targeted FIX-002 checks on FreeCAD 1.1.4 and 26.3.0
revision 20261203 at driver and workbench baseline 588785e. The 1.1.4
profile used the AxisFlow theme_01 lifecycle backport (cp311, f3929710).
The 26.3 profile used AxisFlow 0.3.1 (cp313, 26bf655a).
The groups and edits runs passed 5/5 and 3/3 on each target, with exit
0, matching module and DLL identities and clean teardown. Each edits
run recorded nine expected relationship refusals reviewed against the
pinned stack and sources. Earlier separate live runs on the same binaries
passed both environment and LateLink checks. Together the results cover
eight distinct checks per target.

The cases cover membership, Move, Copy, locked-layer rules, editing,
relationship refusals and a new incoming dependency during input. Each
group ran in a separate process with its own environment check. The edit
scenario injects Locate candidates into the real controller. Native mouse
hit testing and manual interaction remain outside its scope.

The earlier 1.1.4 runs with the original AxisFlow remain in the test
history. The first edits launcher rejected intentional refusal tracebacks.
Later live runs crashed with 0xC0000374 during Move and, with tracing,
during Copy after cancellation from a move callback. The native cause
remains unknown. The updated binaries passed the recorded G3a scenarios.
G3b passes all 14 recovery checks on 1.1.4 with the same AxisFlow lifecycle
backport. On 26.3.0 revision 20261203 with AxisFlow 0.3.1, the first nine
checks passed, including saving and reopening FCStd and restoring the
stored appearance. The tenth stopped during setup: writing UndoMode=0
left Undo enabled. Four checks were blocked. Both processes exited with
code 0 and clean teardown. The original 26.3 result retains its failed
status. A separate 26.3 run confirmed that Undo stays enabled and passed
the four remaining applicable scenarios: preserving an intervening edit,
skipping an open transaction, preserving a clean Draft document, and
rolling back a failed write with Undo enabled. Across both 26.3 runs,
13 distinct applicable checks passed. The disabled-Undo check and the
disabled-Undo rollback variant were inapplicable on that version.

## Interactive document close on Windows

On 17 December, five G4 scenarios had passed on FreeCAD 1.1.4. The sixth
passed the document and workbench switches and failed during close through
**Save** with an active Line. A targeted repeat with deferred observer
removal closed an already saved tab after the first Line point. It also
verified creation and selection of one new edge in the remaining tab,
resource cleanup, and exit code 0.

The subsequent close-through-Save probe with the same code wrote the changed
label to the FCStd file, then recorded an access violation. On 17 December all
16 methods of `tests/test_task_dialogs.py` passed on system Python 3.11.13,
including the close-save filter test. On 18 December a targeted FreeCAD 1.1.4
run of `active-save` 03 passed: FCStd contained the changed label, B closed,
A accepted one new Line, `Line005.Edge1` was selected, cleanup passed and the
process exited 0. The earlier five scenarios retain their recorded 1.1.4 scope.
On the same day `active-save` 04 repeated that check on the final alpha.14
source commit `376ea7a`: PID 11528, exit 0, saved label in Document.xml,
new `Line003`, selected `Line003.Edge1`, cleanup passed. The first 1.1.4
profile and the 26.3 profile are archived separately in `ustatic`.

The first full G4 attempt on FreeCAD 26.3 passed five scenarios and reproduced
the close-through-Save failure in `lifecycle`; the raw failed attempt is kept.
The close-save filter was then also enabled for 26.3. The repeat passed all six
scenarios with exit code 0 and clean teardown: joined Lines, open and closed
Wires, Circle/Arc compass changes, Move/Copy with Undo/Redo, snapping and
middle-button pan, document/workbench switching and close-through-Save.
`tests/current_scope.json` now covers all product unit classes; the repaired
allowlist passed 107/107 on system Python 3.11.13, including the new version
gate test. Packaging tests passed 24/24 against the release inputs.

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
Alpha.12 remains an earlier published release. Alpha.16's two Windows setups
and their recorded G4 scope are in [distribution](distribution.md). This page
does not turn that record into a new smoke or a full regression. G3b on 26.3
still cannot treat Undo as disabled: writing UndoMode=0 left Undo enabled.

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

## Stabilization verification — 18 December 2026

The stabilization changes were checked after the first review on clean
isolated profiles. Alpha.14 remains unchanged; alpha.15 contains the stabilization changes.

- `axisflow-core` on system Python 3.11.13: **123/123 OK**.
- FreeCAD 1.1.4 hidden GUI, current checkout: `palette_editor` **7/7**,
  `levels_ui` **7/7**, `change_attributes` **14/14**, `layer_recovery` **25/25**.
- FreeCAD 26.3.0 hidden GUI: a targeted Keep RGB scenario passed (ByLayer
  sources, two different visible colors, style/width preserved, save/reopen);
  an adapted `layer_recovery` run passed **19/19 applicable cases**. Two
  legacy cases that require Undo to be actually disabled were omitted from the
  adapted copy, because FreeCAD 26.3 keeps Undo enabled after `UndoMode=0`.
- The runs exercised rollback after a failed second `assign_index`,
  `release_rgb`, `replace_palette`, created settings and weight-table paths,
  Keep RGB, recovery while a foreign dialog/input/transaction is busy, the
  busy limit, stale-plan rejection and question cancellation.
- During the 1.1.4 run, an aborted palette transaction left dynamic color
  properties on the first element while the palette object disappeared.
  Compensation now uses the verified snapshot for both Undo modes and is also
  run after `abortTransaction`. This is covered by the passing palette and
  attribute runs. Audit-remediation coverage also checks name-identity ownership,
  isolated secondary failures and no warning for an empty plan.
- Residual stabilization checks: `layer_recovery` additionally covers
  returning to A after B was only scheduled, detach while a transaction is
  pending, and closing/reusing a document name cancels the old wait (a fresh
  entry is required after the document is reopened). `change_attributes`
  covers a drawing preview with all resolved values absent, then native layer
  -> indexed layer -> native layer while the Line command stays active.
  `palette_editor` covers failure after `replace_palette` already updated a
  managed layer and restored palette, layer view and membership. The unit
  `set_active_level` failure restores existing settings in both Undo modes.
- These are targeted hidden-GUI runs, not a complete regression or an ABI
  guarantee. The profile and command records are under
  `C:/projects/ustatic/test-output/NORMALIZATION-2026-12-18/tmp-test-runs/STABILIZATION-001-gui-*`.

## Installer language correction — 18 December 2026

Alpha.17 fixes NSIS source decoding with `/INPUTCHARSET UTF8` for both target
installers and the native launcher. Packaging tests passed 26/26. On the same
day the user visually confirmed that Russian installer text displays correctly
after the correction; the previously observed mojibake in the 26.3 wizard is
closed. The published alpha.17 assets were not modified by this documentation
follow-up.
