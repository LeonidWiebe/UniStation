"""Restore UniStation appearance from saved data and the current Draft layer.

Planning reads Draft Layer.Group once and does not assign membership, create
objects, or write saved fields. Applying writes only LineColor, DrawStyle and
LineWidth. With Undo off the writes stay compensable and do not call
openTransaction, so no application transaction id is left behind.
"""

from dataclasses import dataclass

from unistation.attributes import (
    COLOR_SOURCE, ELEMENT_SOURCES, LINE_STYLES, STYLE_SOURCE, WEIGHT_SOURCE,
    element_level_sources,
)
from unistation.draft_layer_storage import (
    SAVED_COLOR, SAVED_STYLE, SAVED_WIDTH, SavedAppearance, draft_type, read_layers,
    read_saved_appearance,
)
from unistation.i18n import tr
from unistation import line_weights
from unistation.levels import LevelError, element_level_id, membership
from unistation.palette import (
    EDITOR_MODE_PROPERTY, INDEX_PROPERTY, MODE_DIRECT, MODE_INDEX, MODE_PROPERTY,
    PaletteError, _color_mode, _line_color, _require_color_properties, _require_index,
    colors_for_display, displayed_rgb,
)


WIDTH_TOLERANCE = 1e-6
_MARKS = (
    ELEMENT_SOURCES, MODE_PROPERTY, INDEX_PROPERTY, EDITOR_MODE_PROPERTY,
    line_weights.INDEX, line_weights.PREVIOUS_EDITOR_MODE,
    *SAVED_COLOR, SAVED_STYLE, SAVED_WIDTH,
)


@dataclass(frozen=True)
class Edit:
    object_name: str
    property_name: str
    before: object
    after: object


@dataclass(frozen=True)
class Plan:
    document_name: str
    membership: tuple
    edits: tuple


class _Tables:
    def __init__(self, document):
        self.document = document
        self._colors = None
        self._widths = None

    def colors(self):
        if self._colors is None:
            _palette, self._colors = colors_for_display(self.document)
        return self._colors

    def widths(self):
        if self._widths is None:
            _table, self._widths = line_weights.widths_for_display(self.document)
        return self._widths


def prepare(document):
    """Return view edits for elements that already carry UniStation data.

    A Draft element with none of those properties is omitted. A field with no
    saved value, index, or current layer value is omitted as well.
    """
    snapshot = membership(document)
    layers = read_layers(document)
    by_id = {}
    marked = []
    for record in layers:
        by_id[record.identifier] = record
        if record.default:
            marked.append(record)
    if len(marked) > 1:
        raise LevelError(tr("The document has more than one default level."))
    default_layer = marked[0] if marked else None
    tables = _Tables(document)
    edits = []
    for obj in document.Objects:
        if draft_type(obj) in ("Layer", "LayerContainer"):
            continue
        if not _candidate(obj):
            continue
        edits.extend(_edits_for(obj, snapshot, by_id, default_layer, tables))
    return Plan(document.Name, snapshot.by_layer, tuple(edits))


def same_plan(document, plan):
    """True when the document, membership, current fields and targets still match.

    Field values use the same 8-bit RGB and width tolerance as planning.
    A view edited while the dialog is open is not the plan that was shown.
    """
    if document is None or document.Name != plan.document_name or document.HasPendingTransaction:
        return False
    if not _fields_match(document, plan):
        return False
    fresh = prepare(document)
    return fresh.membership == plan.membership and _targets(fresh) == _targets(plan)


def apply_plan(document, plan):
    """Write a non-empty plan. An empty plan does not open Undo.

    The current field values are read again immediately before writing.
    When they no longer match the plan, nothing is written. With Undo off,
    a failed write restores that write-time snapshot rather than an older one.
    """
    if not plan.edits or document is None or document.Name != plan.document_name:
        return False
    if document.HasPendingTransaction or not _fields_match(document, plan):
        return False
    views = tuple(_require_view(document, edit) for edit in plan.edits)
    current = tuple(_rollback_value(view, edit.property_name) for view, edit in zip(views, plan.edits))
    undo = bool(document.UndoMode)
    try:
        if undo:
            document.openTransaction(tr("UniStation: restore appearance"))
        for view, edit in zip(views, plan.edits):
            _write_edit(view, edit)
        if undo:
            document.commitTransaction()
    except Exception:
        if undo:
            document.abortTransaction()
        else:
            for view, edit, before in zip(views, plan.edits, current):
                setattr(view, edit.property_name, before)
        raise
    return True


def _write_edit(view, edit):
    setattr(view, edit.property_name, edit.after)


def _targets(plan):
    return tuple((edit.object_name, edit.property_name, edit.after) for edit in plan.edits)


def _fields_match(document, plan):
    """True when every planned field still shows the value captured for the dialog."""
    for edit in plan.edits:
        obj = document.getObject(edit.object_name)
        view = getattr(obj, "ViewObject", None) if obj is not None else None
        if (obj is None or obj.Document is not document or document.getObject(obj.Name) is not obj
                or view is None or edit.property_name not in view.PropertiesList):
            return False
        if not _value_matches(view, edit.property_name, edit.before):
            return False
    return True


def _value_matches(view, property_name, expected):
    if property_name == "LineColor":
        return _byte_rgb(view.LineColor) == _byte_rgb(expected)
    if property_name == "DrawStyle":
        return str(view.DrawStyle) == str(expected)
    if property_name == "LineWidth":
        return abs(float(view.LineWidth) - float(expected)) <= WIDTH_TOLERANCE
    return False


def _rollback_value(view, property_name):
    if property_name == "LineColor":
        return tuple(float(channel) for channel in view.LineColor)
    if property_name == "DrawStyle":
        return str(view.DrawStyle)
    if property_name == "LineWidth":
        return float(view.LineWidth)
    raise LevelError(tr("The element is no longer available for appearance recovery."))


def _byte_rgb(color):
    return tuple(
        max(0, min(255, int(round(float(color[channel]) * 255.0))))
        for channel in range(3)
    )


def _candidate(obj):
    try:
        names = obj.PropertiesList
    except (AttributeError, RuntimeError):
        return False
    return any(name in names for name in _MARKS)


def _edits_for(obj, snapshot, by_id, default_layer, tables):
    sources = element_level_sources(obj)
    saved = read_saved_appearance(obj)
    if not isinstance(saved, SavedAppearance):
        raise PaletteError(tr("The element view cannot store the restored appearance."))
    mode = _guard_color(obj)
    indexed_weight = _guard_weight(obj)
    view = getattr(obj, "ViewObject", None)
    if view is None:
        return []
    layer = _layer_of(obj, snapshot, by_id, default_layer)
    edits = []
    color = _color_target(obj, sources, saved, mode, layer, tables)
    if color is not None and _color_differs(obj, view, color):
        edits.append(Edit(
            obj.Name, "LineColor",
            tuple(float(channel) for channel in view.LineColor), _line_color(color),
        ))
    style = _style_target(sources, saved, layer)
    if style is not None and _style_differs(view, style):
        edits.append(Edit(obj.Name, "DrawStyle", str(view.DrawStyle), style))
    width = _width_target(obj, sources, saved, indexed_weight, layer, tables)
    if width is not None and _width_differs(view, width):
        edits.append(Edit(obj.Name, "LineWidth", float(view.LineWidth), float(width)))
    return edits


def _layer_of(obj, snapshot, by_id, default_layer):
    identifier = element_level_id(obj, snapshot)
    if identifier is None:
        return default_layer
    layer = by_id.get(identifier)
    if layer is None:
        raise LevelError(tr("An element belongs to a missing Draft layer."))
    return layer


def _guard_color(obj):
    names = obj.PropertiesList
    if (MODE_PROPERTY not in names and INDEX_PROPERTY not in names
            and EDITOR_MODE_PROPERTY not in names):
        return None
    _require_color_properties(obj)
    mode = _color_mode(obj)
    if mode not in (MODE_DIRECT, MODE_INDEX):
        raise PaletteError(tr("The element view cannot store the restored appearance."))
    return mode


def _guard_weight(obj):
    names = obj.PropertiesList
    if line_weights.INDEX not in names and line_weights.PREVIOUS_EDITOR_MODE not in names:
        return False
    line_weights.require_element_width(obj)
    return True


def _color_target(obj, sources, saved, mode, layer, tables):
    if sources & COLOR_SOURCE:
        return _layer_color(layer, tables)
    if mode == MODE_INDEX:
        return _rgb(_table_value(tables.colors(), _require_index(obj)))
    if saved.color is not None:
        return _rgb(saved.color)
    return None


def _style_target(sources, saved, layer):
    if sources & STYLE_SOURCE:
        if layer is None:
            return LINE_STYLES[0]
        return layer.line_style
    return saved.style


def _width_target(obj, sources, saved, indexed_weight, layer, tables):
    if sources & WEIGHT_SOURCE:
        return _layer_width(layer, tables)
    if indexed_weight:
        return float(_table_value(tables.widths(), int(getattr(obj, line_weights.INDEX))))
    if saved.width is not None:
        return float(saved.width)
    return None


def _layer_color(layer, tables):
    if layer is None or layer.color_index is not None:
        index = 0 if layer is None else layer.color_index
        return _rgb(_table_value(tables.colors(), index))
    if layer.line_color is None:
        return None
    return _rgb(layer.line_color)


def _layer_width(layer, tables):
    if layer is None or layer.weight_index is not None:
        index = 0 if layer is None else layer.weight_index
        return float(_table_value(tables.widths(), index))
    if layer.line_width is None:
        return None
    return float(layer.line_width)


def _table_value(table, index):
    if isinstance(index, bool) or not isinstance(index, int):
        raise PaletteError(tr("UniStation appearance index is outside the current table."))
    try:
        return table[index]
    except (IndexError, TypeError) as exc:
        raise PaletteError(tr("UniStation appearance index is outside the current table.")) from exc


def _rgb(value):
    try:
        channels = tuple(int(channel) for channel in tuple(value)[:3])
    except (TypeError, ValueError) as exc:
        raise PaletteError(tr("UniStation appearance index is outside the current table.")) from exc
    if len(channels) != 3 or any(channel < 0 or channel > 255 for channel in channels):
        raise PaletteError(tr("UniStation appearance index is outside the current table."))
    return channels


def _color_differs(obj, view, color):
    if not _accepts(view, "LineColor", "App::PropertyColor"):
        return False
    return displayed_rgb(obj) != color


def _style_differs(view, style):
    if not _accepts(view, "DrawStyle", "App::PropertyEnumeration"):
        return False
    if style not in tuple(view.getEnumerationsOfProperty("DrawStyle")):
        raise PaletteError(tr("The element view cannot store the restored appearance."))
    return str(view.DrawStyle) != style


def _width_differs(view, width):
    if not _accepts(view, "LineWidth", "App::PropertyFloatConstraint"):
        return False
    return abs(float(view.LineWidth) - float(width)) > WIDTH_TOLERANCE


def _accepts(view, name, type_id):
    if name not in view.PropertiesList:
        return False
    if view.getTypeIdOfProperty(name) != type_id:
        raise PaletteError(tr("The element view cannot store the restored appearance."))
    return True


def _require_view(document, edit):
    obj = document.getObject(edit.object_name)
    view = getattr(obj, "ViewObject", None) if obj is not None else None
    if (obj is None or obj.Document is not document or document.getObject(obj.Name) is not obj
            or view is None or edit.property_name not in view.PropertiesList):
        raise LevelError(tr("The element is no longer available for appearance recovery."))
    return view
