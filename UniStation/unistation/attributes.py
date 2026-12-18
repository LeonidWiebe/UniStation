"""Saved active attributes for new UniStation geometry, separate from selection."""

from dataclasses import dataclass

from unistation.i18n import tr

from unistation.palette import (
    PaletteError, PaletteProxy, PaletteViewProxy, colors_for_display, same_document,
)
from unistation import line_weights


SCHEMA = "UstnAttributesSchema"
COLOR_INDEX = "UstnActiveColorIndex"
LINE_STYLE = "UstnActiveLineStyle"
LINE_WEIGHT = "UstnActiveLineWeightIndex"
ACTIVE_LEVEL = "UstnActiveLevelId"
LEVEL_SOURCES = "UstnByLevelAttributes"
ELEMENT_SOURCES = "UstnElementByLevel"
BY_LEVEL = -1
COLOR_SOURCE, STYLE_SOURCE, WEIGHT_SOURCE = 1, 2, 4
ALL_SOURCES = COLOR_SOURCE | STYLE_SOURCE | WEIGHT_SOURCE
DEFAULT_LINE_WEIGHT = 0
LINE_STYLES = ("Solid", "Dashed", "Dotted", "Dashdot")
DEFAULT_LINE_STYLE = "Solid"
VERSION = 1
DEFAULT_COLOR_INDEX = 7
OBJECT_NAME = "UstnActiveAttributes"
GROUP = "Активные атрибуты UniStation"


class AttributesProxy(PaletteProxy):
    """Persistent metadata only; inherited execution/serialization are no-ops."""


class AttributesViewProxy(PaletteViewProxy):
    """A tree item without geometry, using the shared metadata view provider."""


def settings_object(document):
    """Find a single valid settings object without creating or repairing data."""
    found = []
    expected = {SCHEMA: "App::PropertyInteger",
                COLOR_INDEX: "App::PropertyIntegerConstraint"}
    for obj in document.Objects:
        names = set(obj.PropertiesList)
        if not names.intersection((*expected, LINE_STYLE, LINE_WEIGHT, ACTIVE_LEVEL, LEVEL_SOURCES)):
            continue
        if (obj.TypeId != "App::FeaturePython"
                or any(name not in names or obj.getTypeIdOfProperty(name) != kind
                       for name, kind in expected.items())):
            raise PaletteError(tr('UniStation active attributes are damaged. Automatic repair is not performed.'))
        if getattr(obj, SCHEMA) != VERSION:
            raise PaletteError(tr('Unsupported UniStation active attributes version.'))
        _index(getattr(obj, COLOR_INDEX))
        _saved_line_style(obj)
        _saved_line_weight(obj)
        _saved_sources(obj)
        if ACTIVE_LEVEL in names and obj.getTypeIdOfProperty(ACTIVE_LEVEL) != "App::PropertyString":
            raise PaletteError(tr('UniStation active attributes are damaged. Automatic repair is not performed.'))
        found.append(obj)
    if len(found) > 1:
        raise PaletteError(tr('The document contains multiple UniStation active attribute sets.'))
    return found[0] if found else None


def active_color_index(document):
    """Read the saved index; an untouched document uses index 7 in memory."""
    same_document(document)
    obj = settings_object(document)
    if obj is None:
        return DEFAULT_COLOR_INDEX
    return BY_LEVEL if _saved_sources(obj) & COLOR_SOURCE else _index(getattr(obj, COLOR_INDEX))


def color_snapshot(document):
    """Validate settings and palette before a command acquires native input."""
    index = active_color_index(document)
    _palette, colors = colors_for_display(document)
    return index, colors


def active_line_style(document):
    """Old color-only settings have an implicit Solid style, without a write."""
    same_document(document)
    obj = settings_object(document)
    if obj is None:
        return DEFAULT_LINE_STYLE
    return BY_LEVEL if _saved_sources(obj) & STYLE_SOURCE else _saved_line_style(obj)


class DrawingAttributes(tuple):
    """Three-tuple ``(color_index, style, weight_index)`` plus native display values.

    An index of 0 is real. ``None`` means that field has no index. ``color_rgb``
    and ``line_width`` carry a native layer value. A missing style stays None.
    Callers must not invent an index for either native value.
    """

    def __new__(cls, color_index, style, weight_index, color_rgb=None, line_width=None):
        obj = super().__new__(cls, (color_index, style, weight_index))
        obj.color_rgb = color_rgb
        obj.line_width = line_width
        return obj

    @property
    def color_index(self):
        return self[0]

    @property
    def style(self):
        return self[1]

    @property
    def weight_index(self):
        return self[2]


def level_color_swatch(level, colors):
    """Display RGB for a layer. Index 0 is a real index, not a missing value."""
    if level.color_index is None:
        return None if level.line_color is None else tuple(level.line_color)
    return tuple(colors[level.color_index])


def level_style_swatch(level):
    """A supported style name, or None when the native layer has no style."""
    return None if level.line_style is None else LINE_STYLES[level.line_style]


def level_weight_swatch(level, widths):
    """Display width for an indexed or native layer."""
    if level.weight_index is None:
        return None if level.line_width is None else float(level.line_width)
    return float(widths[level.weight_index])


def drawing_snapshot(document):
    """Resolve color, style and width independently for preview and creation."""
    index, colors = color_snapshot(document)
    weight, widths = weight_snapshot(document)
    style = active_line_style(document)
    color_rgb = None if index == BY_LEVEL else tuple(colors[index])
    line_width = None if weight == BY_LEVEL else float(widths[weight])
    style_name = None if style == BY_LEVEL else style
    if BY_LEVEL in (index, style, weight):
        _records, selected = level_choices(document)
        if index == BY_LEVEL:
            color_rgb = level_color_swatch(selected, colors)
            index = selected.color_index
        if style == BY_LEVEL:
            style_name = level_style_swatch(selected)
        if weight == BY_LEVEL:
            line_width = level_weight_swatch(selected, widths)
            weight = selected.weight_index
    return DrawingAttributes(index, style_name, weight, color_rgb, line_width)


def note_failure(original, exc):
    """Attach a compensation error without replacing the original failure."""
    text = type(exc).__name__ + ": " + str(exc)
    try:
        original.add_note(text)
    except Exception:
        pass
    # UI paths report the original exception with str(exc); Exception.add_note
    # alone is not part of that text. Keep both forms visible.
    try:
        original.args = ((str(original) + "\n" + text,) + tuple(original.args[1:]))
    except Exception:
        pass


def owned_change(document, title, change, snapshot, restore):
    """One Undo transaction, or a snapshot and compensation when Undo is off.

    The foreign-transaction check happens before ``snapshot`` and before any
    write. Undo off does not call ``openTransaction``. Compensation receives
    the original exception, records each failed step on it, and continues.
    """
    same_document(document)
    if document.HasPendingTransaction:
        raise PaletteError(tr("Finish the current task first."))
    undo = bool(document.UndoMode)
    # FreeCAD 1.1.4 can leave dynamic properties behind when a transaction is
    # aborted. Keep the verified pre-change state for both modes; compensation
    # is idempotent and is also run after abort for the undo branch.
    state = snapshot()
    if not undo:
        try:
            change()
        except Exception as original:
            if restore is not None:
                try:
                    restore(state, original)
                except Exception as exc:
                    note_failure(original, exc)
            raise
        return
    # An exception from openTransaction does not establish ownership. Do not
    # abort or compensate in that case.
    document.openTransaction(title)
    try:
        change()
    except Exception as original:
        # Only abort a transaction that is still pending; it is ours because
        # this path is synchronous and the foreign-transaction check ran
        # before open. Abort is not a complete rollback for dynamic properties
        # in FreeCAD 1.1.4, so always run compensation from the snapshot too.
        if document.HasPendingTransaction:
            try:
                document.abortTransaction()
            except Exception as exc:
                note_failure(original, exc)
        if restore is not None:
            try:
                restore(state, original)
            except Exception as exc:
                note_failure(original, exc)
        raise
    try:
        document.commitTransaction()
    except Exception as original:
        # A commit can close the transaction and still raise. Abort only when
        # it is still pending, and then repair anything left by the abort.
        if document.HasPendingTransaction:
            try:
                document.abortTransaction()
            except Exception as exc:
                note_failure(original, exc)
            if restore is not None:
                try:
                    restore(state, original)
                except Exception as exc:
                    note_failure(original, exc)
        raise


_SETTINGS_PROPERTIES = (SCHEMA, COLOR_INDEX, LINE_STYLE, LINE_WEIGHT, ACTIVE_LEVEL, LEVEL_SOURCES)


def _capture_properties(obj, names):
    from unistation.palette import _editor_mask

    listed = set(obj.PropertiesList)
    rows = []
    for name in names:
        if name not in listed:
            rows.append((name, None))
        else:
            rows.append((name, (getattr(obj, name), _editor_mask(obj, name))))
    return rows


def _restore_property_rows(obj, rows, original):
    for name, state in rows:
        try:
            if state is None:
                if name in obj.PropertiesList:
                    # Added properties can be LockDynamic. Unlock only the
                    # property recorded as absent in this operation's snapshot.
                    obj.setPropertyStatus(name, "-LockDynamic")
                    obj.removeProperty(name)
                    if name in obj.PropertiesList:
                        raise PaletteError(tr('Could not change element attributes.'))
                continue
            if name not in obj.PropertiesList:
                raise PaletteError(tr('Could not change element attributes.'))
            value, mode = state
            if getattr(obj, name) != value:
                setattr(obj, name, value)
            obj.setEditorMode(name, mode)
        except Exception as exc:
            note_failure(original, exc)


def _settings_snapshot(document):
    obj = settings_object(document)
    if obj is None:
        return None
    return obj.Name, obj, _capture_properties(obj, _SETTINGS_PROPERTIES)


def _removed_object_error():
    return PaletteError(tr("The object set changed. The command was canceled."))


def _remove_named(document, owned, original):
    for entry in reversed(tuple(owned)):
        name, recorded = entry if isinstance(entry, tuple) and len(entry) == 2 else (entry, None)
        try:
            current = document.getObject(name)
            if current is None:
                continue
            if recorded is not None and current is not recorded:
                # The original object was replaced by another with the same
                # name. Never remove an object this operation did not create.
                note_failure(original, _removed_object_error())
                continue
            document.removeObject(name)
        except Exception as exc:
            note_failure(original, exc)


def _restore_settings(document, state, created, original):
    if state is not None:
        try:
            name, recorded, rows = state
            obj = document.getObject(name)
            if obj is None:
                pass
            elif obj is not recorded:
                note_failure(original, _removed_object_error())
            else:
                _restore_property_rows(obj, rows, original)
        except Exception as exc:
            note_failure(original, exc)
    _remove_named(document, created, original)


def active_level_sources(document):
    same_document(document)
    return _saved_sources(settings_object(document))


def element_level_sources(obj):
    if ELEMENT_SOURCES not in obj.PropertiesList:
        return 0
    sources = getattr(obj, ELEMENT_SOURCES)
    if (obj.getTypeIdOfProperty(ELEMENT_SOURCES) != "App::PropertyInteger"
            or type(sources) is not int or not 0 <= sources <= ALL_SOURCES):
        raise PaletteError(tr('The By Level settings of {} are damaged.').format(obj.Label))
    return sources


def set_element_level_sources(obj, sources):
    """Store sources inside the caller's transaction. Unmarked elements own all attributes."""
    if type(sources) is not int or not 0 <= sources <= ALL_SOURCES:
        raise PaletteError(tr('The By Level settings of {} are damaged.').format(obj.Label))
    if element_level_sources(obj) == sources:
        return
    if ELEMENT_SOURCES not in obj.PropertiesList:
        obj.addProperty("App::PropertyInteger", ELEMENT_SOURCES, "UniStation",
                        tr('By Level sources for color, line style and line weight'))
        obj.setEditorMode(ELEMENT_SOURCES, 1)
    setattr(obj, ELEMENT_SOURCES, sources)


def use_own_element_color(obj):
    set_element_level_sources(obj, element_level_sources(obj) & ~COLOR_SOURCE)


@dataclass(frozen=True)
class AppearanceChange:
    owner: object
    property_name: str
    before: object
    after: object

    def apply(self):
        setattr(self.owner, self.property_name, self.after)

    def restore(self):
        setattr(self.owner, self.property_name, self.before)


def level_appearance_changes(document, targets):
    """Validate inherited properties and prepare reversible writes before opening Undo."""
    from unistation import palette

    colors = (colors_for_display(document)[1]
              if any(sources & COLOR_SOURCE for _, _, sources in targets) else None)
    widths = (line_weights.widths_for_display(document)[1]
              if any(sources & WEIGHT_SOURCE for _, _, sources in targets) else None)
    changes = []
    for obj, level, sources in targets:
        view = getattr(obj, "ViewObject", None)
        if view is None:
            raise PaletteError(tr('Open the document in FreeCAD with a graphical view to update inherited attributes.'))
        if sources & COLOR_SOURCE:
            palette._require_view(obj)
            # Missing color properties are a native element. A complete
            # DirectRGB keeps its mode and index. Only a complete
            # PaletteIndex is rewritten. A partial or mistyped set fails
            # for both a native layer and an indexed layer.
            color_names = (
                palette.MODE_PROPERTY, palette.INDEX_PROPERTY, palette.EDITOR_MODE_PROPERTY)
            mode = None
            if any(name in obj.PropertiesList for name in color_names):
                palette._require_color_properties(obj)
                mode = palette._color_mode(obj)
                if mode not in (palette.MODE_DIRECT, palette.MODE_INDEX):
                    raise PaletteError(tr('The inherited color of {} is damaged.').format(obj.Label))
            if level.color_index is None:
                if level.line_color is not None:
                    changes.append(AppearanceChange(
                        view, "LineColor", view.LineColor, palette._line_color(level.line_color)))
            elif mode == palette.MODE_INDEX:
                old_index = palette._require_index(obj)
                changes.extend((
                    AppearanceChange(obj, palette.INDEX_PROPERTY, (old_index, 0, 255, 1),
                                     (level.color_index, 0, 255, 1)),
                    AppearanceChange(view, "LineColor", view.LineColor,
                                     palette._line_color(colors[level.color_index])),
                ))
            else:
                changes.append(AppearanceChange(
                    view, "LineColor", view.LineColor,
                    palette._line_color(colors[level.color_index])))
        if sources & STYLE_SOURCE and level.line_style is not None:
            style = LINE_STYLES[level.line_style]
            _require_line_style(view, style)
            changes.append(AppearanceChange(view, "DrawStyle", view.DrawStyle, style))
        if sources & WEIGHT_SOURCE:
            if ("LineWidth" not in view.PropertiesList
                    or view.getTypeIdOfProperty("LineWidth") != "App::PropertyFloatConstraint"):
                raise PaletteError(tr('The inherited line weight of {} is damaged.').format(obj.Label))
            index_name = line_weights.INDEX
            previous_name = line_weights.PREVIOUS_EDITOR_MODE
            names = obj.PropertiesList
            has_weight = index_name in names or previous_name in names
            if has_weight and (index_name not in names or previous_name not in names
                    or obj.getTypeIdOfProperty(index_name) != "App::PropertyIntegerConstraint"
                    or obj.getTypeIdOfProperty(previous_name) != "App::PropertyInteger"):
                raise PaletteError(tr('The inherited line weight of {} is damaged.').format(obj.Label))
            if level.weight_index is not None and has_weight:
                old_index = line_weights.require_index(getattr(obj, index_name))
                changes.extend((
                    AppearanceChange(obj, index_name, (old_index, 0, 31, 1),
                                     (level.weight_index, 0, 31, 1)),
                    AppearanceChange(view, "LineWidth", view.LineWidth, widths[level.weight_index]),
                ))
            elif level.weight_index is None:
                if level.line_width is not None:
                    changes.append(AppearanceChange(
                        view, "LineWidth", view.LineWidth, level.line_width))
            else:
                changes.append(AppearanceChange(
                    view, "LineWidth", view.LineWidth, widths[level.weight_index]))
    return [change for change in changes if change.before != change.after]


def weight_snapshot(document):
    same_document(document)
    obj = settings_object(document)
    index = _saved_line_weight(obj) if obj is not None else DEFAULT_LINE_WEIGHT
    if _saved_sources(obj) & WEIGHT_SOURCE:
        index = BY_LEVEL
    _table, widths = line_weights.widths_for_display(document)
    return index, widths


def set_active_line_weight(document, index):
    """Save the active index and document table together; never repaint geometry."""
    inherited = _is_by_level(index)
    if not inherited:
        line_weights.require_index(index)
    same_document(document)
    current = settings_object(document)
    table, _widths = line_weights.widths_for_display(document)
    if (current is not None and (inherited or (LINE_WEIGHT in current.PropertiesList and table is not None))
            and weight_snapshot(document)[0] == index):
        return
    created = []

    def change():
        obj = settings_object(document)
        if obj is None:
            obj = _create_settings(document, created)
        if not inherited:
            if LINE_WEIGHT not in obj.PropertiesList:
                _add_line_weight(obj)
            line_weights.ensure_table_in_transaction(document, created)
            setattr(obj, LINE_WEIGHT, (index, 0, 31, 1))
            obj.setEditorMode(LINE_WEIGHT, 1)
        _set_source(obj, WEIGHT_SOURCE, inherited)

    def snapshot():
        weights = None
        if not inherited and line_weights.table_object(document) is None:
            widths_for = line_weights.widths_for_display(document)
            if widths_for[0] is None:
                weights = line_weights.managed_weight_snapshot(document)
        return _settings_snapshot(document), weights

    def restore(state, original):
        _settings, weights = state
        if weights is not None:
            try:
                line_weights.restore_managed_weight_snapshot(document, weights, original)
            except Exception as exc:
                note_failure(original, exc)
        _restore_settings(document, _settings, created, original)

    owned_change(document, tr('UniStation: active line weight'), change, snapshot, restore)


def set_active_line_style(document, style):
    """Persist a style in its own Undo step, preserving the active color."""
    inherited = _is_by_level(style)
    if not inherited:
        _style(style)
    same_document(document)
    current = settings_object(document)
    if (current is not None and (inherited or LINE_STYLE in current.PropertiesList)
            and active_line_style(document) == style):
        return
    created = []

    def change():
        obj = settings_object(document)
        if obj is None:
            obj = _create_settings(document, created)
        if not inherited:
            if LINE_STYLE not in obj.PropertiesList:
                _add_line_style(obj)
            setattr(obj, LINE_STYLE, style)
            obj.setEditorMode(LINE_STYLE, 1)
        _set_source(obj, STYLE_SOURCE, inherited)

    def restore(state, original):
        _restore_settings(document, state, created, original)

    owned_change(document, tr('UniStation: active line style'), change,
                 lambda: _settings_snapshot(document), restore)


def apply_line_style_in_transaction(document, obj, style):
    """Set native DrawStyle; creation owns the transaction and its rollback."""
    _style(style)
    same_document(document)
    if obj.Document is not document or document.getObject(obj.Name) is not obj:
        raise PaletteError(tr('The new element is no longer available in the drawing document.'))
    view = getattr(obj, "ViewObject", None)
    _require_line_style(view, style)
    view.DrawStyle = style


def _require_line_style(view, style):
    if (view is None or "DrawStyle" not in view.PropertiesList
            or view.getTypeIdOfProperty("DrawStyle") != "App::PropertyEnumeration"
            or style not in (view.getEnumerationsOfProperty("DrawStyle") or ())):
        raise PaletteError(tr('The new element does not support the selected line style.'))


def set_active_color(document, index):
    """Persist only the active index in one Undo step; existing elements stay as is."""
    inherited = _is_by_level(index)
    if not inherited:
        _index(index)
    same_document(document)
    colors_for_display(document)
    current = settings_object(document)
    if current is not None and active_color_index(document) == index:
        return
    created = []

    def change():
        obj = settings_object(document)
        if obj is None:
            obj = _create_settings(document, created)
        if not inherited:
            setattr(obj, COLOR_INDEX, (index, 0, 255, 1))
        _set_source(obj, COLOR_SOURCE, inherited)
        obj.setEditorMode(SCHEMA, 1)
        obj.setEditorMode(COLOR_INDEX, 1)

    def restore(state, original):
        _restore_settings(document, state, created, original)

    owned_change(document, tr('UniStation: active color'), change,
                 lambda: _settings_snapshot(document), restore)


def level_choices(document):
    from unistation.levels import available_levels

    same_document(document)
    records = available_levels(document)
    return records, _selected_level(document, records)


def placement_level_id(document):
    from unistation.levels import LevelUnavailableError, available_levels, require_unlocked_level

    same_document(document)
    records = available_levels(document)
    level = _selected_level(document, records)
    require_unlocked_level(level)
    if not level.available_for_drawing:
        raise LevelUnavailableError(tr('The active level “{}” is off or frozen. Choose a visible, thawed level.')
                                    .format(level.name))
    return level.identifier


def _selected_level(document, records):
    from unistation.levels import default_id

    obj = settings_object(document)
    identifier = getattr(obj, ACTIVE_LEVEL, None) if obj is not None else None
    lookup = {level.identifier: level for level in records}
    if identifier in lookup:
        return lookup[identifier]
    return lookup[default_id(records)]


def set_active_level(document, identifier):
    records, current = level_choices(document)
    if identifier == current.identifier:
        return
    if not any(level.identifier == identifier for level in records):
        raise PaletteError(tr('The selected level is no longer available.'))
    created = []

    def change():
        obj = settings_object(document)
        if obj is None:
            obj = _create_settings(document, created)
        if ACTIVE_LEVEL not in obj.PropertiesList:
            obj.addProperty("App::PropertyString", ACTIVE_LEVEL, GROUP, locked=True)
            obj.setEditorMode(ACTIVE_LEVEL, 1)
        setattr(obj, ACTIVE_LEVEL, identifier)

    def restore(state, original):
        _restore_settings(document, state, created, original)

    owned_change(document, tr('UniStation: active level'), change,
                 lambda: _settings_snapshot(document), restore)


def _is_by_level(value):
    return type(value) is int and value == BY_LEVEL


def _saved_sources(obj):
    if obj is None or LEVEL_SOURCES not in obj.PropertiesList:
        return 0
    mask = getattr(obj, LEVEL_SOURCES)
    if obj.getTypeIdOfProperty(LEVEL_SOURCES) != "App::PropertyInteger" or type(mask) is not int or not 0 <= mask <= ALL_SOURCES:
        raise PaletteError(tr('UniStation active attributes are damaged. Automatic repair is not performed.'))
    return mask


def _set_source(obj, bit, inherited):
    mask = _saved_sources(obj)
    updated = (mask | bit) if inherited else (mask & ~bit)
    if updated == mask:
        return
    if LEVEL_SOURCES not in obj.PropertiesList:
        obj.addProperty("App::PropertyInteger", LEVEL_SOURCES, GROUP, locked=True)
        obj.setEditorMode(LEVEL_SOURCES, 1)
    setattr(obj, LEVEL_SOURCES, updated)


def _create_settings(document, created=None):
    name = OBJECT_NAME
    if document.getObject(name) is not None:
        name = document.getUniqueObjectName(name)
    obj = document.addObject("App::FeaturePython", name)
    if created is not None and obj is not None:
        created.append((obj.Name, obj))
    if obj is None or document.getObject(obj.Name) is not obj:
        raise PaletteError(tr('Could not save UniStation active attributes.'))
    AttributesProxy(obj)
    obj.Label = "Активные атрибуты UniStation"
    obj.addProperty("App::PropertyInteger", SCHEMA, GROUP, "Версия активных атрибутов.")
    setattr(obj, SCHEMA, VERSION)
    obj.addProperty("App::PropertyIntegerConstraint", COLOR_INDEX, GROUP,
                    "Индекс цвета новых элементов UniStation: 0..255. Не меняет выделение.")
    setattr(obj, COLOR_INDEX, (DEFAULT_COLOR_INDEX, 0, 255, 1))
    _add_line_style(obj)
    _add_line_weight(obj)
    obj.setEditorMode(SCHEMA, 1)
    obj.setEditorMode(COLOR_INDEX, 1)
    view = getattr(obj, "ViewObject", None)
    if view is not None:
        AttributesViewProxy(view)
        view.Visibility = False
    return obj


def _add_line_style(obj):
    obj.addProperty("App::PropertyEnumeration", LINE_STYLE, GROUP,
                    "Штатный стиль линии новых элементов UniStation.")
    setattr(obj, LINE_STYLE, list(LINE_STYLES))
    setattr(obj, LINE_STYLE, DEFAULT_LINE_STYLE)
    obj.setEditorMode(LINE_STYLE, 1)


def _add_line_weight(obj):
    obj.addProperty("App::PropertyIntegerConstraint", LINE_WEIGHT, GROUP,
                    "Индекс толщины новых элементов UniStation: 0..31.")
    setattr(obj, LINE_WEIGHT, (DEFAULT_LINE_WEIGHT, 0, 31, 1))
    obj.setEditorMode(LINE_WEIGHT, 1)


def _saved_line_weight(obj):
    if LINE_WEIGHT not in obj.PropertiesList:
        return DEFAULT_LINE_WEIGHT
    if obj.getTypeIdOfProperty(LINE_WEIGHT) != "App::PropertyIntegerConstraint":
        raise PaletteError(tr('UniStation active line weight data is damaged.'))
    return line_weights.require_index(getattr(obj, LINE_WEIGHT))


def _saved_line_style(obj):
    if LINE_STYLE not in obj.PropertiesList:
        return DEFAULT_LINE_STYLE  # Optional additive field of schema 1.
    if (obj.getTypeIdOfProperty(LINE_STYLE) != "App::PropertyEnumeration"
            or tuple(obj.getEnumerationsOfProperty(LINE_STYLE) or ()) != LINE_STYLES):
        raise PaletteError(tr('UniStation active line style data is damaged.'))
    return _style(getattr(obj, LINE_STYLE))


def _style(value):
    if not isinstance(value, str) or value not in LINE_STYLES:
        raise PaletteError(tr('Unknown UniStation active line style.'))
    return value


def _index(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
        raise PaletteError(tr('The active color index must be an integer from 0 to 255.'))
    return value
