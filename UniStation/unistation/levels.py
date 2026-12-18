"""Draft layer membership for UniStation commands.

Membership is only ``Layer.Group``. The old ``UstnLevelTable`` and
``UstnLevelId`` values are left in place and are not read or migrated.
Opening a document does not create layers or repair properties.
"""

from dataclasses import dataclass, replace
from uuid import uuid4

from unistation.attributes import (
    COLOR_SOURCE, LINE_STYLES, STYLE_SOURCE, WEIGHT_SOURCE,
    element_level_sources, level_appearance_changes,
)
from unistation.draft_layer_storage import (
    DEFAULT as DEFAULT_PROPERTY,
    DESCRIPTION,
    DISPLAY,
    FREEZE,
    LAYER_COLOR_INDEX,
    LAYER_SCHEMA,
    LAYER_WEIGHT_INDEX,
    LOCK,
    PLOT,
    AmbiguousLayerMembership,
    DraftLayerStorageError,
    SavedAppearance,
    assign_element,
    create_layer,
    draft_type,
    membership_snapshot,
    read_layer,
    read_layers,
    require_unique_membership,
    write_layer,
    write_saved_appearance,
)
from unistation.i18n import tr
from unistation.level_visibility import (
    enforce_view_state, prepare_view_change, refresh_level_selection,
)
from unistation.line_weights import COUNT as WEIGHT_COUNT
from unistation.palette import COLOR_COUNT, colors_for_display, same_document
from unistation.line_weights import widths_for_display


DEFAULT_ID = "default"
TABLE_NAME = "UstnLevelTable"
SCHEMA = "UstnLevelSchema"
DATA = "UstnLevelData"
ELEMENT_LEVEL = "UstnLevelId"
OBSERVED = frozenset({
    DATA, SCHEMA, "Group", "Label", LAYER_SCHEMA, DESCRIPTION, DISPLAY, FREEZE,
    LOCK, PLOT, DEFAULT_PROPERTY, LAYER_COLOR_INDEX, LAYER_WEIGHT_INDEX,
})


class LevelError(ValueError):
    pass


class LevelUnavailableError(LevelError):
    pass


class LevelLockedError(LevelUnavailableError):
    pass


@dataclass(frozen=True)
class Level:
    identifier: str
    name: str
    description: str = ""
    color_index: int | None = 0
    line_style: int | None = 0
    weight_index: int | None = 0
    global_display: bool = True
    global_freeze: bool = False
    locked: bool = False
    plot: bool = True
    default: bool = False
    # Native Draft values. Indexed layers keep these absent so saved records
    # still compare equal to the levels the manager edits.
    line_color: tuple | None = None
    line_width: float | None = None

    @property
    def available_for_drawing(self):
        return self.global_display and not self.global_freeze


DEFAULT_LEVEL = Level(DEFAULT_ID, "Default", default=True)


def service_default_level(records):
    """Virtual default row. An existing Draft label ``Default`` is left alone.

    The same label is used by the level list and by the write that creates
    the marked layer. The row identifier stays ``DEFAULT_ID``.
    """
    used = {level.name.strip().casefold() for level in (records or ())}
    label = "Default"
    suffix = 2
    while label.casefold() in used:
        label = "Default {}".format(suffix)
        suffix += 1
    return Level(DEFAULT_ID, label, default=True)


@dataclass(frozen=True)
class ElementCapture:
    """View and saved appearance taken before a Draft Group change."""

    saved: SavedAppearance
    color: tuple | None = None
    style: str | None = None
    width: float | None = None
    visibility: bool | None = None
    selectable: object = None
    # Native fields Draft Layer copies onto a member. They are not saved
    # as UniStation data; the capture only restores the current view.
    shape_appearance: tuple | None = None
    point_color: tuple | None = None
    text_color: tuple | None = None
    point_size: float | None = None


def new_level(names):
    used = {name.strip().casefold() for name in names}
    number = 1
    while True:
        name = tr('Level {}').format(number)
        if name.casefold() not in used:
            return Level(uuid4().hex, name)
        number += 1


def validate_name(name, used):
    if not isinstance(name, str) or not name.strip():
        raise LevelError(tr('Each level must have a name.'))
    name = name.strip()
    if name.casefold() in used:
        raise LevelError(tr('Level names must be unique: {}').format(name))
    return name


def membership(document):
    """One Group pass for the caller to reuse for every element in the operation."""
    try:
        return membership_snapshot(document)
    except DraftLayerStorageError as exc:
        raise LevelError(str(exc)) from exc


def read_table(document):
    """Return ``(membership, levels)`` without creating or repairing anything.

    ``(None, None)`` means the document has no Draft layer. An old level table
    is ignored and is not removed.
    """
    same_document(document)
    try:
        records = tuple(_level_from_snapshot(record) for record in read_layers(document))
        if not records:
            return None, None
        _reject_duplicate_defaults(records)
        return membership(document).by_layer, records
    except DraftLayerStorageError as exc:
        raise LevelError(str(exc)) from exc


def available_levels(document):
    """Real layers, plus one virtual Default when the document has no mark.

    The virtual row exists only in memory. Reading does not create an object,
    and its identifier is never looked up with ``getObject``.
    """
    records = read_table(document)[1] or ()
    if any(level.default for level in records):
        return records
    if any(level.identifier == DEFAULT_ID for level in records):
        return records
    return (service_default_level(records),) + tuple(records)


def default_id(levels):
    """Return the only marked default, or the in-memory default when no layer exists."""
    levels = tuple(levels)
    marked = [level.identifier for level in levels if level.default]
    if len(marked) == 1:
        return marked[0]
    if not levels:
        return DEFAULT_ID
    if len(marked) > 1:
        raise LevelError(tr('The document has more than one default layer.'))
    raise LevelError(tr('The document needs exactly one default layer.'))


def _logical_default(levels):
    try:
        return default_id(levels)
    except LevelError:
        return DEFAULT_ID


def element_level_id(obj, membership_snapshot=None):
    """Return the layer Name, or None when the element is in no Draft layer."""
    document = getattr(obj, "Document", None)
    if document is None:
        return None
    snapshot = membership_snapshot if membership_snapshot is not None else membership(document)
    try:
        return require_unique_membership(snapshot, obj.Name)
    except AmbiguousLayerMembership as exc:
        raise LevelError(tr('{} belongs to more than one layer.').format(obj.Label)) from exc


def level_for_element(obj, by_id, membership_snapshot=None):
    identifier = element_level_id(obj, membership_snapshot)
    if identifier is None:
        identifier = _logical_default(by_id.values())
    level = by_id.get(identifier)
    if level is None and identifier == DEFAULT_ID:
        return service_default_level(by_id.values())
    return level


def is_level_element(obj):
    """Geometry managed by UniStation, or an element already placed in a layer."""
    return obj.isDerivedFrom("Part::Feature") or element_level_id(obj) is not None


def require_editable_elements(objects, by_id):
    objects = tuple(objects)
    if not objects or not any(level.locked for level in by_id.values()):
        return
    snapshot = membership(objects[0].Document)
    for obj in objects:
        if not (obj.isDerivedFrom("Part::Feature") or snapshot.layers_for(obj.Name)):
            continue
        level = level_for_element(obj, by_id, snapshot)
        if level is not None and level.locked:
            raise LevelLockedError(tr('Object “{}” is on locked level “{}”. Unlock the level to edit it.')
                                   .format(obj.Label, level.name))


def require_unlocked_level(level):
    if level.locked:
        raise LevelLockedError(tr('Level “{}” is locked. Unlock it or choose an unlocked level.')
                               .format(level.name))


def used_level_ids(document):
    snapshot = membership(document)
    return {identifier for identifier, members in snapshot.by_layer if members}


def capture_element(obj):
    """Read the view before Draft adds the element to a layer."""
    from unistation.draft_layer_storage import read_saved_appearance

    saved = read_saved_appearance(obj)
    view = getattr(obj, "ViewObject", None)
    if view is None:
        return ElementCapture(saved)
    props = view.PropertiesList
    color = tuple(view.LineColor)[:3] if "LineColor" in props else None
    style = view.DrawStyle if "DrawStyle" in props else None
    width = float(view.LineWidth) if "LineWidth" in props else None
    visible = bool(view.Visibility) if "Visibility" in props else None
    selectable = getattr(view, "Selectable", None)
    shape = tuple(view.ShapeAppearance) if "ShapeAppearance" in props else None
    point_color = tuple(view.PointColor) if "PointColor" in props else None
    text_color = tuple(view.TextColor) if "TextColor" in props else None
    point_size = float(view.PointSize) if "PointSize" in props else None
    return ElementCapture(
        saved, color, style, width, visible, selectable,
        shape, point_color, text_color, point_size,
    )


def finish_membership(document, obj, identifier, capture, sources, edited=0):
    """Keep saved own values, then let Draft update Group, then restore the view.

    ``capture`` is the view from before this call. An existing saved field
    wins over that view unless ``edited`` names the field. ``edited`` bits
    use the same masks as ``sources``. By-layer does not copy the layer
    appearance into the saved record. The virtual Default identifier is
    created here, inside the caller's transaction, and is not fetched by name.
    """
    if identifier == DEFAULT_ID:
        identifier = ensure_default_layer(document).Name
    _persist_explicit(obj, capture, sources, edited)
    layer = None
    if identifier:
        layer = document.getObject(identifier)
        if layer is None or draft_type(layer) != "Layer":
            raise LevelError(tr('The selected level is no longer available.'))
        if element_level_id(obj) != identifier:
            assign_element(layer, obj)
    _restore_view(obj, capture, sources, layer, prefer_saved=True)


def restore_membership(document, snapshot):
    """Put Group lists back after an Undo-off failure, before restoring views."""
    current = membership(document)
    names = {name for _layer, members in snapshot.by_layer for name in members}
    names.update(name for _layer, members in current.by_layer for name in members)
    for name in names:
        obj = document.getObject(name)
        if obj is None or draft_type(obj) == "Layer":
            continue
        previous = require_unique_membership(snapshot, name)
        now = require_unique_membership(current, name)
        if previous == now:
            continue
        if previous is None:
            if now is not None:
                _release(document.getObject(now), obj)
        else:
            target = document.getObject(previous)
            if target is not None:
                assign_element(target, obj)


def refresh_managed_colors(document, colors):
    """Update indexed managed layers and inherited colors. Explicit RGB stays put."""
    explicit = []
    held = []
    for obj in document.Objects:
        if draft_type(obj) == "Layer" or not _has_view(obj):
            continue
        capture = capture_element(obj)
        held.append((obj, capture))
        if element_level_sources(obj) & COLOR_SOURCE:
            continue
        from unistation.palette import MODE_INDEX, _color_mode
        if _color_mode(obj) == MODE_INDEX:
            continue
        explicit.append((obj, capture.color))
    for record in read_layers(document):
        if not record.managed or record.color_index is None:
            continue
        layer = document.getObject(record.identifier)
        if getattr(layer, "ViewObject", None) is None:
            continue
        write_layer(
            layer,
            description=record.description,
            color_index=record.color_index,
            weight_index=record.weight_index,
            line_style=record.line_style,
            line_color=tuple(colors[record.color_index]),
            display=record.display,
            freeze=record.freeze,
            locked=record.locked,
            plot=record.plot,
            default=record.default,
        )
    for obj, color in explicit:
        if color is not None and tuple(obj.ViewObject.LineColor)[:3] != color:
            obj.ViewObject.LineColor = color
    for obj, capture in held:
        _restore_extra(obj.ViewObject, capture)


def refresh_managed_weights(document, widths):
    """Update indexed managed layers and inherited widths. Explicit widths stay put."""
    snapshot = membership(document)
    records = read_table(document)[1] or ()
    by_id = {level.identifier: level for level in records}
    explicit = []
    held = []
    for obj in document.Objects:
        if draft_type(obj) == "Layer" or not _has_view(obj):
            continue
        capture = capture_element(obj)
        held.append((obj, capture))
        if not (element_level_sources(obj) & WEIGHT_SOURCE):
            explicit.append((obj, capture.width))
    for record in read_layers(document):
        if not record.managed or record.weight_index is None:
            continue
        layer = document.getObject(record.identifier)
        if getattr(layer, "ViewObject", None) is None:
            continue
        write_layer(
            layer,
            description=record.description,
            color_index=record.color_index,
            weight_index=record.weight_index,
            line_style=record.line_style,
            line_width=float(widths[record.weight_index]),
            display=record.display,
            freeze=record.freeze,
            locked=record.locked,
            plot=record.plot,
            default=record.default,
        )
    for obj, width in explicit:
        if width is not None and float(obj.ViewObject.LineWidth) != width:
            obj.ViewObject.LineWidth = width
    if by_id:
        fallback = _logical_default(by_id.values())
        for obj in document.Objects:
            if draft_type(obj) == "Layer" or not _has_view(obj):
                continue
            if not (element_level_sources(obj) & WEIGHT_SOURCE):
                continue
            identifier = element_level_id(obj, snapshot) or fallback
            level = by_id.get(identifier)
            if level is not None and level.weight_index is not None:
                obj.ViewObject.LineWidth = float(widths[level.weight_index])
    for obj, capture in held:
        _restore_extra(obj.ViewObject, capture)


def assign_elements(document, baseline, objects, identifier):
    """Move every requested element in one transaction and restore its own view."""
    same_document(document)
    token, records = read_table(document)
    if token != baseline[0] or records != baseline[1]:
        raise LevelError(tr('The level table changed. Reopen the assignment dialog.'))
    stored = records or ()
    by_id = {level.identifier: level for level in stored}
    if identifier == DEFAULT_ID and not any(level.default for level in stored):
        target = service_default_level(stored)
    else:
        target = by_id.get(identifier)
    if target is None:
        raise LevelError(tr('The selected level is no longer available.'))
    if document.HasPendingTransaction:
        raise LevelError(tr('Finish the current task first.'))
    snapshot = membership(document)
    changes = []
    for obj in objects:
        if obj.Document is not document or document.getObject(obj.Name) is not obj:
            raise LevelError(tr('The selected objects or document changed'))
        saved = element_level_id(obj, snapshot)
        if saved != identifier:
            changes.append((obj, saved))
    if not changes:
        return
    require_editable_elements((obj for obj, _saved in changes), by_id)
    require_unlocked_level(target)
    inherited = []
    for obj, saved in changes:
        sources = element_level_sources(obj)
        if sources and (saved or _logical_default(stored)) != identifier:
            inherited.append((obj, target, sources))
    appearance = level_appearance_changes(document, inherited)
    view_changes = [change for obj, _saved in changes
                    if (change := prepare_view_change(obj, target.available_for_drawing,
                                                     target.global_freeze)) is not None]
    captures = [(obj, saved, capture_element(obj), element_level_sources(obj))
                for obj, saved in changes]
    undo_enabled = bool(document.UndoMode)
    before = {obj.Name for obj in document.Objects} if not undo_enabled else None
    # Undo off does not create a document transaction. openTransaction only
    # stores an application id, and commit/abort leave it in place
    # (Document.cpp, AutoTransaction.cpp). The next edit in a document with
    # Undo on adopts that id. This operation restores its own writes.
    try:
        if undo_enabled:
            document.openTransaction(tr('UniStation: assign level'))
        for obj, _saved, capture, sources in captures:
            finish_membership(document, obj, identifier, capture, sources)
        for change in appearance:
            change.apply()
        for change in view_changes:
            change.apply()
        if undo_enabled:
            document.commitTransaction()
    except Exception:
        if undo_enabled:
            document.abortTransaction()
        if not undo_enabled:
            restore_membership(document, snapshot)
            for obj, _saved, capture, _sources in reversed(captures):
                _persist_saved(obj, capture.saved)
                _restore_view(obj, capture, 0, None, prefer_saved=False)
            for change in reversed(view_changes):
                change.restore()
            for change in reversed(appearance):
                change.restore()
            _remove_created(document, before)
        raise
    if view_changes:
        refresh_level_selection(document, (change.obj for change in view_changes))


def save_table(document, baseline, levels):
    """Create, update, and remove Draft layers in one undoable operation.

    Returns a map from each temporary editor identifier to the Name assigned
    by ``Draft.make_layer``. That Name is read-only and is not written here.
    """
    same_document(document)
    token, previous = read_table(document)
    if token != baseline[0] or previous != baseline[1]:
        raise LevelError(tr('The level table changed. Reopen the Level Manager to continue.'))
    _validate(levels, previous)
    if previous == levels:
        return {}
    remaining = {level.identifier for level in levels}
    removed = [level for level in (previous or ()) if level.identifier not in remaining]
    if removed:
        used = used_level_ids(document)
        for level in removed:
            if level.default:
                raise LevelError(tr('The level table must contain one default level.'))
            if level.identifier in used:
                raise LevelError(tr('Cannot remove a level assigned to elements: {}').format(level.name))
    if document.HasPendingTransaction:
        raise LevelError(tr('Finish the current task first.'))
    if removed and document.Recomputing:
        raise LevelError(tr('The document is recomputing. Finish that operation before removing a level.'))
    appearance = _edited_level_appearance(document, previous, levels)
    view_changes = _edited_level_visibility(document, previous, levels)
    _palette, colors = colors_for_display(document)
    _weights, widths = widths_for_display(document)
    snapshot = membership(document)
    captures = _member_captures(document, snapshot)
    original_mode = int(document.UndoMode)
    # Document::setUndoMode(0) calls clearUndos(), which commits a transaction
    # that is still open. Abort while Undo is on, then return to mode 0.
    temporary_undo = bool(removed) and original_mode == 0
    manual_rollback = original_mode == 0 and not temporary_undo
    known = {level.identifier for level in (previous or ())}
    before = {obj.Name for obj in document.Objects}
    previous_state = {level.identifier: _layer_state(document.getObject(level.identifier))
                      for level in (previous or ())}
    created = []
    assigned = {}
    try:
        if temporary_undo:
            document.UndoMode = 1
        try:
            # Removal still uses a real document transaction: Undo is turned
            # on first, so _checkTransaction creates it and commit closes the
            # application id. Other Undo-off edits compensate themselves and
            # must not call openTransaction. With Undo off that call only
            # stores an application id, and commit/abort do not clear it.
            if not manual_rollback:
                document.openTransaction(tr('UniStation: edit levels'))
            for level in levels:
                if level.identifier in known:
                    _write_existing(document, level, colors, widths)
                else:
                    name = _create_level(document, level, colors, widths, created)
                    assigned[level.identifier] = name
                    created.append(name)
            _restore_captures(document, captures)
            for change in appearance:
                change.apply()
            for change in view_changes:
                change.apply()
            for level in removed:
                _delete_level(document, level.identifier)
            if not manual_rollback:
                document.commitTransaction()
        except Exception:
            if not manual_rollback:
                document.abortTransaction()
            if manual_rollback:
                for identifier, state in previous_state.items():
                    layer = document.getObject(identifier)
                    if layer is not None:
                        _restore_layer_state(layer, state)
                _restore_captures(document, captures)
                for change in reversed(view_changes):
                    change.restore()
                for change in reversed(appearance):
                    change.restore()
                _remove_created(document, before)
            raise
    finally:
        # A write may have created the lazy transaction after open.
        # setUndoMode(0) would commit it, so abort first if it is still open.
        if document.HasPendingTransaction:
            document.abortTransaction()
        if int(document.UndoMode) != original_mode:
            document.UndoMode = original_mode
    if view_changes:
        refresh_level_selection(document, (change.obj for change in view_changes))
    return assigned


def _validate(levels, previous):
    identifiers = set()
    previous_names = {}
    for level in previous or ():
        previous_names.setdefault(level.name.strip().casefold(), set()).add(level.identifier)
    seen = {}
    marked = 0
    for level in levels:
        identifier = level.identifier
        if not isinstance(identifier, str) or not identifier or identifier in identifiers:
            raise LevelError(tr('The level table contains an invalid or duplicate identifier.'))
        identifiers.add(identifier)
        if not isinstance(level.name, str) or not level.name.strip():
            raise LevelError(tr('Each level must have a name.'))
        seen.setdefault(level.name.strip().casefold(), []).append((identifier, level.name.strip()))
        if not isinstance(level.description, str):
            raise LevelError(tr('The level table contains an invalid description.'))
        for value, limit in ((level.color_index, COLOR_COUNT),
                             (level.line_style, len(LINE_STYLES)),
                             (level.weight_index, WEIGHT_COUNT)):
            if value is None:
                continue
            if type(value) is not int or not 0 <= value < limit:
                raise LevelError(tr('A level has an invalid color, line style, or line weight index.'))
        if not all(type(flag) is bool for flag in
                   (level.global_display, level.global_freeze, level.locked, level.plot, level.default)):
            raise LevelError(tr('The level table contains an invalid flag.'))
        if level.default:
            marked += 1
    for key, identifiers_for_name in seen.items():
        if len(identifiers_for_name) == 1:
            continue
        prior = previous_names.get(key, set())
        if not all(identifier in prior for identifier, _name in identifiers_for_name):
            raise LevelError(tr('Level names must be unique: {}').format(identifiers_for_name[0][1]))
    if marked != 1:
        raise LevelError(tr('The level table must contain one default level.'))


def _reject_duplicate_defaults(records):
    if sum(level.default for level in records) > 1:
        raise LevelError(tr('The document has more than one default layer.'))


def _level_from_snapshot(record):
    style = LINE_STYLES.index(record.line_style) if record.line_style in LINE_STYLES else None
    display = True if record.display is None else bool(record.display)
    return Level(
        identifier=record.identifier,
        name=record.label,
        description=record.description,
        color_index=record.color_index,
        line_style=style,
        weight_index=record.weight_index,
        global_display=display,
        global_freeze=bool(record.freeze),
        locked=bool(record.locked),
        plot=bool(record.plot),
        default=bool(record.default),
        line_color=None if record.color_index is not None else record.line_color,
        line_width=None if record.weight_index is not None else record.line_width,
    )


def _arguments(level, colors, widths):
    style = None if level.line_style is None else LINE_STYLES[level.line_style]
    if level.color_index is None:
        color = level.line_color
    else:
        color = tuple(colors[level.color_index])
    if level.weight_index is None:
        width = level.line_width
    else:
        width = float(widths[level.weight_index])
    return {
        "description": level.description,
        "color_index": level.color_index,
        "weight_index": level.weight_index,
        "line_style": style,
        "line_color": color,
        "line_width": width,
        "display": level.global_display,
        "freeze": level.global_freeze,
        "locked": level.locked,
        "plot": level.plot,
        "default": level.default,
    }


def _delete_level(document, identifier):
    """Remove one layer and require its Name to be gone before commit."""
    if document.getObject(identifier) is None:
        return
    document.removeObject(identifier)
    if document.getObject(identifier) is not None:
        raise LevelError(tr('The level {} is still in the document and was not removed.').format(identifier))


def _write_existing(document, level, colors, widths):
    layer = document.getObject(level.identifier)
    if layer is None or draft_type(layer) != "Layer":
        raise LevelError(tr('The selected level is no longer available.'))
    write_layer(layer, **_arguments(level, colors, widths))
    if layer.Label != level.name:
        layer.Label = level.name


def _create_level(document, level, colors, widths, created):
    """Create a layer and return the Name assigned by Draft. Name is not written."""
    known = {obj.Name for obj in document.Objects}
    try:
        layer = create_layer(level.name, **_arguments(level, colors, widths))
        if layer is None or draft_type(layer) != "Layer":
            raise LevelError(tr('The selected level is no longer available.'))
        if layer.Label != level.name:
            layer.Label = level.name
        return layer.Name
    except Exception:
        created.extend(obj.Name for obj in document.Objects if obj.Name not in known)
        raise


def ensure_default_layer(document):
    """Create the marked default layer when a write needs it.

    A plain Draft document keeps the virtual Default until this call.
    The new object's Name comes from ``Draft.make_layer``.
    """
    records = read_table(document)[1] or ()
    for record in records:
        if not record.default:
            continue
        layer = document.getObject(record.identifier)
        if layer is not None and draft_type(layer) == "Layer":
            return layer
    _palette, colors = colors_for_display(document)
    _weights, widths = widths_for_display(document)
    created = []
    name = _create_level(document, service_default_level(records), colors, widths, created)
    layer = document.getObject(name)
    if layer is None:
        raise LevelError(tr('The selected level is no longer available.'))
    return layer


def _edited_level_appearance(document, previous, records):
    old = {level.identifier: level for level in (previous or ())}
    edits = {}
    for level in records:
        prior = old.get(level.identifier)
        if prior is None:
            continue
        mask = ((COLOR_SOURCE if prior.color_index != level.color_index else 0)
                | (STYLE_SOURCE if prior.line_style != level.line_style else 0)
                | (WEIGHT_SOURCE if prior.weight_index != level.weight_index else 0))
        if mask:
            edits[level.identifier] = level, mask
    if not edits:
        return []
    snapshot = membership(document)
    inherited = []
    fallback = _logical_default(records)
    for obj in document.Objects:
        if draft_type(obj) == "Layer":
            continue
        sources = element_level_sources(obj)
        if not sources:
            continue
        edit = edits.get(element_level_id(obj, snapshot) or fallback)
        if edit is not None:
            level, changed = edit
            if sources & changed:
                inherited.append((obj, level, sources & changed))
    return level_appearance_changes(document, inherited)


def _edited_level_visibility(document, previous, records):
    old = {level.identifier: (level.available_for_drawing, level.global_freeze)
           for level in (previous or ())}
    edits = {}
    for level in records:
        flags = level.available_for_drawing, level.global_freeze
        if old.get(level.identifier, (True, False)) != flags:
            edits[level.identifier] = flags
    if not edits:
        return []
    snapshot = membership(document)
    fallback = _logical_default(records)
    changes = []
    for obj in document.Objects:
        if draft_type(obj) == "Layer" or not obj.isDerivedFrom("Part::Feature"):
            continue
        flags = edits.get(element_level_id(obj, snapshot) or fallback)
        if flags is not None:
            change = prepare_view_change(obj, *flags)
            if change is not None:
                changes.append(change)
    return changes


def _member_captures(document, snapshot):
    captures = []
    for _identifier, members in snapshot.by_layer:
        for name in members:
            obj = document.getObject(name)
            if obj is not None and draft_type(obj) != "Layer":
                captures.append((name, capture_element(obj)))
    return captures


def _restore_captures(document, captures):
    for name, capture in captures:
        obj = document.getObject(name)
        if obj is not None:
            _restore_view(obj, capture, 0, None, prefer_saved=False)


def _persist_explicit(obj, capture, sources, edited):
    """Keep an existing saved field unless this command edits that field.

    A missing saved field may be initialized from the element's own index,
    or from the captured view when there is no index. By-layer leaves the
    saved field unchanged, including when it is still absent.
    """
    saved = capture.saved
    color = saved.color
    style = saved.style
    width = saved.width
    if not (sources & COLOR_SOURCE):
        color = _explicit_color(obj, capture, edited)
    if not (sources & STYLE_SOURCE):
        style = _explicit_style(capture, edited)
    if not (sources & WEIGHT_SOURCE):
        width = _explicit_width(obj, capture, edited)
    _persist_saved(obj, replace(saved, color=color, style=style, width=width))


def _explicit_color(obj, capture, edited):
    if edited & COLOR_SOURCE and capture.color is not None:
        return _bytes(capture.color)
    if capture.saved.color is not None:
        return capture.saved.color
    indexed = _indexed_color(obj)
    if indexed is not None:
        return indexed
    if capture.color is not None:
        return _bytes(capture.color)
    return None


def _explicit_style(capture, edited):
    if edited & STYLE_SOURCE and capture.style in LINE_STYLES:
        return capture.style
    if capture.saved.style is not None:
        return capture.saved.style
    if capture.style in LINE_STYLES:
        return capture.style
    return None


def _explicit_width(obj, capture, edited):
    if edited & WEIGHT_SOURCE and capture.width is not None:
        return float(capture.width)
    if capture.saved.width is not None:
        return capture.saved.width
    indexed = _indexed_width(obj)
    if indexed is not None:
        return indexed
    if capture.width is not None:
        return float(capture.width)
    return None


def _indexed_color(obj):
    from unistation.palette import MODE_INDEX, _color_mode, _require_index

    if _color_mode(obj) != MODE_INDEX:
        return None
    _table, colors = colors_for_display(obj.Document)
    return tuple(colors[_require_index(obj)])


def _indexed_width(obj):
    from unistation.line_weights import INDEX

    if INDEX not in getattr(obj, "PropertiesList", ()):
        return None
    if obj.getTypeIdOfProperty(INDEX) != "App::PropertyIntegerConstraint":
        return None
    value = getattr(obj, INDEX)
    if isinstance(value, (list, tuple)):
        value = value[0]
    _table, widths = widths_for_display(obj.Document)
    return float(widths[int(value)])


def restore_captured_view(obj, capture):
    """Restore the view taken before Group changed it. Saved data stays put."""
    _restore_view(obj, capture, 0, None, prefer_saved=False)


def restore_captured_extras(obj, capture):
    """Put back the extra view fields Draft rewrites when LineColor changes."""
    view = getattr(obj, "ViewObject", None)
    if view is not None:
        _restore_extra(view, capture)


def _persist_saved(obj, appearance):
    from unistation.draft_layer_storage import read_saved_appearance

    if appearance != read_saved_appearance(obj):
        write_saved_appearance(obj, appearance)


def _restore_view(obj, capture, sources, layer, prefer_saved=False):
    view = getattr(obj, "ViewObject", None)
    if view is None:
        return
    snapshot = read_layer(layer) if layer is not None else None
    saved = capture.saved
    if prefer_saved:
        from unistation.draft_layer_storage import read_saved_appearance
        saved = read_saved_appearance(obj)
    # A live own index uses the current table. The saved direct value stays
    # untouched and is used only when that index is absent.
    indexed_color = _indexed_color(obj) if prefer_saved and not (sources & COLOR_SOURCE) else None
    indexed_width = _indexed_width(obj) if prefer_saved and not (sources & WEIGHT_SOURCE) else None
    if sources & COLOR_SOURCE and snapshot is not None and snapshot.line_color is not None:
        view.LineColor = _unit(snapshot.line_color)
    elif prefer_saved and indexed_color is not None and "LineColor" in view.PropertiesList:
        view.LineColor = _unit(indexed_color)
    elif prefer_saved and saved.color is not None and "LineColor" in view.PropertiesList:
        view.LineColor = _unit(saved.color)
    elif capture.color is not None and "LineColor" in view.PropertiesList:
        view.LineColor = capture.color
    if sources & STYLE_SOURCE and snapshot is not None and snapshot.line_style:
        view.DrawStyle = snapshot.line_style
    elif prefer_saved and saved.style in LINE_STYLES and "DrawStyle" in view.PropertiesList:
        view.DrawStyle = saved.style
    elif capture.style is not None and "DrawStyle" in view.PropertiesList:
        view.DrawStyle = capture.style
    if sources & WEIGHT_SOURCE and snapshot is not None and snapshot.line_width is not None:
        view.LineWidth = snapshot.line_width
    elif prefer_saved and indexed_width is not None and "LineWidth" in view.PropertiesList:
        view.LineWidth = indexed_width
    elif prefer_saved and saved.width is not None and "LineWidth" in view.PropertiesList:
        view.LineWidth = saved.width
    elif capture.width is not None and "LineWidth" in view.PropertiesList:
        view.LineWidth = capture.width
    if capture.visibility is not None and view.Visibility != capture.visibility:
        view.Visibility = capture.visibility
    selectable = getattr(view, "Selectable", None)
    if capture.selectable is not None and selectable is not None and selectable != capture.selectable:
        view.Selectable = capture.selectable
    _restore_extra(view, capture)
    enforce_view_state(obj)


def _restore_extra(view, capture):
    """Put back Draft fields that are not UniStation by-layer attributes."""
    if view is None:
        return
    props = view.PropertiesList
    if capture.shape_appearance is not None and "ShapeAppearance" in props:
        view.ShapeAppearance = capture.shape_appearance
    if capture.point_color is not None and "PointColor" in props:
        view.PointColor = capture.point_color
    if capture.text_color is not None and "TextColor" in props:
        view.TextColor = capture.text_color
    if capture.point_size is not None and "PointSize" in props:
        view.PointSize = capture.point_size


_MANAGED_LAYER_PROPERTIES = (
    LAYER_SCHEMA, DESCRIPTION, LAYER_COLOR_INDEX, LAYER_WEIGHT_INDEX,
    DISPLAY, FREEZE, LOCK, PLOT, DEFAULT_PROPERTY,
)


def _layer_state(layer):
    """Properties and view that a plain Draft layer may not have had."""
    model_props = tuple(
        (name, layer.getTypeIdOfProperty(name), getattr(layer, name))
        for name in _MANAGED_LAYER_PROPERTIES if name in layer.PropertiesList
    )
    view = getattr(layer, "ViewObject", None)
    visual = None
    if view is not None:
        view_props = view.PropertiesList
        visual = (
            tuple(view.LineColor)[:3] if "LineColor" in view_props else None,
            view.DrawStyle if "DrawStyle" in view_props else None,
            float(view.LineWidth) if "LineWidth" in view_props else None,
            tuple(view.ShapeAppearance) if "ShapeAppearance" in view_props else None,
            tuple(view.PointColor) if "PointColor" in view_props else None,
            tuple(view.TextColor) if "TextColor" in view_props else None,
            float(view.PointSize) if "PointSize" in view_props else None,
        )
    return layer.Label, model_props, visual


def _restore_layer_state(layer, state):
    label, props, visual = state
    present = set()
    for name, kind, value in props:
        present.add(name)
        if name not in layer.PropertiesList:
            layer.addProperty(kind, name, "UniStation", "")
        if getattr(layer, name) != value:
            setattr(layer, name, value)
    for name in _MANAGED_LAYER_PROPERTIES:
        if name not in present and name in layer.PropertiesList:
            layer.removeProperty(name)
    if layer.Label != label:
        layer.Label = label
    view = getattr(layer, "ViewObject", None)
    if view is None or visual is None:
        return
    color, style, width, shape, point_color, text_color, point_size = visual
    view_props = view.PropertiesList
    if color is not None and "LineColor" in view_props:
        view.LineColor = color
    if style is not None and "DrawStyle" in view_props:
        view.DrawStyle = style
    if width is not None and "LineWidth" in view_props:
        view.LineWidth = width
    if shape is not None and "ShapeAppearance" in view_props:
        view.ShapeAppearance = shape
    if point_color is not None and "PointColor" in view_props:
        view.PointColor = point_color
    if text_color is not None and "TextColor" in view_props:
        view.TextColor = text_color
    if point_size is not None and "PointSize" in view_props:
        view.PointSize = point_size


def _remove_created(document, before):
    """Remove objects this operation added. Layers go before the container."""
    fresh = [obj for obj in list(document.Objects) if obj.Name not in before]
    fresh.sort(key=lambda obj: draft_type(obj) != "Layer")
    for obj in fresh:
        if document.getObject(obj.Name) is not None:
            document.removeObject(obj.Name)


def _release(layer, element):
    if layer is None:
        return
    remove = getattr(getattr(layer, "Proxy", None), "removeObject", None)
    if remove is None:
        raise LevelError(tr('Draft layer {} has no addObject').format(getattr(layer, "Label", "")))
    remove(layer, element)


def _has_view(obj):
    view = getattr(obj, "ViewObject", None)
    return view is not None and "LineColor" in getattr(view, "PropertiesList", ())


def _bytes(color):
    return tuple(max(0, min(255, int(round(float(channel) * 255.0)))) for channel in color[:3])


def _unit(color):
    return tuple(channel / 255.0 for channel in color[:3])
