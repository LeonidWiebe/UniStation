"""Storage for Draft layers and saved own element appearance.

A snapshot is the whole stored record. ``None`` means the value is absent;
zero, black, and ``Solid`` are stored values. Reading never creates or
repairs properties. Membership comes only from ``Layer.Group``, in one pass.
``ViewObject`` and ``UstnElementByLevel`` are not sources of saved own
appearance. This module does not choose the active layer.

``create_layer``, ``write_layer``, ``assign_element``, and
``write_saved_appearance`` mutate the document and leave the transaction,
Freeze/Lock checks, and Undo rollback to the caller. They do not wrap or
replace Draft methods.
"""

from dataclasses import dataclass
from math import isfinite

from unistation.i18n import tr


SCHEMA_VERSION = 1
COLOR_COUNT = 256
WEIGHT_COUNT = 32
LINE_STYLES = ("Solid", "Dashed", "Dotted", "Dashdot")
PROPERTY_GROUP = "UniStation"

LAYER_SCHEMA = "UstnLayerSchema"
DESCRIPTION = "UstnDescription"
LAYER_COLOR_INDEX = "UstnColorIndex"
LAYER_WEIGHT_INDEX = "UstnLineWeightIndex"
FREEZE = "UstnFreeze"
DISPLAY = "UstnGlobalDisplay"
LOCK = "UstnLock"
PLOT = "UstnPlot"
DEFAULT = "UstnDefault"
SAVED_COLOR = ("UstnSavedColorR", "UstnSavedColorG", "UstnSavedColorB")
SAVED_STYLE = "UstnSavedDrawStyle"
SAVED_WIDTH = "UstnSavedLineWidth"

# Element properties this module must not create or change.
UNTOUCHED_ELEMENT_PROPERTIES = (
    "UstnColorMode",
    "UstnColorIndex",
    "UstnLineWeightIndex",
    "UstnElementByLevel",
    "UstnLevelId",
)

# Draft copies these onto an element when it joins a layer, and again when a
# matching old value changes. The caller restores owned display and visibility.
DRAFT_GROUP_VIEW_PROPERTIES = (
    "LineColor",
    "ShapeAppearance",
    "LineWidth",
    "DrawStyle",
    "Visibility",
)

_LAYER_TYPES = {
    LAYER_SCHEMA: "App::PropertyInteger",
    DESCRIPTION: "App::PropertyString",
    LAYER_COLOR_INDEX: "App::PropertyInteger",
    LAYER_WEIGHT_INDEX: "App::PropertyInteger",
    FREEZE: "App::PropertyBool",
    DISPLAY: "App::PropertyBool",
    LOCK: "App::PropertyBool",
    PLOT: "App::PropertyBool",
    DEFAULT: "App::PropertyBool",
}
_REQUIRED_LAYER = (DESCRIPTION, FREEZE, LOCK, PLOT, DEFAULT)
_PROPERTY_DOCS = {
    LAYER_SCHEMA: "UniStation layer field version",
    DESCRIPTION: "Layer description",
    LAYER_COLOR_INDEX: "Palette index for the layer color",
    LAYER_WEIGHT_INDEX: "Line weight index for the layer",
    FREEZE: "Freeze is independent from Draft display",
    DISPLAY: "UniStation global display state",
    LOCK: "Lock owned by UniStation",
    PLOT: "Plot owned by UniStation",
    DEFAULT: "Default layer flag",
    SAVED_COLOR[0]: "Saved own red channel, 0 to 255",
    SAVED_COLOR[1]: "Saved own green channel, 0 to 255",
    SAVED_COLOR[2]: "Saved own blue channel, 0 to 255",
    SAVED_STYLE: "Saved own line style",
    SAVED_WIDTH: "Saved own line width",
}


class DraftLayerStorageError(ValueError):
    """The stored record is missing, damaged, or the request is invalid."""


class AmbiguousLayerMembership(DraftLayerStorageError):
    """An element is listed in more than one Draft layer Group."""

    def __init__(self, element_name, layer_names):
        self.element_name = element_name
        self.layer_names = tuple(layer_names)
        super().__init__(tr(
            "Element {} belongs to more than one Draft layer: {}"
        ).format(element_name, ", ".join(self.layer_names)))


@dataclass(frozen=True)
class LayerSnapshot:
    """One Draft layer. ``identifier`` is ``Name``; ``label`` may repeat."""

    identifier: str
    label: str
    description: str
    color_index: int | None
    color_source: str
    line_color: tuple | None
    line_style: str | None
    weight_index: int | None
    weight_source: str
    line_width: float | None
    display: bool | None
    freeze: bool
    locked: bool
    plot: bool
    default: bool
    managed: bool


@dataclass(frozen=True)
class MembershipSnapshot:
    """Group members and their inverse membership index for one operation."""

    by_layer: tuple
    _by_element: dict[str, tuple[str, ...]]

    def layers_for(self, element_name):
        return self._by_element.get(element_name, ())


@dataclass(frozen=True)
class SavedAppearance:
    """Own appearance stored on the element. ``None`` is not taken from the view."""

    color: tuple | None = None
    style: str | None = None
    width: float | None = None


def draft_type(obj):
    """Return the Draft object type.

    FreeCAD uses ``draftutils.utils.get_type``. Without FreeCAD, a scripted
    object uses that function's ``Proxy.Type`` rule.
    """
    try:
        from draftutils.utils import get_type
    except ImportError:
        return _scripted_type(obj)
    return get_type(obj)


def read_layers(document):
    """Return every Draft layer. Reading does not add or repair properties."""
    return tuple(
        read_layer(obj)
        for obj in document.Objects
        if draft_type(obj) == "Layer"
    )


def read_layer(layer):
    """Return one layer snapshot. A damaged UniStation field set is left unchanged."""
    _require_layer(layer)
    stored = _stored_layer(layer)
    line_color, line_style, line_width, display = _native_appearance(layer)
    if stored is None:
        color_index = None
        weight_index = None
        description = ""
        freeze = False
        locked = False
        plot = True
        default = False
        managed = False
    else:
        color_index = stored[LAYER_COLOR_INDEX]
        weight_index = stored[LAYER_WEIGHT_INDEX]
        description = stored[DESCRIPTION]
        freeze = stored[FREEZE]
        if stored[DISPLAY] is not None:
            display = stored[DISPLAY]
        locked = stored[LOCK]
        plot = stored[PLOT]
        default = stored[DEFAULT]
        managed = True
    return LayerSnapshot(
        identifier=layer.Name,
        label=layer.Label,
        description=description,
        color_index=color_index,
        color_source="index" if color_index is not None else "draft",
        line_color=line_color,
        line_style=line_style,
        weight_index=weight_index,
        weight_source="index" if weight_index is not None else "draft",
        line_width=line_width,
        display=display,
        freeze=freeze,
        locked=locked,
        plot=plot,
        default=default,
        managed=managed,
    )


def by_name(records):
    """Index snapshots by Draft ``Name``. Labels are not unique keys."""
    mapped = {}
    for record in records:
        if record.identifier in mapped:
            raise DraftLayerStorageError(tr(
                "Duplicate Draft layer name: {}"
            ).format(record.identifier))
        mapped[record.identifier] = record
    return mapped


def membership_snapshot(document):
    """Collect Group membership with one pass over Draft layers."""
    rows = []
    seen = set()
    by_element = {}
    for obj in document.Objects:
        if draft_type(obj) != "Layer":
            continue
        if obj.Name in seen:
            raise DraftLayerStorageError(tr(
                "Duplicate Draft layer name: {}"
            ).format(obj.Name))
        seen.add(obj.Name)
        group = getattr(obj, "Group", None)
        if group is None:
            raise DraftLayerStorageError(tr(
                "Draft layer {} has no Group"
            ).format(obj.Label))
        members = tuple(dict.fromkeys(_member_name(child) for child in group))
        rows.append((obj.Name, members))
        for name in members:
            by_element.setdefault(name, []).append(obj.Name)
    return MembershipSnapshot(tuple(rows), {name: tuple(layers) for name, layers in by_element.items()})


def require_unique_membership(snapshot, element_name):
    """Return the only layer Name, ``None`` when absent, or refuse a conflict."""
    found = snapshot.layers_for(element_name)
    if len(found) > 1:
        raise AmbiguousLayerMembership(element_name, found)
    return found[0] if found else None


def create_layer(label, *, description="", color_index=None, weight_index=None,
                 line_style=None, line_color=None, shape_color=None, line_width=None,
                 transparency=None, display=None, freeze=False, locked=False,
                 plot=True, default=False):
    """Create a standard Draft layer and store UniStation metadata.

    The caller owns the transaction. Draft may already have overwritten view
    properties of future members; this function does not restore them.
    """
    if not isinstance(label, str) or not label.strip():
        raise DraftLayerStorageError(tr("A Draft layer needs a label"))
    label = label.strip()
    import Draft
    layer = Draft.make_layer(
        name=label,
        line_color=None if line_color is None else _unit_rgb(line_color),
        shape_color=None if shape_color is None else _unit_rgb(shape_color),
        line_width=line_width,
        draw_style=line_style,
        transparency=transparency,
    )
    if draft_type(layer) != "Layer":
        raise DraftLayerStorageError(tr("Draft.make_layer did not return a Layer"))
    _require_view_provider(layer)
    write_layer(
        layer,
        description=description,
        color_index=color_index,
        weight_index=weight_index,
        line_style=line_style,
        line_color=line_color,
        line_width=line_width,
        display=display,
        freeze=freeze,
        locked=locked,
        plot=plot,
        default=default,
    )
    return layer


def write_layer(layer, *, description="", color_index=None, weight_index=None,
                line_style=None, line_color=None, line_width=None, display=None,
                freeze=False, locked=False, plot=True, default=False):
    """Store managed metadata. A damaged field set is refused unchanged."""
    _require_layer(layer)
    arguments = _layer_arguments(
        description, color_index, weight_index, line_style, line_color, line_width,
        display, freeze, locked, plot, default,
    )
    stored = _stored_layer(layer)
    _require_view_for_appearance(layer, arguments)
    if arguments["display"] is None:
        previous = stored[DISPLAY] if stored is not None else None
        view = getattr(layer, "ViewObject", None)
        arguments["display"] = previous if previous is not None else _native_display(view)
    _write_required(layer, arguments)
    _write_optional_index(layer, LAYER_COLOR_INDEX, arguments["color_index"])
    _write_optional_index(layer, LAYER_WEIGHT_INDEX, arguments["weight_index"])
    _write_optional_bool(layer, DISPLAY, arguments["display"])
    _write_view(layer, arguments)


def assign_element(layer, element):
    """Add an element with Draft ``Layer.addObject``. The caller restores display."""
    _require_layer(layer)
    if getattr(layer, "Document", None) is not getattr(element, "Document", None):
        raise DraftLayerStorageError(tr("A Draft layer and its element must belong to the same document"))
    proxy = getattr(layer, "Proxy", None)
    add = getattr(proxy, "addObject", None)
    if add is None:
        raise DraftLayerStorageError(tr(
            "Draft layer {} has no addObject"
        ).format(layer.Label))
    add(layer, element)


def read_saved_appearance(obj):
    """Read saved own appearance. The current view is not a saved value."""
    _reject_damaged_saved(obj)
    return SavedAppearance(
        _saved_color(obj),
        _saved_style(obj),
        _saved_width(obj),
    )


def write_saved_appearance(obj, appearance):
    """Replace the saved own record inside the caller's transaction."""
    if not isinstance(appearance, SavedAppearance):
        raise DraftLayerStorageError(tr("Saved appearance must be a SavedAppearance"))
    _reject_damaged_saved(obj)
    _validate_saved(appearance)
    _write_color(obj, appearance.color)
    _write_optional_string(obj, SAVED_STYLE, appearance.style)
    _write_optional_float(obj, SAVED_WIDTH, appearance.width)


def _scripted_type(obj):
    if not obj:
        return None
    proxy = getattr(obj, "Proxy", None)
    kind = getattr(proxy, "Type", None)
    if kind:
        return kind
    type_id = getattr(obj, "TypeId", None)
    return type_id if type_id else "Unknown"


def _require_layer(layer):
    if draft_type(layer) != "Layer":
        raise DraftLayerStorageError(tr("The object is not a Draft layer"))


def _require_view_provider(layer):
    view = getattr(layer, "ViewObject", None)
    if view is None:
        return
    proxy = getattr(view, "Proxy", None)
    if type(proxy).__name__ != "ViewProviderLayer":
        raise DraftLayerStorageError(tr(
            "Layer {} does not use the Draft view provider"
        ).format(layer.Label))


def _stored_layer(layer):
    present = [name for name in _LAYER_TYPES if name in layer.PropertiesList]
    if not present:
        return None
    for name in present:
        if layer.getTypeIdOfProperty(name) != _LAYER_TYPES[name]:
            raise DraftLayerStorageError(tr(
                "Draft layer {} has a damaged UniStation field"
            ).format(layer.Label))
    if LAYER_SCHEMA not in present or any(name not in present for name in _REQUIRED_LAYER):
        raise DraftLayerStorageError(tr(
            "Draft layer {} has an incomplete UniStation field set"
        ).format(layer.Label))
    schema = getattr(layer, LAYER_SCHEMA)
    if type(schema) is not int or schema != SCHEMA_VERSION:
        raise DraftLayerStorageError(tr(
            "Draft layer {} uses an unsupported UniStation field set"
        ).format(layer.Label))
    values = {
        DESCRIPTION: _text(layer, DESCRIPTION),
        FREEZE: _flag(layer, FREEZE),
        LOCK: _flag(layer, LOCK),
        PLOT: _flag(layer, PLOT),
        DEFAULT: _flag(layer, DEFAULT),
        LAYER_COLOR_INDEX: _optional_saved_index(layer, LAYER_COLOR_INDEX, COLOR_COUNT),
        LAYER_WEIGHT_INDEX: _optional_saved_index(layer, LAYER_WEIGHT_INDEX, WEIGHT_COUNT),
        DISPLAY: _optional_flag(layer, DISPLAY),
    }
    return values


def _native_appearance(layer):
    view = getattr(layer, "ViewObject", None)
    if view is None:
        return None, None, None, None
    return (
        _native_color(view),
        _native_style(view),
        _native_width(view),
        _native_display(view),
    )


def _native_color(view):
    if not hasattr(view, "LineColor"):
        return None
    channels = tuple(view.LineColor)[:3]
    if len(channels) != 3:
        raise DraftLayerStorageError(tr("Draft LineColor is incomplete"))
    values = []
    for channel in channels:
        number = float(channel)
        if number < 0 or number > 1:
            raise DraftLayerStorageError(tr("Draft LineColor is outside 0..1"))
        values.append(int(round(number * 255)))
    return tuple(values)


def _native_style(view):
    if not hasattr(view, "DrawStyle"):
        return None
    style = str(view.DrawStyle)
    if style not in LINE_STYLES:
        raise DraftLayerStorageError(tr("Draft DrawStyle {} is not supported").format(style))
    return style


def _native_width(view):
    if not hasattr(view, "LineWidth"):
        return None
    width = view.LineWidth
    if isinstance(width, bool) or not isinstance(width, (int, float)) or not isfinite(width) or width < 0:
        raise DraftLayerStorageError(tr("Draft LineWidth is damaged"))
    return float(width)


def _native_display(view):
    if not hasattr(view, "Visibility"):
        return None
    visible = view.Visibility
    if type(visible) is not bool:
        raise DraftLayerStorageError(tr("Draft Visibility is damaged"))
    return visible


def _layer_arguments(description, color_index, weight_index, line_style, line_color,
                     line_width, display, freeze, locked, plot, default):
    if not isinstance(description, str):
        raise DraftLayerStorageError(tr("Layer description must be text"))
    return {
        "description": description,
        "color_index": _index_argument(color_index, COLOR_COUNT),
        "weight_index": _index_argument(weight_index, WEIGHT_COUNT),
        "line_style": _style_argument(line_style),
        "line_color": None if line_color is None else _bytes_rgb(line_color),
        "line_width": _width_argument(line_width),
        "display": _bool_argument(display, "Display"),
        "freeze": _required_bool(freeze, "Freeze"),
        "locked": _required_bool(locked, "Lock"),
        "plot": _required_bool(plot, "Plot"),
        "default": _required_bool(default, "Default"),
    }


def _require_view_for_appearance(layer, arguments):
    if getattr(layer, "ViewObject", None) is not None:
        return
    if any(arguments[name] is not None for name in ("line_style", "line_color", "line_width")):
        raise DraftLayerStorageError(tr(
            "Layer {} has no view for Draft appearance"
        ).format(layer.Label))


def _write_required(layer, arguments):
    _ensure(layer, "App::PropertyInteger", LAYER_SCHEMA)
    setattr(layer, LAYER_SCHEMA, SCHEMA_VERSION)
    _ensure(layer, "App::PropertyString", DESCRIPTION)
    setattr(layer, DESCRIPTION, arguments["description"])
    for name, key in ((FREEZE, "freeze"), (LOCK, "locked"), (PLOT, "plot"), (DEFAULT, "default")):
        _ensure(layer, "App::PropertyBool", name)
        setattr(layer, name, arguments[key])


def _write_optional_index(layer, name, value):
    if value is None:
        _drop(layer, name)
        return
    _ensure(layer, "App::PropertyInteger", name)
    setattr(layer, name, value)


def _write_optional_bool(layer, name, value):
    if value is None:
        _drop(layer, name)
        return
    _ensure(layer, "App::PropertyBool", name)
    setattr(layer, name, value)


def _write_view(layer, arguments):
    view = getattr(layer, "ViewObject", None)
    if view is None:
        return
    if arguments["line_style"] is not None:
        view.DrawStyle = arguments["line_style"]
    if arguments["line_color"] is not None:
        view.LineColor = _unit_rgb(arguments["line_color"])
    if arguments["line_width"] is not None:
        view.LineWidth = arguments["line_width"]


def _reject_damaged_saved(obj):
    present = [name for name in SAVED_COLOR if name in obj.PropertiesList]
    if present and len(present) != 3:
        raise DraftLayerStorageError(tr("Saved color on {} is incomplete").format(obj.Label))
    for name in present:
        if obj.getTypeIdOfProperty(name) != "App::PropertyInteger":
            raise DraftLayerStorageError(tr("Saved color on {} is damaged").format(obj.Label))
    if SAVED_STYLE in obj.PropertiesList and obj.getTypeIdOfProperty(SAVED_STYLE) != "App::PropertyString":
        raise DraftLayerStorageError(tr("Saved line style on {} is damaged").format(obj.Label))
    if SAVED_WIDTH in obj.PropertiesList and obj.getTypeIdOfProperty(SAVED_WIDTH) != "App::PropertyFloat":
        raise DraftLayerStorageError(tr("Saved line width on {} is damaged").format(obj.Label))


def _saved_color(obj):
    if SAVED_COLOR[0] not in obj.PropertiesList:
        return None
    return tuple(_byte(getattr(obj, name), obj.Label) for name in SAVED_COLOR)


def _saved_style(obj):
    if SAVED_STYLE not in obj.PropertiesList:
        return None
    style = getattr(obj, SAVED_STYLE)
    if style not in LINE_STYLES:
        raise DraftLayerStorageError(tr("Saved line style on {} is damaged").format(obj.Label))
    return style


def _saved_width(obj):
    if SAVED_WIDTH not in obj.PropertiesList:
        return None
    width = getattr(obj, SAVED_WIDTH)
    if isinstance(width, bool) or not isinstance(width, (int, float)) or not isfinite(width) or width < 0:
        raise DraftLayerStorageError(tr("Saved line width on {} is damaged").format(obj.Label))
    return float(width)


def _validate_saved(appearance):
    if appearance.color is not None:
        _bytes_rgb(appearance.color)
    _style_argument(appearance.style)
    _width_argument(appearance.width)


def _write_color(obj, color):
    if color is None:
        for name in SAVED_COLOR:
            _drop(obj, name)
        return
    for name, channel in zip(SAVED_COLOR, color):
        _ensure(obj, "App::PropertyInteger", name)
        setattr(obj, name, channel)


def _write_optional_string(obj, name, value):
    if value is None:
        _drop(obj, name)
        return
    _ensure(obj, "App::PropertyString", name)
    setattr(obj, name, value)


def _write_optional_float(obj, name, value):
    if value is None:
        _drop(obj, name)
        return
    _ensure(obj, "App::PropertyFloat", name)
    setattr(obj, name, float(value))


def _ensure(obj, kind, name):
    if name not in obj.PropertiesList:
        obj.addProperty(kind, name, PROPERTY_GROUP, tr(_PROPERTY_DOCS[name]))
        return
    if obj.getTypeIdOfProperty(name) != kind:
        raise DraftLayerStorageError(tr(
            "Property {} on {} has a conflicting type"
        ).format(name, obj.Label))


def _drop(obj, name):
    if name in obj.PropertiesList:
        obj.removeProperty(name)


def _text(layer, name):
    value = getattr(layer, name)
    if not isinstance(value, str):
        raise DraftLayerStorageError(tr(
            "Draft layer {} has a damaged description"
        ).format(layer.Label))
    return value


def _flag(layer, name):
    value = getattr(layer, name)
    if type(value) is not bool:
        raise DraftLayerStorageError(tr(
            "Draft layer {} has a damaged flag"
        ).format(layer.Label))
    return value


def _optional_flag(layer, name):
    if name not in layer.PropertiesList:
        return None
    return _flag(layer, name)


def _optional_saved_index(layer, name, limit):
    if name not in layer.PropertiesList:
        return None
    value = getattr(layer, name)
    if type(value) is not int or not 0 <= value < limit:
        raise DraftLayerStorageError(tr(
            "Draft layer {} has a damaged index"
        ).format(layer.Label))
    return value


def _index_argument(value, limit):
    if value is None:
        return None
    if type(value) is not int or not 0 <= value < limit:
        raise DraftLayerStorageError(tr("Layer index {} is outside 0..{}").format(value, limit - 1))
    return value


def _style_argument(value):
    if value is None:
        return None
    if value not in LINE_STYLES:
        raise DraftLayerStorageError(tr("Line style {} is not supported").format(value))
    return value


def _width_argument(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DraftLayerStorageError(tr("Line width must be a number"))
    if not isfinite(value) or value < 0:
        raise DraftLayerStorageError(tr("Line width must be finite and nonnegative"))
    return float(value)


def _bool_argument(value, label):
    if value is None or type(value) is bool:
        return value
    raise DraftLayerStorageError(tr("{} must be true or false").format(label))


def _required_bool(value, label):
    if type(value) is not bool:
        raise DraftLayerStorageError(tr("{} must be true or false").format(label))
    return value


def _bytes_rgb(color):
    if not isinstance(color, tuple) or len(color) != 3:
        raise DraftLayerStorageError(tr("Color must be three integers"))
    return tuple(_byte(channel, "color") for channel in color)


def _byte(value, label):
    if type(value) is not int or not 0 <= value <= 255:
        raise DraftLayerStorageError(tr("Color channel on {} is damaged").format(label))
    return value


def _unit_rgb(color):
    return tuple(channel / 255.0 for channel in color)


def _member_name(child):
    name = getattr(child, "Name", None)
    if not isinstance(name, str) or not name:
        raise DraftLayerStorageError(tr("A Draft layer Group entry has no name"))
    return name
