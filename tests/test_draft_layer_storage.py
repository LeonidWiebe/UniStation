import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "UniStation"))
from unistation import attributes, element_attributes, levels, line_weights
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
        object.__setattr__(self, "_modes", {})
        object.__setattr__(self, "_dynamic_locks", set())
        self.Name = name
        self.Label = name if label is None else label
        self.Proxy = None
        self.ViewObject = None
        self.Group = ()
        self.TypeId = "App::FeaturePython"

    @property
    def PropertiesList(self):
        return list(self._props)

    def addProperty(self, kind, name, group, doc, read_only=False, hidden=False, locked=False):
        if name in self._props:
            raise RuntimeError(name)
        self._props[name] = [kind, None]
        self._modes[name] = 0
        if locked:
            self._dynamic_locks.add(name)
        return self

    def removeProperty(self, name):
        if name in self._dynamic_locks:
            raise RuntimeError("property is locked: " + name)
        self._props.pop(name)
        self._modes.pop(name, None)
        return True

    def getEditorMode(self, name):
        value = self._modes.get(name, 0)
        return [label for bit, label in ((1, "ReadOnly"), (2, "Hidden")) if value & bit]

    def setEditorMode(self, name, mode):
        self._modes[name] = int(mode) if not isinstance(mode, str) else 0

    def setPropertyStatus(self, name, status):
        if status == "-LockDynamic":
            self._dynamic_locks.discard(name)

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


class OwnedDocument:
    def __init__(self, undo=1, pending=False):
        self.Name = "Owned"
        self.UndoMode = undo
        self.HasPendingTransaction = pending
        self.opened = []
        self.committed = 0
        self.aborted = 0

    def openTransaction(self, title):
        self.opened.append(title)
        self.HasPendingTransaction = True

    def commitTransaction(self):
        self.committed += 1
        self.HasPendingTransaction = False

    def abortTransaction(self):
        self.aborted += 1
        self.HasPendingTransaction = False


class DraftLayerStorageTests(unittest.TestCase):
    def test_layer_swatches_keep_index_zero_and_native_absence(self):
        native = SimpleNamespace(
            color_index=None, line_color=(12, 34, 56), line_style=None,
            weight_index=None, line_width=2.5,
        )
        self.assertEqual(attributes.level_color_swatch(native, ((1, 2, 3),)), (12, 34, 56))
        self.assertIsNone(attributes.level_style_swatch(native))
        self.assertEqual(attributes.level_weight_swatch(native, (4.0,)), 2.5)
        missing = SimpleNamespace(
            color_index=None, line_color=None, line_style=None,
            weight_index=None, line_width=None,
        )
        self.assertIsNone(attributes.level_color_swatch(missing, ((1, 2, 3),)))
        indexed = SimpleNamespace(
            color_index=0, line_color=None, line_style=2,
            weight_index=0, line_width=None,
        )
        self.assertEqual(attributes.level_color_swatch(indexed, ((9, 8, 7), (1, 2, 3))), (9, 8, 7))
        self.assertEqual(attributes.level_style_swatch(indexed), "Dotted")
        self.assertEqual(attributes.level_weight_swatch(indexed, (4.0,)), 4.0)

    def test_owned_change_refuses_a_foreign_transaction_before_writing(self):
        document = OwnedDocument(pending=True)
        called = []
        with mock.patch.object(attributes, "same_document"):
            with self.assertRaises(attributes.PaletteError):
                attributes.owned_change(
                    document, "title", lambda: called.append("write"),
                    lambda: called.append("snapshot"), lambda *_args: called.append("restore"))
        self.assertEqual(called, [])
        self.assertEqual(document.opened, [])

    def test_owned_change_uses_one_transaction_when_undo_is_on(self):
        document = OwnedDocument(undo=1)
        with mock.patch.object(attributes, "same_document"):
            attributes.owned_change(document, "title", lambda: None, lambda: None, lambda *_args: None)
        self.assertEqual(document.opened, ["title"])
        self.assertEqual(document.committed, 1)
        self.assertEqual(document.aborted, 0)

    def test_owned_change_compensates_without_a_transaction_when_undo_is_off(self):
        document = OwnedDocument(undo=0)
        steps = []

        def change():
            raise RuntimeError("stop")

        def restore(_state, original):
            steps.append("membership")
            try:
                raise RuntimeError("membership failed")
            except RuntimeError as exc:
                attributes.note_failure(original, exc)
            steps.append("view")
            steps.append("properties")
            steps.append("created")

        with mock.patch.object(attributes, "same_document"):
            with self.assertRaises(RuntimeError) as caught:
                attributes.owned_change(document, "title", change, lambda: {"snap": True}, restore)
        self.assertTrue(str(caught.exception).startswith("stop"))
        self.assertIn("membership failed", str(caught.exception))
        self.assertEqual(document.opened, [])
        self.assertEqual(steps, ["membership", "view", "properties", "created"])
        self.assertTrue(getattr(caught.exception, "__notes__", ()))

    def test_owned_change_open_failure_does_not_restore_or_abort(self):
        document = OwnedDocument(undo=1)
        document.openTransaction = mock.Mock(side_effect=RuntimeError("open failed"))
        restore = mock.Mock()
        with mock.patch.object(attributes, "same_document"):
            with self.assertRaises(RuntimeError):
                attributes.owned_change(document, "title", lambda: None, lambda: {"snap": True}, restore)
        self.assertEqual(restore.call_count, 0)
        self.assertEqual(document.aborted, 0)
        self.assertEqual(document.committed, 0)

    def test_owned_change_aborts_only_while_our_transaction_is_pending(self):
        failed = OwnedDocument(undo=1)
        with mock.patch.object(attributes, "same_document"):
            with self.assertRaises(RuntimeError):
                attributes.owned_change(failed, "title", lambda: (_ for _ in ()).throw(RuntimeError("write failed")),
                                        lambda: None, lambda *_args: None)
        self.assertEqual((failed.opened, failed.aborted, failed.committed), (["title"], 1, 0))

        closed = OwnedDocument(undo=1)
        def close_then_raise():
            closed.committed += 1
            closed.HasPendingTransaction = False
            raise RuntimeError("commit failed after closing")
        closed.commitTransaction = close_then_raise
        with mock.patch.object(attributes, "same_document"):
            with self.assertRaises(RuntimeError):
                attributes.owned_change(closed, "title", lambda: None, lambda: None, lambda *_args: None)
        self.assertEqual(closed.aborted, 0)

    def test_restore_property_rows_unlocks_only_absent_added_properties(self):
        obj = Obj("Settings")
        obj.addProperty("App::PropertyString", "Keep", "UniStation", "")
        rows = attributes._capture_properties(obj, ("Keep", "Added"))
        obj.Keep = "changed"
        obj.addProperty("App::PropertyInteger", "Added", "UniStation", "", locked=True)
        obj.Added = 1
        original = RuntimeError("original failure")
        attributes._restore_property_rows(obj, rows, original)
        self.assertEqual(obj.Keep, None)
        self.assertNotIn("Added", obj.PropertiesList)
        self.assertNotIn("Added", obj._dynamic_locks)
        self.assertEqual(str(original), "original failure")

    def test_weight_restore_uses_weights_and_still_restores_settings(self):
        document = OwnedDocument(undo=0)
        settings = Obj("UstnActiveAttributes")
        settings.addProperty("App::PropertyIntegerConstraint", attributes.LINE_WEIGHT, "UniStation", "")
        settings.UstnActiveLineWeightIndex = (3, 0, 31, 1)
        weights = ("view-state",)
        with (
            mock.patch.object(attributes, "same_document"),
            mock.patch.object(attributes, "settings_object", return_value=settings),
            mock.patch.object(attributes, "_restore_settings") as restore_settings,
            mock.patch.object(line_weights, "table_object", return_value=None),
            mock.patch.object(line_weights, "widths_for_display", return_value=(None, (1.0,) * line_weights.COUNT)),
            mock.patch.object(line_weights, "managed_weight_snapshot", return_value=weights),
            mock.patch.object(line_weights, "ensure_table_in_transaction", side_effect=RuntimeError("table failed")),
            mock.patch.object(line_weights, "restore_managed_weight_snapshot",
                              side_effect=RuntimeError("view restore failed")) as restore_weight,
        ):
            with self.assertRaises(RuntimeError) as caught:
                attributes.set_active_line_weight(document, 2)
        restore_weight.assert_called_once_with(document, weights, mock.ANY)
        restore_settings.assert_called_once()
        self.assertIn("table failed", str(caught.exception))
        self.assertIn("view restore failed", str(caught.exception))
        self.assertEqual(document.opened, [])

    def test_active_level_restores_existing_settings_after_failed_write(self):
        for undo_mode in (0, 1):
            with self.subTest(undo_mode=undo_mode):
                class FailingSettings(Obj):
                    def __setattr__(self, name, value):
                        if (name == attributes.ACTIVE_LEVEL
                                and object.__getattribute__(self, "_fail_active_level")):
                            object.__setattr__(self, "_fail_active_level", False)
                            super().__setattr__(name, value)
                            raise RuntimeError("after active level write")
                        return super().__setattr__(name, value)

                settings = FailingSettings("UstnActiveAttributes")
                object.__setattr__(settings, "_fail_active_level", False)
                settings.addProperty("App::PropertyString", attributes.ACTIVE_LEVEL, "UniStation", "", locked=True)
                settings.UstnActiveLevelId = "old-layer"
                object.__setattr__(settings, "_fail_active_level", True)
                document = OwnedDocument(undo=undo_mode)
                document.getObject = lambda name: settings if name == settings.Name else None
                records = (SimpleNamespace(identifier="old-layer"), SimpleNamespace(identifier="new-layer"))
                with (
                    mock.patch.object(attributes, "same_document"),
                    mock.patch.object(attributes, "settings_object", return_value=settings),
                    mock.patch.object(attributes, "level_choices",
                                      return_value=(records, SimpleNamespace(identifier="old-layer"))),
                ):
                    with self.assertRaises(RuntimeError) as caught:
                        attributes.set_active_level(document, "new-layer")
                self.assertEqual(str(caught.exception), "after active level write")
                self.assertEqual(settings.UstnActiveLevelId, "old-layer")
                self.assertIn(attributes.ACTIVE_LEVEL, settings._dynamic_locks)
                self.assertEqual(document.aborted, undo_mode)
                self.assertFalse(document.HasPendingTransaction)

    def test_owned_cleanup_skips_a_replacement_with_the_same_name(self):
        original = Obj("UstnPalette")
        replacement = Obj("UstnPalette")
        removed = []
        document = OwnedDocument(undo=0)
        document.getObject = lambda name: replacement
        document.removeObject = lambda name: removed.append(name)
        original_error = RuntimeError("original")
        attributes._remove_named(document, [(original.Name, original)], original_error)
        self.assertEqual(removed, [])
        self.assertTrue(getattr(original_error, "__notes__", ()))
        document.getObject = lambda name: original
        attributes._remove_named(document, [(original.Name, original)], original_error)
        self.assertEqual(removed, ["UstnPalette"])

    def test_restore_settings_does_not_write_into_a_replacement(self):
        recorded = Obj("UstnActiveAttributes")
        recorded.addProperty("App::PropertyIntegerConstraint", attributes.COLOR_INDEX, "UniStation", "")
        recorded.UstnActiveColorIndex = (1, 0, 255, 1)
        rows = attributes._capture_properties(recorded, (attributes.COLOR_INDEX,))
        replacement = Obj("UstnActiveAttributes")
        replacement.addProperty("App::PropertyIntegerConstraint", attributes.COLOR_INDEX, "UniStation", "")
        replacement.UstnActiveColorIndex = (5, 0, 255, 1)
        document = OwnedDocument(undo=0)
        document.getObject = lambda name: replacement
        original_error = RuntimeError("original")
        attributes._restore_settings(document, (recorded.Name, recorded, rows), [], original_error)
        self.assertEqual(replacement.UstnActiveColorIndex, (5, 0, 255, 1))
        self.assertTrue(getattr(original_error, "__notes__", ()))

    def test_restore_element_colors_continues_after_lookup_failure(self):
        from unistation import palette as palette_module

        second = Obj("Second")
        for name, kind in ((palette_module.MODE_PROPERTY, "App::PropertyString"),
                           (palette_module.INDEX_PROPERTY, "App::PropertyIntegerConstraint"),
                           (palette_module.EDITOR_MODE_PROPERTY, "App::PropertyInteger")):
            second.addProperty(kind, name, "UniStation", "")
        second.UstnColorMode = "PaletteIndex"
        second.UstnColorIndex = (4, 0, 255, 1)
        second.UstnPreviousLineColorEditorMode = 0
        names = (palette_module.MODE_PROPERTY, palette_module.INDEX_PROPERTY,
                 palette_module.EDITOR_MODE_PROPERTY)
        rows = attributes._capture_properties(second, names)
        second.UstnColorMode = "DirectRGB"
        second.UstnColorIndex = (9, 0, 255, 1)
        document = OwnedDocument(undo=0)

        def get_object(name):
            if name == "First":
                raise RuntimeError("lookup failed for First")
            return second

        document.getObject = get_object
        original_error = RuntimeError("original")
        palette_states = [
            ("First", object(), [], None),
            ("Second", second, rows, None),
        ]
        palette_module._restore_element_colors(document, palette_states, original_error)
        self.assertEqual(second.UstnColorMode, "PaletteIndex")
        self.assertEqual(second.UstnColorIndex, (4, 0, 255, 1))
        self.assertTrue(getattr(original_error, "__notes__", ()))

    def test_restore_replace_continues_each_element_and_cleanup(self):
        from unistation import palette as palette_module

        second = Obj("Second")
        replacement = Obj("Created")
        removed = []
        document = OwnedDocument(undo=0)

        def get_object(name):
            if name == "First":
                raise RuntimeError("lookup failed for First")
            if name == "Second":
                return second
            if name == "Created":
                return replacement
            return None

        document.getObject = get_object
        document.removeObject = lambda name: removed.append(name)
        original_error = RuntimeError("original")
        state = {
            "document": document,
            "membership": object(),
            "layers": [],
            "elements": [("First", object(), None, None), ("Second", second, None, None)],
            "palette": None,
            "created": [("Created", replacement)],
        }
        with (
            mock.patch.object(levels, "restore_membership"),
            mock.patch.object(levels, "restore_captured_view") as restore_view,
            mock.patch.object(palette_module, "_restore_element_colors") as restore_colors,
        ):
            palette_module._restore_replace(state, original_error)
        restore_view.assert_called_once_with(second, None)
        restore_colors.assert_called_once_with(document, [None], original_error)
        self.assertEqual(removed, ["Created"])
        self.assertTrue(getattr(original_error, "__notes__", ()))

    def test_layer_snapshot_keeps_model_and_view_properties_separate(self):
        visual = SimpleNamespace(
            Proxy=ViewProviderLayer(), PropertiesList=("LineColor", "DrawStyle", "LineWidth"),
            LineColor=(0.1, 0.2, 0.3), DrawStyle="Dashed", LineWidth=4.0,
        )
        obj = layer("Layer", "Contour", view=visual)
        state = levels._layer_state(obj)
        visual.LineColor = (0.9, 0.9, 0.9)
        visual.DrawStyle = "Solid"
        visual.LineWidth = 1.0
        levels._restore_layer_state(obj, state)
        self.assertEqual(tuple(visual.LineColor), (0.1, 0.2, 0.3))
        self.assertEqual(visual.DrawStyle, "Dashed")
        self.assertEqual(visual.LineWidth, 4.0)

    def test_keep_rgb_survives_for_native_color(self):
        level = SimpleNamespace(
            identifier="default", color_index=None, line_style=None, weight_index=None,
            available_for_drawing=True, global_freeze=False,
        )
        obj = SimpleNamespace(Label="Line", PropertiesList=[], ViewObject=object())
        with (
            mock.patch.object(element_attributes.levels, "element_level_id", return_value=None),
            mock.patch.object(element_attributes.levels, "default_id", return_value="default"),
            mock.patch.object(element_attributes.attributes, "element_level_sources", return_value=0),
            mock.patch.object(element_attributes.palette, "_require_view"),
            mock.patch.object(element_attributes.palette, "_color_mode", return_value=None),
        ):
            edit = element_attributes._prepare_edit(
                obj, element_attributes.AttributePatch(color=element_attributes.KEEP_RGB),
                {"default": level}, None, False, attributes.COLOR_SOURCE, 0, None,
            )
        self.assertIsNotNone(edit)
        self.assertEqual(edit.color, element_attributes.KEEP_RGB)
        self.assertEqual(edit.sources, 0)

    def test_keep_rgb_only_releases_indexed_mode(self):
        for mode, expected in ((None, 0), (element_attributes.palette.MODE_DIRECT, 0),
                               (element_attributes.palette.MODE_INDEX, 1)):
            with self.subTest(mode=mode):
                obj = object()
                with (
                    mock.patch.object(element_attributes.palette, "_color_mode", return_value=mode),
                    mock.patch.object(element_attributes.palette, "_set_direct") as set_direct,
                ):
                    element_attributes._keep_rgb_visible(obj)
                self.assertEqual(set_direct.call_count, expected)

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
