# Installation / Установка

## Windows installer — recommended

Alpha.15 provides two per-user setups for Windows x64. Choose the one matching
the installed FreeCAD; FreeCAD is not bundled and must be installed separately.
The [installer guide](installer.md) lists the detected version, Python ABI and
AxisFlow pins; [distribution](distribution.md) records artifact identities.

- [Alpha.15 setup for FreeCAD 1.1.1–1.1.4 / Python 3.11](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.15/UniStation-0.1.0-alpha.15-win64-fc1.1-setup.exe)
- [Alpha.15 setup for FreeCAD 26.3.0 revision 20261203 / Python 3.13](https://github.com/LeonidWiebe/UniStation/releases/download/v0.1.0-alpha.15/UniStation-0.1.0-alpha.15-win64-fc26.3-setup.exe)
- [Release notes and checksums](https://github.com/LeonidWiebe/UniStation/releases/tag/v0.1.0-alpha.15)

Close FreeCAD and run setup under the same Windows account used for CAD work.
Confirm the detected `FreeCAD.exe` or browse to it. Select UniStation, AxisFlow
and optional documentation/shortcuts, then choose the **parent Mod directory**:
`%APPDATA%\FreeCAD\v1-1\Mod` is the 1.1 default and
`%APPDATA%\FreeCAD\v26-3\Mod` is the 26.3 default. The shortcuts are
**UniStation - FreeCAD** and **UniStation - FreeCAD 26.3** respectively.
FreeCAD remains external.

The 1.1 installer checks the version string, x64 and `python311.dll`; the 26.3
installer checks version 26.3.0 and its startup macro verifies the recorded
revision/source commit before importing UniStation. These checks are not a
guarantee for arbitrary ABI combinations. EXEs are unsigned. Targeted checks
and the installer smoke (1.1 upgrade from alpha.14, 26.3 installed beside it
and removed while 1.1 stayed intact) are recorded in [testing](testing.md) and
[distribution](distribution.md). An installed-shortcut GUI launch and forced
failure recovery were not rerun for alpha.15.

## Upgrade and removal

Close FreeCAD before upgrading in the same Mod. Select the matching setup and
keep the components you want to retain; existing managed components are backed
up in installer transactions. Unchecking a component skips it rather than
uninstalling it.

Use Windows Apps or the uninstall shortcut. Both managed components are selected
by default. A UniStation removal error stops before AxisFlow processing.
After the last managed component is removed, `.UniStation-Installer` is moved
out of Mod and sent to the Recycle Bin, including silent mode. Drawings and
FreeCAD preferences are not reset. The 1.1 and 26.3 setups have separate
registry keys and shortcut names; removing one uses its own uninstall entry.
See [Upgrade and removal](installer.md#upgrade-and-removal).

## Manual source installation — advanced

Before copying files, close FreeCAD and preserve existing addon folders.
Find the profile's data directory beforehand with `App.getUserAppDataDir()`.
Copy the complete repository checkout into a folder such as:

```text
<FreeCAD user data>/Mod/UniStation/
  package.xml
  LICENSE
  UniStation/
    InitGui.py
    unistation/...
<FreeCAD user data>/Mod/AxisFlow/
  InitGui.py
  AxisFlow.pyd
  ... compatible separate AxisFlow distribution ...
```

The root `package.xml` points to the inner `UniStation` directory. The loader
uses that metadata, so the repository layout is valid. The older workbench-only
ZIP uses a different **flat** layout: `InitGui.py` and `package.xml` directly
inside `Mod/UniStation`, with subdirectory `./`. Keep each package's
metadata/layout together; do not mix files from different versions. Manual
source copying does not supply AxisFlow. The old separate-profile ZIP workflow
is documented in [alpha.2 release notes](release-v0.1.0-alpha.2.md).

## По-русски

Alpha.15 предлагает два установщика Windows x64: для FreeCAD 1.1.1–1.1.4
(Python 3.11) и для FreeCAD 26.3.0 ревизии 20261203 (Python 3.13). Закройте
FreeCAD, запустите подходящий EXE под той же учётной записью Windows,
подтвердите найденный `FreeCAD.exe` и выберите родительский каталог Mod.
Значения по умолчанию: `%APPDATA%\FreeCAD\v1-1\Mod` и
`%APPDATA%\FreeCAD\v26-3\Mod`. FreeCAD устанавливается отдельно. EXE не
подписаны; проверки целевые и не заменяют полную регрессию. При ручной
установке сохраняйте корневой `package.xml` и внутренний `UniStation`; для
плоского Workbench ZIP сохраняйте его собственную структуру и метаданные.
Совместимый AxisFlow требуется отдельно. Addon Manager пока не является
проверенным каналом установки. Перед сменой документа завершайте Circle:
ограничение AF-002 не объявлено исправленным.

Loader reference: [FreeCAD 1.1.1 GUI init](https://github.com/FreeCAD/FreeCAD/blob/0108fd4b4850cc46e625b60e53cea7a7bbe69f8d/src/Gui/FreeCADGuiInit.py).
