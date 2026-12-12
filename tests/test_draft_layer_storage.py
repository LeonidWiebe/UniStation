import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "UniStation"))
from unistation.draft_layer_storage import (
    UNTOUCHED_ELEMENT_PROPERTIES,
    AmbiguousLayerMembership,
    DraftLayerStorageError,
    SavedAppearance,
    assign_element,
    by_name,
    create_layer,
    membership_snapshot,
    read_layer,
    read_layers,
    read_saved_appearance,
    require_unique_membership,
    write_layer,
    write_saved_appearance,
)


class Obj:
    def __init__(self, name, label=None):
        object.__setattr__(self, "_props", {})
        self.Name = name
        self.Label = name if label is None else label
        self.Proxy = None
        self.ViewObject = None
        self.Group = ()
        self.TypeId = "App::FeaturePython"

    @property
    def PropertiesList(self):
        return list(self._props)

    def addProperty(self, kind, name, group, doc, read_only=False, hidden=False):
        if name in self._props:
            raise RuntimeError(name)
        self._props[name] = [kind, None]
        return self

    def removeProperty(self, name):
        self._props.pop(name)
        return True

    def getTypeIdOfProperty(self, name):
        return self._props[name][0]

    def fields(self):
        return tuple(sorted(
            (name, kind, value) for name, (kind, value) in self._props.items()
        ))

    def __getattr__(self, name):
        props = self.__dict__.get("_props")
        if props is not None and name in props:
            return props[name][1]
        raise AttributeError(name)

    def __setattr__(self, name, value):
        props = self.__dict__.get("_props")
        if props is not None and name in props:
            props[name][1] = value
            return
        object.__setattr__(self, name, value)


class ViewProviderLayer:
    pass


class Document:
    def __init__(self, *objects):
        self.Objects = list(objects)
        self.transactions = []

    def openTransaction(self, title):
        self.transactions.append(title)


def layer(name, label, group=(), view=None):
    obj = Obj(name, label)
    obj.Proxy = SimpleNamespace(Type="Layer", addObject=None)
    obj.Group = tuple(group)
    obj.ViewObject = view
    return obj


def element(name):
    obj = Obj(name)
    obj.TypeId = "Part::Feature"
    return obj


def view(**values):
    values.setdefault("Proxy", ViewProviderLayer())
    return SimpleNamespace(**values)


class DraftLayerStorageTests(unittest.TestCase):
    def test_plain_draft_layer_is_read_without_writing(self):
        appearance = view(
            LineColor=(1 / 255, 2 / 255, 3 / 255),
            DrawStyle="Dotted",
            LineWidth=4.5,
            Visibility=False,
        )
        obj = layer("Layer", "Plain", view=appearance)
        before = obj.fields()
        before_view = (appearance.LineColor, appearance.DrawStyle, appearance.LineWidth, appearance.Visibility)
        record = read_layer(obj)
        self.assertEqual(obj.fields(), before)
        self.assertEqual(
            (appearance.LineColor, appearance.DrawStyle, appearance.LineWidth, appearance.Visibility),
            before_view,
        )
        self.assertFalse(record.managed)
        self.assertEqual(record.identifier, "Layer")
        self.assertEqual(record.label, "Plain")
        self.assertIsNone(record.color_index)
        self.assertEqual(record.color_source, "draft")
        self.assertEqual(record.line_color, (1, 2, 3))
        self.assertEqual(record.line_style, "Dotted")
        self.assertIsNone(record.weight_index)
        self.assertEqual(record.weight_source, "draft")
        self.assertEqual(record.line_width, 4.5)
        self.assertFalse(record.display)
        self.assertFalse(record.freeze)
        self.assertFalse(record.locked)
        self.assertTrue(record.plot)
        self.assertFalse(record.default)
        self.assertEqual(record.description, "")

    def test_headless_layer_does_not_invent_appearance(self):
        obj = layer("Layer", "Headless")
        before = obj.fields()
        record = read_layer(obj)
        self.assertEqual(obj.fields(), before)
        self.assertIsNone(obj.ViewObject)
        self.assertEqual(record.color_source, "draft")
        self.assertEqual(record.weight_source, "draft")
        self.assertIsNone(record.line_color)
        self.assertIsNone(record.line_style)
        self.assertIsNone(record.line_width)
        self.assertIsNone(record.display)

    def test_duplicate_labels_stay_distinct(self):
        first = layer("Layer", "Contour")
        second = layer("Layer001", "Contour")
        document = Document(first, second)
        records = read_layers(document)
        self.assertEqual([record.label for record in records], ["Contour", "Contour"])
        self.assertEqual([record.identifier for record in records], ["Layer", "Layer001"])
        self.assertEqual(set(by_name(records)), {"Layer", "Layer001"})
        self.assertEqual(document.transactions, [])

    def test_managed_display_is_independent_of_draft_visibility_and_freeze(self):
        appearance = view(Visibility=True)
        obj = layer("Layer", "Contour", view=appearance)
        write_layer(obj, display=False, freeze=True)
        self.assertTrue(appearance.Visibility)
        self.assertFalse(read_layer(obj).display)
        self.assertTrue(read_layer(obj).freeze)

        obj.ViewObject = None
        write_layer(obj, freeze=False)
        self.assertFalse(read_layer(obj).display)
        self.assertFalse(read_layer(obj).freeze)

    def test_saved_appearance_ignores_changed_view(self):
        obj = element("Line")
        obj.ViewObject = view(LineColor=(1, 0, 0), DrawStyle="Dashed", LineWidth=8.0, Visibility=True)
        for name, kind, value in (
            ("UstnColorMode", "App::PropertyString", "DirectRGB"),
            ("UstnColorIndex", "App::PropertyIntegerConstraint", (7, 0, 255, 1)),
            ("UstnLineWeightIndex", "App::PropertyIntegerConstraint", (3, 0, 31, 1)),
            ("UstnElementByLevel", "App::PropertyInteger", 7),
        ):
            obj.addProperty(kind, name, "UniStation", "")
            setattr(obj, name, value)
        self.assertEqual(read_saved_appearance(obj), SavedAppearance())
        write_saved_appearance(obj, SavedAppearance((0, 0, 0), "Solid", 0.0))
        obj.ViewObject = view(LineColor=(0, 1, 0), DrawStyle="Dotted", LineWidth=4.0, Visibility=False)
        self.assertEqual(read_saved_appearance(obj), SavedAppearance((0, 0, 0), "Solid", 0.0))
        self.assertEqual(obj.UstnColorMode, "DirectRGB")
        self.assertEqual(obj.UstnColorIndex, (7, 0, 255, 1))
        self.assertEqual(obj.UstnLineWeightIndex, (3, 0, 31, 1))
        self.assertEqual(obj.UstnElementByLevel, 7)
        self.assertNotIn("UstnLevelId", obj.PropertiesList)
        write_saved_appearance(obj, SavedAppearance())
        self.assertEqual(read_saved_appearance(obj), SavedAppearance())
        self.assertTrue(set(UNTOUCHED_ELEMENT_PROPERTIES).isdisjoint(
            set(obj.PropertiesList).difference({"UstnColorMode", "UstnColorIndex", "UstnLineWeightIndex", "UstnElementByLevel"})
        ))

    def test_ambiguous_membership_is_refused(self):
        owned = element("Line")
        other = element("Arc")
        folder = Obj("Folder", "Notes")
        folder.TypeId = "App::DocumentObjectGroup"
        folder.Group = (owned,)
        source = layer("Layer", "Contour", group=(owned, other))
        target = layer("Layer001", "Contour", group=(owned,))
        document = Document(folder, source, target, owned, other)
        snapshot = membership_snapshot(document)
        self.assertEqual(snapshot.by_layer, (
            ("Layer", ("Line", "Arc")),
            ("Layer001", ("Line",)),
        ))
        self.assertEqual(snapshot.layers_for("Line"), ("Layer", "Layer001"))
        self.assertEqual(snapshot.layers_for("Arc"), ("Layer",))
        self.assertEqual(require_unique_membership(snapshot, "Arc"), "Layer")
        self.assertIsNone(require_unique_membership(snapshot, "Circle"))
        with self.assertRaises(AmbiguousLayerMembership) as raised:
            require_unique_membership(snapshot, "Line")
        self.assertEqual(raised.exception.layer_names, ("Layer", "Layer001"))
        self.assertEqual(document.transactions, [])

    def test_damaged_layer_is_not_rewritten(self):
        obj = layer("Layer", "Broken", group=(element("Line"),))
        obj.addProperty("App::PropertyString", "UstnLayerSchema", "UniStation", "")
        obj.UstnLayerSchema = "bad"
        document = Document(obj)
        before = obj.fields()
        with self.assertRaises(DraftLayerStorageError):
            read_layer(obj)
        with self.assertRaises(DraftLayerStorageError):
            read_layers(document)
        self.assertEqual(obj.fields(), before)
        self.assertEqual(membership_snapshot(document).layers_for("Line"), ("Layer",))

    def test_create_layer_uses_make_layer(self):
        module = types.ModuleType("Draft")
        created = {}

        def make_layer(name=None, line_color=None, shape_color=None, line_width=None,
                       draw_style=None, transparency=None):
            created["arguments"] = {
                "name": name,
                "line_color": line_color,
                "shape_color": shape_color,
                "line_width": line_width,
                "draw_style": draw_style,
                "transparency": transparency,
            }
            return layer("Layer", name, view=view())

        module.make_layer = make_layer
        previous = sys.modules.get("Draft")
        sys.modules["Draft"] = module
        try:
            result = create_layer(
                "  Walls  ",
                description="Outer",
                color_index=0,
                weight_index=0,
                line_style="Dashed",
                line_color=(10, 20, 30),
                line_width=0.0,
                display=True,
                default=True,
            )
        finally:
            if previous is None:
                sys.modules.pop("Draft", None)
            else:
                sys.modules["Draft"] = previous
        self.assertEqual(result.Proxy.Type, "Layer")
        self.assertEqual(type(result.ViewObject.Proxy).__name__, "ViewProviderLayer")
        self.assertEqual(created["arguments"], {
            "name": "Walls",
            "line_color": (10 / 255, 20 / 255, 30 / 255),
            "shape_color": None,
            "line_width": 0.0,
            "draw_style": "Dashed",
            "transparency": None,
        })
        record = read_layer(result)
        self.assertTrue(record.managed)
        self.assertEqual(record.color_index, 0)
        self.assertEqual(record.color_source, "index")
        self.assertEqual(record.weight_index, 0)
        self.assertEqual(record.weight_source, "index")
        self.assertEqual(record.line_color, (10, 20, 30))
        self.assertEqual(record.line_style, "Dashed")
        self.assertEqual(record.line_width, 0.0)
        self.assertTrue(record.display)
        self.assertTrue(record.default)
        self.assertEqual(record.description, "Outer")

    def test_assign_element_uses_draft_add_object(self):
        added = []
        obj = layer("Layer", "Contour")
        child = element("Line")

        def add_object(layer_obj, element_obj):
            added.append((layer_obj, element_obj))

        obj.Proxy.addObject = add_object
        assign_element(obj, child)
        self.assertEqual(added, [(obj, child)])
        self.assertEqual(obj.Group, ())

        obj.Document = Document(obj)
        child.Document = Document(child)
        with self.assertRaises(DraftLayerStorageError):
            assign_element(obj, child)
        self.assertEqual(added, [(obj, child)])


if __name__ == "__main__":
    unittest.main()
