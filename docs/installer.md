# Windows installer

Alpha.17 has two Windows setups. They are separate deliveries. Identities and
checksums are in [distribution](distribution.md). This page does not repeat
those runs.

| Setup | FreeCAD check | AxisFlow pin | Shortcut | Registry |
| --- | --- | --- | --- | --- |
| FreeCAD 1.1 | Version string 1.1.1–1.1.4, x64, python311.dll. Metadata may compare through 1.1.5; that bound is not an extra supported release. | 0.2.1 theme_01-lifecycle, cp311, module f3929710ea803adda740acb99e5b29a7705fd020f8898d937497751f955d335b | UniStation - FreeCAD | HKCU\Software\UniStation\Setup |
| FreeCAD 26.3 | Version 26.3.0. The startup macro then checks revision 20261203 from `App.Version()[3]` and source commit bdfd04f951df2520c80ef7229a83e37b1d89d4a2 from `App.Version()[7]` before import. | 0.3.1, cp313, module 26bf655af0c58fc9769f9557d60f136e6aef95add9ea7c31af85b009bb0526e8 | UniStation - FreeCAD 26.3 | HKCU\Software\UniStation\Targets\FC26.3\Setup |

The setup probe uses `FreeCADCmd.exe --version` for the version string, x64
and the named Python DLL. That probe does not prove the FreeCAD source commit.
The 1.1 startup macro does not check a revision or commit, because that
target's pins for them are empty. The 26.3 macro does, and it runs before
AxisFlow or UniStation is imported. A config field that names an NSIS archive
hash is not a check that the launched compiler file matches that hash.

Close FreeCAD and run the setup that matches the installed FreeCAD, under the
Windows account used for CAD work. Confirm the detected FreeCAD.exe or browse
to it. FreeCAD is not bundled or downloaded automatically.

Choose UniStation, AxisFlow and optional documentation/shortcuts. Select the
**parent Mod directory**. The 1.1 default is `%APPDATA%\FreeCAD\v1-1\Mod`.
The 26.3 default follows that target's profile `v26-3`. Both main components
are selected by default. UniStation alone requires a compatible AxisFlow
already in that Mod. The shortcut opens the configured FreeCAD with the
workbench active. The launcher sets the data directory for its child process,
without resetting the account's preferences.

Alpha.13 was a local candidate. Its installer passed a manual check on
8 December 2026 in the recorded scope; the steps were not listed. Alpha.12
remains an earlier published release:
[setup](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.12/UniStation-0.1.0-alpha.12-win64-setup.exe).
[Candidate notes](release-v0.1.0-alpha.13.md) · [Check](../packaging/installer/USER-CHECK.md).

## Upgrade and removal

Close FreeCAD before upgrading in the same Mod. Existing selected components
are retained in installer transactions. To change Mod, first remove the managed
components from the old location. Unchecking a setup component skips it rather
than uninstalling it.

Use Windows Apps or the uninstall shortcut. Both managed components are selected
by default. A UniStation removal error stops processing before AxisFlow.
Partial removal retains service state. After the last component is removed,
`.UniStation-Installer` is moved out of Mod and sent to the Recycle Bin
automatically, including with /S; there is no extra confirmation or success
message. Cleanup errors identify the remaining path. A failed move leaves
the service folder in Mod. Drawings and FreeCAD preferences are not reset.

Removing one alpha.17 setup uses that setup's own uninstall entry. The two
registry keys and shortcut names are different. In the alpha.17 installer
smoke, 26.3 was installed alongside 1.1 and then removed; the 1.1 state,
shortcut, uninstall entry and files remained intact. Launching both installed
shortcuts at the same time was not part of that smoke.

The alpha.11 installer passed a manual check in the recorded scope. Manual
alpha.12 installation, shortcut launch, Line and Wire checks passed on 2 December.
The EXEs are unsigned. Full regression, silent mode and forced recovery
remain separate checks.
[Detailed guide](../packaging/installer/USER-GUIDE.md) ·
[Check](../packaging/installer/USER-CHECK.md) ·
[Build](../packaging/installer/BUILD.md).
