# Changes

## v0.1.0-alpha.17 — Windows prerelease, 2026-12-18

- Fix installer language rendering: NSIS now reads the UTF-8 scripts and
  included `.nsh` files with `/INPUTCHARSET UTF8`. Previously custom Russian
  `LangString` values were decoded as the system ANSI code page (visible as
  mojibake), while built-in MUI translations stayed correct.
- The same fix applies to both target installers and to the native launcher
  compiler invocation. No user data, installer identities or AxisFlow pins
  changed.
- Verification: packaging tests 26/26; both alpha.17 installers are rebuilt
  from a clean commit; installer smoke and payload comparison are recorded in
  the release notes and docs.
- On 18 December 2026 the user visually confirmed that the corrected Russian
  installer text displays normally; the alpha.17 language defect is closed.

## v0.1.0-alpha.16 — Windows prerelease, 2026-12-18

- Ownership-safe rollback: snapshots and created-object lists retain verified
  object identities; restoration and cleanup skip a different object that
  reused a name. Each object and cleanup step is isolated so a secondary
  failure does not stop remaining safe restoration.
- Recovery skips the warning when the recovered plan is already empty, while
  retaining the automatic-write prohibition for a non-empty plan without a
  trusted pre-busy snapshot.
- Palette rollback tests now compare the first object's color state directly
  and record every named case; tests record requested and effective UndoMode.
- Builder provenance distinguishes a dirty preview from a clean commit, verifies
  the trusted `makensis.exe` SHA-256 before launching it, and refuses to build
  when the bundled installation guide does not name the release version.
- Verification for this cut: axisflow-core 123/123; FreeCAD 1.1.4 hidden GUI
  palette_editor 7/7, levels_ui 7/7, change_attributes 14/14,
  layer_recovery 25/25. FreeCAD 26.3 targeted Keep RGB and 19 legacy applicable
  recovery cases passed; newer fast document-switch case remains unconfirmed.

## v0.1.0-alpha.15 — Windows prerelease, 2026-12-18

- Stabilize attribute and palette writes: verified snapshots now cover both
  Undo modes; compensation runs after an aborted transaction because FreeCAD
  1.1.4 can leave dynamic color properties behind. Active level, style, weight,
  palette replacement and managed layer restoration are covered by targeted
  tests in both Undo modes where applicable.
- Keep RGB preserves the visible color through membership changes; native and
  indexed attributes are resolved independently for preview and creation.
- Draft appearance recovery waits for foreign dialogs/input/transactions with
  a bounded timer, rejects stale plans, and never auto-writes after an
  unreadable transaction. Closing/reusing a document or detaching the
  controller cancels the wait; returning to an earlier document is a fresh
  entry.
- Verification: axisflow-core 119/119; FreeCAD 1.1.4 hidden GUI
  palette_editor 6/6, levels_ui 7/7, change_attributes 14/14,
  layer_recovery 24/24. FreeCAD 26.3 targeted Keep RGB passed and adapted
  layer_recovery passed 19/19 applicable cases (two legacy Undo-off cases
  are not applicable there). These are targeted checks, not full regression.

## v0.1.0-alpha.14 — Windows prerelease, 2026-12-18

- Publish two Windows x64 installers from the same sources: FreeCAD 1.1.1–1.1.4
  (Python 3.11) and FreeCAD 26.3.0 revision 20261203 (Python 3.13). Each uses
  its own pinned AxisFlow build, registry keys, shortcuts and uninstall entry.
- Fix closing a modified document through Save while a geometry command is
  active: the command is ended before FreeCAD saves/closes, including 26.3.
- Include the G4 document-observer and task-dialog lifecycle fixes, FIX-002/003
  and the corrected unit-test catalog.
- Targeted checks: G4 six real-input scenarios on 1.1.4 and 26.3.0; 107/107
  axisflow-core unit tests; 24/24 packaging checks. These are targeted results,
  not a complete regression or a guarantee for untested ABI combinations.

## Working changes after alpha.13 — 2026-12-12

- Allow a Wire with two distinct vertices to close with a circular arc. Keep
  the three-vertex requirement for a straight closing segment. Targeted checks
  passed: 27 Python tests and four distinct Qt scenarios across the initial
  run and a one-case fixture retest. Existing installers are unchanged.
- Accept supported elements in ordinary and nested groups for Move/Copy and
  attribute/layer operations, retaining spatial-container and dependency guards.
- Display a native Draft layer RGB color in Change Attributes when no palette
  index is assigned. Keep copies of individual elements outside ordinary groups.
- Merge the accepted FIX-002 macros and update the rejection fixture to App::Part.
- Existing alpha.13 and published alpha.12 installers are unchanged.

## v0.1.0-alpha.13 — local candidate, 2026-12-08

- Use native Draft Layer membership, preserve own appearance separately and
  restore it on return from Draft automatically or after asking in Settings.
- Clean up acquired resources after command startup failures; attempt operation
  rollback with Undo disabled.
- Package the accepted work/audit-step1 working sources and updated guides.
  Retain all 34 AxisFlow files and installer/launcher behavior unchanged.
- Existing targeted checks retain their scope; no new tests or installer/GUI
  execution are part of this build. Alpha.13 is not published.

## v0.1.0-alpha.12 — 2026-11-25

- Line continuation with AxisFlow origin transfer; mixed Line/Arc Wire geometry.
- Floating toolbar width restored with an unavailable saved monitor.
- Approved FreeCAD and Windows icons; setup download badge from 32 px.
- Stop uninstall before AxisFlow on UniStation failure; default full removal
  automatically sends backup data to the Recycle Bin.
- Publish the unchanged alpha.12 EXE; prior feature checks passed, new package
  installation smoke remains pending. No new tests/GUI during publication.


## v0.1.0-alpha.6 — 2026-11-20

- Detect and validate FreeCAD, allow manual executable selection, and show the
  current Windows account. Supported package range: 1.1.1–1.1.4, x64 / Python 3.11.
- Desktop/Start menu shortcuts start the configured FreeCAD with UniStation active.
- Fix the uninstaller's original-directory lookup; preserve ownership checks.
- Manual installation/launch and the uninstall retest passed in the reported
  scope. No new automated run, full regression or forced rollback acceptance.
- Product runtime and all AxisFlow files unchanged from alpha.4. Alpha.5 was a
  local candidate; old public release assets/tags are retained.

## v0.1.0-alpha.4 — 2026-11-20

- Packaged current UniStation sources: FCStd layers, ByLayer, modeless manager,
  visibility/freeze/Lock/Plot, Change Attributes, Edit Palette Load/Save and PDF.
- Five toolbars and current Russian/English catalogs.
- Build now takes UniStation from the checkout; AxisFlow remains hash-pinned
  and byte-identical to the accepted earlier package, with full sources/licenses.
- Unit run: 58/67 passed, 5 failures and 4 errors in legacy Circle/Arc tests.
- Installer/uninstaller execution and failure recovery remain unvalidated.


## Documentation refresh — 2026-11-09

- Refreshed current status, installer/source installation, dependencies and author voice.
- Publication confirmed; installer runtime validation remains pending.
- Versioned EXE/ZIP/tag snapshots, runtime code and licenses are unchanged.

## v0.1.0-alpha.3 Windows installer prerelease — 2026-11-09

- Added a per-user RU/EN wizard: UniStation/AxisFlow selection, documentation,
  Start menu links, custom parent Mod directory and uninstall component selection.
- Default Mod directory: `%APPDATA%\FreeCAD\v1-1\Mod`. FreeCAD stays external.
- Retained same-volume backups, ownership checks and restoration; no recursive
  deletion of the shared Mod tree or changes to FreeCAD configuration.
- Product runtime/AxisFlow unchanged; no GUI or automated behavioral runs.
- Setup published as the recommended download by explicit user instruction;
  installer/uninstaller GUI acceptance remains pending. Alpha.2 assets unchanged.

This log describes the prototype's source state; these dates are not release
tags or evidence of a new installation test.

## v0.1.0-alpha.2 prerelease — 2026-11-09

- Tested with FreeCAD 1.1.1; this does not establish a full regression or
  certify every Python/Qt/OS combination.
- Published packaging metadata, launcher and documentation, plus the original
  alpha.2 ZIP assets and SHA256SUMS. Archive bytes remain from build commit
  25fca51; embedded pending text is the pre-check build state.
- Updated public download/install guidance and release notes. Product runtime,
  AxisFlow, licenses and known limitations are unchanged. No automated runs.

## 0.1.0-alpha.2 minimum-version candidate — 2026-11-09

- Admitted FreeCAD 1.1.1 as an experimental test minimum; maximum remains 1.1.4.
- Compared pinned source tags: 23 reviewed API implementation files identical;
  checked custom profile/launcher support and Python 3.11 syntax.
- Added official 1.1.1 download identity and a separate-profile user check.
- Product runtime and AxisFlow unchanged; official 1.1.1 binary ABI/load and
  installation were pending at candidate build time. The subsequent product
  check succeeded; it does not validate the later installer. No automated runs.
- Alpha.1 archives retained unchanged; no GitHub Release published.

## 0.1.0-alpha.1 installation candidate — 2026-11-09

- Added workbench metadata, explicit target ABI and deterministic ZIP builder.
- Added separate-profile Windows launcher and manual installation check.
- Associated accepted AxisFlow theme_01 with public source snapshot
  7daa0ffd776eac559ed7468bec43911ec159adbb through build manifests.
- Prepared local candidate archives with LGPL text and complete AxisFlow sources.
- Runtime unchanged; no new binary build or GUI/automated behavioral runs.
- User installation acceptance and GitHub Release remain pending.

## Initial publication preparation — 2026-11-09

- Prepared the source snapshot and public English/Russian documentation.
- Selected GNU GPL version 3 (`GPL-3.0-only`) for UniStation.
- Preserved product files and selected test/tool sources without behavior changes.
- No new FreeCAD, GUI, unit, smoke, Qt or simulated-input runs.

## Product state — 2026-11-06

- Shared Draft/AxisFlow snapping toolbar with a master control and 14 Draft modes.
- Preview color, line style and screen width follow active drawing attributes;
  attributes can change during Line/Wire/Circle/Arc without losing points.
- A separate modeless coordinate window for Line/Wire/Circle.
- Operation-result selection preference, disabled by default.
- Circle/Arc read the live AxisFlow compass plane. Arc keeps accepted world points.
- Command-owned Reset event with step rewind and exit on a consecutive Reset;
  right-click delivery was corrected in code and awaits separate user confirmation.
- Disabled Rectangle and Freeform Shape buttons and a future layer selector.

## Earlier prototype work

- Line/Wire/Circle/Arc and conservative whole-object Move/Copy.
- Indexed document palette, active color/style/weight and persistent toolbar layout.
- English/Russian translations and theme-aware AxisFlow integration.

## По-русски

9 ноября подготовлены исходный снимок и публичные документы, выбрана GPL-3.0-only.
Поведение продукта не менялось, новых тестовых прогонов не было.
Состояние на 6 ноября включает живые атрибуты, отдельное окно координат,
привязки и актуальную плоскость компаса. Подробные границы завершённых
проверок и ожидающие подтверждения изменения — в [статусе](docs/status.md).
