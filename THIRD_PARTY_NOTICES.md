# Licensing and external dependencies

UniStation code, original SVG icons, translations, documentation and installer
source are **GPL-3.0-only**; see [LICENSE](LICENSE). The GPL text's copyright
notice belongs to the Free Software Foundation. TS sources accompany QM catalogs.
No proprietary MicroStation code or icon files are included.

## Component delivery

| Component | Recorded license and source | Delivery |
| --- | --- | --- |
| UniStation | GPL-3.0-only | Repository source and optional installed workbench |
| AxisFlow 0.2.1 theme_01-lifecycle, FreeCAD 1.1 installer | LGPL-2.1-or-later; source commit c69b72882a05db094bffd1858a3d5fe0e1120a7d; module SHA-256 f3929710ea803adda740acb99e5b29a7705fd020f8898d937497751f955d335b | Windows setup for FreeCAD 1.1 only. Python cp311. Source archive SHA-256 dead3e7dccc8e9c8a5432fe5c54053f33c781ed8b646103688c0a83453c299d3 |
| AxisFlow 0.3.1, FreeCAD 26.3 installer | LGPL-2.1-or-later; source commit 5b2df240f5a56c201752731e6bdf88892f288124; module SHA-256 26bf655af0c58fc9769f9557d60f136e6aef95add9ea7c31af85b009bb0526e8 | Windows setup for FreeCAD 26.3.0 revision 20261203 only. Python cp313. Source archive SHA-256 e905097a22b8c7120b3c88111c9e34abcf4a4ced2e0047b75bf619c3372524cb |
| NSIS runtime | Included COPYING notice | Installer support directory |
| FreeCAD/Draft/Part | Root LGPL 2.1; individual files may specify LGPL-2.1-or-later or other terms | External FreeCAD installation |
| Python, Qt/PySide, Coin/pivy, OCC | Notices of the exact FreeCAD distribution | External runtime, not bundled by this installer |

The two Windows installers do not share one AxisFlow module. The 1.1 setup
carries the theme_01 lifecycle backport above. The 26.3 setup carries AxisFlow
0.3.1 above. An earlier theme_01 binary
222678c61f86bb576160c8c939e394470abb2242449fc9d924ea44e9f580426e and source
snapshot 7daa0ffd776eac559ed7468bec43911ec159adbb remain a dated historical
record; they are not the module in either alpha.14 installer. The public
v0.2.1 pyd is a different binary. Source association for the historical
snapshot was reconstructed from accepted build manifests. No independent
rebuild or bit-reproducibility claim is made for either current pin.
SOURCE-INFO and the corresponding source ZIP are installed under Mod/AxisFlow.
The repository itself tracks no AxisFlow binary.

Draft snapping icons are referenced by FreeCAD resource names rather than copied.
The old alpha.2 release remains available as the pinned input/build source archive.
[Distribution](docs/distribution.md), [dependencies](docs/dependencies.md).

Primary license files: [FreeCAD](https://github.com/FreeCAD/FreeCAD/blob/4fd3bf320d9566a27e60069fc8387448aaa3a094/LICENSE),
[AxisFlow 1.1 pin](https://github.com/LeonidWiebe/AxisFlow/blob/c69b72882a05db094bffd1858a3d5fe0e1120a7d/LICENSE),
[AxisFlow 26.3 pin](https://github.com/LeonidWiebe/AxisFlow/blob/5b2df240f5a56c201752731e6bdf88892f288124/LICENSE).
The historical theme_01 license text remains at commit 7daa0ffd776eac559ed7468bec43911ec159adbb.

MicroStation and AccuDraw are Bentley Systems product names, used to describe
workflow inspiration; no affiliation or endorsement is implied.

## По-русски

Собственные материалы UniStation — GPL-3.0-only. Установщик для FreeCAD 1.1
включает AxisFlow 0.2.1 theme_01-lifecycle. Установщик для FreeCAD 26.3
включает другой модуль, AxisFlow 0.3.1. Оба поставляются с LGPL-2.1-or-later,
полным исходным архивом и текстом лицензии. Старый снимок theme_01
7daa0ffd776eac559ed7468bec43911ec159adbb — прежняя запись, не текущий модуль
этих двух поставок. FreeCAD и его runtime устанавливаются отдельно.
Обновление этих документов не меняет лицензии или уже выпущенные файлы.
