# Current status — 18 December 2026

Alpha.17 is the published Windows prerelease. It contains the accepted
FIX-002/003 work, native Draft layers, task-dialog ownership changes, G4
document-close fixes, and the stabilized attribute/palette/Draft appearance
recovery changes. [Download and artifact identities](distribution.md) ·
[Installer guide](installation.md).

## What is included

- Drawing and supported whole-object Move/Copy, FCStd layers and the modeless
  layer manager, assignment, persistent ByLayer attributes, Global Display /
  Global Freeze, Lock in supported UniStation operations, Plot, Change
  Attributes, 256-color Edit Palette with JSON Load/Save, and direct planar XY
  PDF output.
- Five toolbars, English/Russian UI, shared Draft/AxisFlow snapping and live
  attributes. Line and Wire include continuation, exact circular Wire segments
  and two-vertex line-and-arc closure; straight closure still needs three
  vertices.
- Stabilized writes for active color/style/weight/level, palette assignment,
  RGB release and palette replacement. Snapshots cover both Undo modes and
  compensation also runs after an aborted transaction.
- Native and indexed attributes are resolved independently for display,
  preview and created elements. Keep RGB preserves the visible color through
  membership changes.
- Draft appearance recovery waits for foreign dialogs, input or transactions
  with a bounded timer, rejects stale plans and does not auto-write after an
  unreadable transaction. It handles document switching, closing/reusing a
  name, detach and returning to an earlier document as fresh entries.

## Published targets

Two installers are built from the same sources for:

- FreeCAD 1.1.1–1.1.4 / Python 3.11, with AxisFlow 0.2.1 `theme_01` lifecycle
  backport (module SHA-256 `f3929710ea803adda740acb99e5b29a7705fd020f8898d937497751f955d335b`);
- FreeCAD 26.3.0 revision 20261203 / Python 3.13, with AxisFlow 0.3.1
  (module SHA-256 `26bf655af0c58fc9769f9557d60f136e6aef95add9ea7c31af85b009bb0526e8`).

The targets have separate registry keys, uninstall entries, shortcuts and
profiles. Alpha.14, alpha.12 and earlier artifacts remain unchanged.

## Verification summary

- `axisflow-core`: 123/123 on system Python 3.11.13.
- FreeCAD 1.1.4 hidden GUI: `palette_editor` 7/7, `levels_ui` 7/7,
  `change_attributes` 14/14, `layer_recovery` 25/25.
- FreeCAD 26.3.0 hidden GUI: targeted Keep RGB passed; adapted
  `layer_recovery` passed the 19 legacy applicable cases. Two legacy cases
  requiring actually disabled Undo are not applicable there; the newer
  fast A→B→A hidden-document switch did not reproduce on 26.3 and remains
  unconfirmed.
- Earlier G0–G4 checks retain their recorded scope. G4 passed six real-input
  scenarios on both targets. The cause of the earlier 1.1.4 crash with the
  original AxisFlow remains open.
- Alpha.17 installer smoke upgraded the local 1.1 alpha.16 install, then
  installed 26.3 beside it in an isolated Mod and removed only 26.3; the 1.1
  state, shortcut, uninstall entry and files stayed intact.
- On 18 December 2026 the user visually confirmed that the Russian text in the
  alpha.17 installer renders correctly; the installer-language defect is closed.
- These are targeted checks, not a complete regression across every FreeCAD
  release or arbitrary ABI combination. [Testing](testing.md) records commands,
  counters and the original failures.

## Known limits and deferred work

| Area | Limit |
| --- | --- |
| Installation | EXEs are unsigned. Installed-shortcut GUI launch, launching both installed targets together, forced-failure recovery and Addon Manager delivery were not rerun for alpha.15. |
| Circle | The contract for the second point is undecided: current tests use it as radius only, while an on-circle interpretation requires an explicit plane/tolerance decision. Arc is separate. |
| Circle lifecycle / AF-002 | Historical native access violation remains unresolved; ownership was not established. Finish/cancel Circle before switching documents/workbenches as a precaution, not a proven fix. |
| Key-in / Reset / Locate | Key-in stays deferred (Line/Wire continuation and a separate coordinate window need a defined contract). Earlier coordinate-entry/focus and Locate observations remain open; AxisFlow is the primary point input. |
| Palette / layers | Protection outside UniStation, per-view visibility, external layer libraries and JSON import strictness remain future work. Lock applies to supported UniStation operations, not arbitrary FreeCAD tools. |
| PDF / print | Direct planar XY PDF only; TechDraw, layouts and general printing remain deferred. |
| Drawing / transforms | Rectangle/Freeform and Scale/Rotate/Mirror/Array are disabled. Move/Copy require preselected supported whole objects. |

The historical Circle incident is tracked separately. Project configuration,
external layer libraries, cells, references and saved views remain planned.
The project is currently a FreeCAD workbench; a future FreeCAD fork is possible.
[Development workflow](development.md).
