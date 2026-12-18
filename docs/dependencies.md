# Dependencies and compatibility / Зависимости

Earlier UniStation functionality was tested with **FreeCAD 1.1.1**. Recent alpha.4 feature checks used 1.1.4; a complete alpha.4 run in 1.1.1 has not been performed. The manifest declares 1.1.1–1.1.4 and Python 3.11; this is not a full
test of every intermediate version, library combination or lifecycle scenario.
Workbench operation with alpha.4 was checked in FreeCAD 1.1.3. Manual
installation, FreeCAD launch and the alpha.6 uninstall retest passed in the
recorded scope. The alpha.12 prerelease keeps the FreeCAD range and all
34 AxisFlow files from alpha.11. Targeted Line and Wire checks in the working
sources used that AxisFlow binary with FreeCAD 1.1.4.
[Results](testing.md#prior-targeted-feature-checks-25-november-2026).

| Component | Recorded state |
| --- | --- |
| FreeCAD 1.1 installer | Windows x64, Python cp311 / python311.dll, FreeCAD runtime 1.1.1–1.1.4. Metadata comparison bound 1.1.5 is not an extra supported release. |
| FreeCAD 26.3 installer | Windows x64, Python cp313 / python313.dll, FreeCAD 26.3.0 revision 20261203, source commit bdfd04f951df2520c80ef7229a83e37b1d89d4a2. |
| FreeCAD 1.1.1 source | 0108fd4b4850cc46e625b60e53cea7a7bbe69f8d |
| FreeCAD 1.1.4 source | 4fd3bf320d9566a27e60069fc8387448aaa3a094 |
| Portable FreeCAD 1.1.4 used for targeted checks | Python 3.11.14 / Qt 6.8.3 |
| AxisFlow in the 1.1 installer | 0.2.1 theme_01-lifecycle, module SHA-256 f3929710ea803adda740acb99e5b29a7705fd020f8898d937497751f955d335b, source c69b72882a05db094bffd1858a3d5fe0e1120a7d |
| AxisFlow in the 26.3 installer | 0.3.1 build 0.3.1-fc263, module SHA-256 26bf655af0c58fc9769f9557d60f136e6aef95add9ea7c31af85b009bb0526e8, source 5b2df240f5a56c201752731e6bdf88892f288124 |
| Historical theme_01, not either installer module | binary 222678c61f86bb576160c8c939e394470abb2242449fc9d924ea44e9f580426e; source 7daa0ffd776eac559ed7468bec43911ec159adbb; environment recorded then as FreeCAD 1.1.1, Python 3.11.14, MSVC 19.44 |

Exact library versions from the earlier 1.1.4 environment must not be assumed
for every 1.1.1 installation. The binary source association matches all 29 C++
files, CMake and QRC; 56/57 baseline entries match, except a non-build archive
helper. It is reconstructed source equivalence, not an independent rebuild or
bit-reproducibility proof. The public AxisFlow v0.2.1 release has a different pyd.

The installer optionally supplies theme_01 with LGPL text, SOURCE-INFO and the
complete source ZIP. The Git repository itself contains no AxisFlow binary.
FreeCAD, Python, Qt/PySide, Coin/pivy and OCC come from the separate FreeCAD
installation. Matching Python package names do not establish compatibility.

The 8 December static look at a FreeCAD 26.3 portable found Python 3.13.18.
That note described an older AxisFlow binary which imported python311.dll.
The alpha.15 26.3 installer pins a different module, AxisFlow 0.3.1 for
cp313, as listed above. The historical theme_01 hashes stay in the table as
dated history. Recorded G0–G4 runs are not a claim that every FreeCAD build
between 1.1.1 and 26.3 is supported. The 1.1 installer still declares runtime
1.1.1–1.1.4. The 26.3 installer declares 26.3.0 revision 20261203 only.

## APIs

Point commands use AxisFlow getPoint/endSession/setPlane/isActive. Explicit
coordinates use confirm/setBasePoint. Circle and Arc read getCompassInfo during
input. Wire reads it to establish the arc plane and uses setMode to switch to
polar input and restore the user's previous mode. Snapping uses
getSettings/setSetting and native Draft Snapper modes.
Required input capabilities are checked before ownership. Geometry factories,
transactions, views and selection are provided by FreeCAD/Draft/Part.

UniStation Python needs no compilation. TS/QM sources and catalogs are included.
The current TS sources contain 469 finished, nonempty message entries for each
of English and Russian; the existing QM files are included unchanged.
See [installation](installation.md), [distribution](distribution.md) and
[notices](../THIRD_PARTY_NOTICES.md).

## По-русски

Прежние редакции проверены в 1.1.1 и 1.1.3; целевые пробы Line/Wire
выполнены в 1.1.4. Полная проверка всего диапазона не заявлена. Установщик
1.1 несёт AxisFlow 0.2.1 theme_01-lifecycle. Установщик 26.3 несёт другой
модуль, AxisFlow 0.3.1. FreeCAD ставится отдельно. Старые хеши theme_01
относятся к прежнему снимку. Независимая пересборка не выполнена.
