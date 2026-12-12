# UniStation 0.1.0-alpha.13 — local Windows candidate

8 December 2026. This candidate is built from the accepted working tree in
`workspaces/audit-alpha12`, branch `work/audit-step1`, based on alpha.12 commit
`99a53bcee12244b24d72ab5dadbbdc1011449481`. Accepted changes are present in the
working tree; that commit alone does not identify this candidate. The build
manifest and bundled source snapshot identify its exact inputs.

## Changes since alpha.12

- Native Draft Layer.Group is the source of layer membership. Own element
  color, style and weight are retained separately from Draft appearance.
- Return from Draft restores UniStation appearance automatically by default.
  Settings can instead ask which appearance to keep. Actual Draft membership
  is preserved. [Layer workflow](layers-draft.md).
- Command startup failures release acquired resources and report their cause.
- Move, Copy and drawing attempt rollback when Undo is disabled.
- Accepted TEST-003/004 test fixes are included in the full source snapshot.

Prior accepted checks cover these working changes: 77/77 and 9/9 unit plus
3/3 Qt (GROK-016), 6/6 rollback, 5/5 startup, 9/9 layer storage unit,
39/39 layer integration, 14/14 recovery and 7/7 Settings/Draft workflow.
These are earlier results, not fresh alpha.13 tests or installer acceptance.

## Package and limits

The installer passed a manual check on 8 December in the recorded scope.
Individual steps and the environment were not listed; a full regression and
every installed-feature scenario are not claimed. This later acceptance does
not alter the original build manifest, EXE or embedded documentation.

Windows x64, FreeCAD 1.1.1–1.1.4, Python 3.11. Recent feature checks used
FreeCAD 1.1.4; complete coverage across the supported range is not established.
FreeCAD is external. All 34 AxisFlow files, including its binary, full sources
and licenses, are reused byte-for-byte from the pinned input archive.
Installer/uninstaller/launcher logic and Windows icons are unchanged.
Both managed components remain selected for removal by default; after the last
component is removed, backup data is automatically sent to the Recycle Bin
without an extra confirmation or backup success message.

No new tests, FreeCAD/GUI, installer/uninstaller or launcher execution were part
of the build operation itself. The later installer check above is separate.
No Authenticode signature. FIX-002 group/RGB handling and FIX-003 two-vertex arc
closure were accepted in later working sources and are not in this EXE.
Printing work remains deferred. Existing known limits remain in
[status](status.md). Alpha.12 remains the published release; alpha.13 has not
been published and website download links are unchanged.

[Installer guide](../packaging/installer/USER-GUIDE.md) ·
[Candidate check](../packaging/installer/USER-CHECK.md).
