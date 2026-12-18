"""FreeCAD/Qt boundary. The AxisFlow API is checked before taking input."""

from unistation.i18n import (QT_TRANSLATE_NOOP, bind, tr, translated_button)
import FreeCAD as App
import math
from pathlib import Path
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets
from unistation.line import LineSession
from unistation.wire import WireSession
from unistation.wire_arc import xyz
from unistation.circle import CircleSession
from unistation.arc import ArcSession
from unistation.transform import TransformSession
from unistation.input_events import InputEvent, InputType
from unistation.task_dialogs import TaskDialogScope

_session = None
_ICON_DIR = Path(__file__).resolve().parent / "icons"
_LINE_PATTERNS = {"Solid": 0xffff, "Dashed": 0xf00f,
                  "Dotted": 0x0f0f, "Dashdot": 0xff88}


def active_input():
    """Return the live UniStation command that receives logical input."""
    if _session is not None and not _session.closed:
        return _session
    from unistation.locate import active_session as active_locate
    from unistation.change_attributes_gui import active_session as active_change_attributes
    return active_locate() or active_change_attributes()


def drawing_session():
    """Live creating command that may change active attributes in-place."""
    session = _session
    if (type(session) in (LineSession, WireSession, CircleSession, ArcSession)
            and not session.closed and session.backend.alive()):
        return session
    return None


def reset(expected=None, source="command"):
    """Deliver a logical Reset event; its meaning belongs to the active command."""
    command = active_input()
    if command is None or (expected is not None and command is not expected):
        return
    try:
        return command.handle_input(InputEvent(InputType.RESET, source))
    except Exception as exc:
        App.Console.PrintError(tr('UniStation Reset failed: {0}').format(str(exc)) + "\n")
        cancel()


def cancel():
    """Unconditional teardown for Close, explicit Cancel and lifecycle guards."""
    from unistation.locate import cancel as cancel_locate
    from unistation.change_attributes_gui import cancel as cancel_change_attributes
    cancel_change_attributes()
    cancel_locate()
    if _session is not None:
        _session.cancel()


def _report_cleanup_error(exc):
    """Report a cleanup failure without replacing the operation error."""
    App.Console.PrintWarning(tr(
        'UniStation: cleanup after the failed operation was incomplete: {0}'
    ).format(str(exc)) + "\n")


def abort_failed_operation(document):
    """Report an abort failure so the caller can re-raise the operation error."""
    try:
        document.abortTransaction()
    except Exception as exc:
        _report_cleanup_error(exc)


def remove_created_objects(document, existing):
    """Delete objects added by a failed operation with Undo disabled."""
    try:
        objects = document.Objects
    except Exception as exc:
        _report_cleanup_error(exc)
        return
    # Store names before removing objects because a removal may invalidate
    # another object's Python wrapper.
    names = []
    for obj in objects:
        try:
            name = obj.Name
        except Exception as exc:
            _report_cleanup_error(exc)
            continue
        if name not in existing:
            names.append(name)
    for name in reversed(names):
        try:
            if document.getObject(name) is not None:
                document.removeObject(name)
        except Exception as exc:
            _report_cleanup_error(exc)


def restore_placements(document, snapshot):
    """Restore the surviving objects from the failed Move's preview snapshot."""
    restored = False
    for name, obj, placement, _shape in snapshot:
        try:
            current = document.getObject(name)
            if current is obj and current.Placement != placement:
                current.Placement = App.Placement(placement)
                restored = True
        except Exception as exc:
            _report_cleanup_error(exc)
    if not restored:
        return
    try:
        document.recompute()
    except Exception as exc:
        _report_cleanup_error(exc)


class _CloseSaveFilter(QtCore.QObject):
    """Finish the owning command before FreeCAD 1.1.4 saves on view close."""

    def __init__(self, session):
        super().__init__()
        self._session = session
        self._viewer = session.backend.view.graphicsView()
        self._dialog = None
        self._app = QtWidgets.QApplication.instance()
        self._app.installEventFilter(self)

    def eventFilter(self, watched, event):
        if (event.type() != QtCore.QEvent.Type.Show or self._dialog is not None
                or not isinstance(watched, QtWidgets.QMessageBox)
                or watched.objectName() != "confirmSave"):
            return False
        parent = watched.parentWidget()
        try:
            if (parent is None or not parent.inherits("Gui::View3DInventor")
                    or not parent.isAncestorOf(self._viewer)):
                return False
        except RuntimeError:
            # The original view may already be gone during another close.
            return False
        self._dialog = watched
        watched.destroyed.connect(self._dialog_destroyed)
        watched.finished.connect(self._finished, QtCore.Qt.ConnectionType.DirectConnection)
        return False

    @QtCore.Slot()
    def _dialog_destroyed(self):
        self._dialog = None

    @QtCore.Slot(int)
    def _finished(self, result):
        session = self._session
        if (result == QtWidgets.QMessageBox.StandardButton.Save.value
                and session is not None and _session is session):
            # QDialog::done emits finished before confirmSave returns to canClose.
            try:
                session.cancel()
            except Exception as exc:
                _report_cleanup_error(exc)

    def stop(self):
        self._session = None
        self._dialog = None
        self._app.removeEventFilter(self)


class Backend:
    tolerance = 1e-7

    def __init__(self, axisflow, active_color_index=None, active_line_style=None,
                 active_line_weight=None, active_color_rgb=None, active_line_width=None,
                 drawing=False):
        from pivy import coin
        self.axisflow = axisflow
        self.doc = App.ActiveDocument
        self.active_color_index = active_color_index
        self.active_color_rgb = active_color_rgb
        self.active_line_style = active_line_style
        self.active_line_weight = active_line_weight
        self.active_line_width = active_line_width
        self.drawing = bool(
            drawing or active_color_index is not None or active_color_rgb is not None
            or active_line_style is not None or active_line_weight is not None
            or active_line_width is not None)
        self.panel = None
        self.dialog_scope = None
        self.close_save_filter = None
        self.closed = False
        self.graph = None
        self.node = None
        self.timer = None
        self.preview_color = None
        self.preview_style = None
        self.coords = None
        self.lines = None
        self._wire_guides = None
        self._graph_held = False
        self._node_attached = False
        self._observing = False
        self._in_delete_notification = False
        try:
            self.dialog_scope = TaskDialogScope(App, Gui, self.doc)
            preview_rgb = (1.0, 0.65, 0.1)
            preview_pattern = None
            preview_width = None
            drawing = self.drawing or active_color_index is not None or active_color_rgb is not None
            drawing = drawing or active_line_style is not None or active_line_weight is not None
            drawing = drawing or active_line_width is not None
            # Resolve read-only display values before acquiring scenegraph resources.
            # Move/Copy do not supply active attributes and retain their ghost styling.
            if active_color_rgb is not None:
                preview_rgb = tuple(channel / 255.0 for channel in active_color_rgb)
            elif active_color_index is not None:
                from unistation.palette import colors_for_display
                _palette, colors = colors_for_display(self.doc)
                preview_rgb = tuple(channel / 255.0 for channel in colors[active_color_index])
            if active_line_style is not None:
                # Same masks as FreeCAD's ViewProviderPartExt::DrawStyle.
                preview_pattern = _LINE_PATTERNS[active_line_style]
            elif drawing:
                preview_pattern = _LINE_PATTERNS["Solid"]
            if active_line_width is not None:
                preview_width = float(active_line_width)
            elif active_line_weight is not None:
                from unistation.line_weights import widths_for_display
                _table, widths = widths_for_display(self.doc)
                preview_width = widths[active_line_weight]
            elif drawing:
                preview_width = 1.0
            self.name = self.doc.Name
            self.view = Gui.activeDocument().activeView()
            # Build the preview node and timer before taking a scene reference.
            self.node = coin.SoSeparator()
            color = coin.SoBaseColor()
            color.rgb = preview_rgb
            self.preview_color = color
            self.coords = coin.SoCoordinate3()
            self.lines = coin.SoLineSet()
            self.lines.numVertices.setValue(0)
            self.node.addChild(color)
            if preview_pattern is not None or preview_width is not None:
                draw_style = coin.SoDrawStyle()
                draw_style.style = coin.SoDrawStyle.LINES
                if preview_pattern is not None:
                    draw_style.linePattern = preview_pattern
                if preview_width is not None:
                    draw_style.lineWidth = preview_width
                self.node.addChild(draw_style)
                self.preview_style = draw_style
            self.node.addChild(self.coords)
            self.node.addChild(self.lines)
            self.timer = QtCore.QTimer()
            self.timer.setInterval(100)
            self.timer.timeout.connect(self.guard)
            self.graph = self.view.getSceneGraph()
            self.graph.ref()
            self._graph_held = True
            self.graph.addChild(self.node)
            self._node_attached = True
            Gui.addDocumentObserver(self)
            self._observing = True
        except Exception:
            self.close()
            raise

    def slotDeletedDocument(self, document):
        if self.closed or self._in_delete_notification or document.Document is not self.doc:
            return
        self._in_delete_notification = True
        try:
            # Release the session and its view resources before Gui destroys the view.
            cancel()
        finally:
            self._in_delete_notification = False
            if self.closed and self._observing:
                # FreeCAD 1.1 deletes the native observer in removeDocumentObserver.
                # Queue this after the rest of teardown, which may dispatch Qt events.
                QtCore.QTimer.singleShot(0, self._remove_document_observer)

    def alive(self):
        try:
            return (App.listDocuments().get(self.name) is self.doc
                    and App.ActiveDocument is self.doc
                    and Gui.activeDocument().activeView() == self.view)
        except (RuntimeError, AttributeError):
            return False

    def guard(self):
        if not self.alive() or not self.axisflow.isActive():
            cancel()

    def copy_point(self, point):
        return App.Vector(point)

    def make_point(self, coordinates):
        return App.Vector(*coordinates)

    def report(self, message):
        App.Console.PrintWarning("UniStation: " + message + "\n")

    def preview(self, first, last):
        self.coords.point.setValues(0, 2, [
            (first.x, first.y, first.z), (last.x, last.y, last.z)])
        self.lines.numVertices.setValue(2)

    def refresh_active_attributes(self):
        """Update one complete display/settings snapshot without restarting input."""
        if not self.alive() or self.preview_color is None or not self.drawing:
            return
        from unistation.attributes import drawing_snapshot
        drawing = drawing_snapshot(self.doc)
        if drawing.color_rgb is None:
            rgb = (1.0, 0.65, 0.1)
        else:
            rgb = tuple(channel / 255.0 for channel in drawing.color_rgb)
        pattern = _LINE_PATTERNS[drawing.style] if drawing.style is not None else _LINE_PATTERNS["Solid"]
        width = 1.0 if drawing.line_width is None else float(drawing.line_width)
        # The whole resolved set is applied together. A missing color index
        # does not mean the drawing session is gone.
        self.preview_color.rgb = rgb
        if self.preview_style is not None:
            self.preview_style.linePattern = pattern
            self.preview_style.lineWidth = width
        self.active_color_index = drawing.color_index
        self.active_color_rgb = drawing.color_rgb
        self.active_line_style = drawing.style
        self.active_line_weight = drawing.weight_index
        self.active_line_width = drawing.line_width

    def create_line(self, first, last):
        import Draft
        self.create_geometry(tr('UniStation Line'), lambda: Draft.make_line(first, last))

    def preview_wire(self, points, cursor):
        vertices = list(points) + ([cursor] if cursor is not None else [])
        self._preview_wire_vertices([xyz(point) for point in vertices])

    def preview_mixed_wire(self, points, arcs, cursor, active_arc):
        vertices = [xyz(points[0])]
        ends = points[1:] + ([cursor] if cursor is not None else [])
        for index, end in enumerate(ends):
            arc = active_arc if index == len(points) - 1 else arcs.get(index)
            if arc is not None:
                vertices.extend(arc.frame.samples(arc.sweep)[1:-1])
            vertices.append(xyz(end))
        self._preview_wire_vertices(vertices)

    def _preview_wire_vertices(self, vertices):
        self._draw_polyline(self.coords, self.lines, vertices)
        self.preview_wire_guides((), ())

    @staticmethod
    def _draw_polyline(coords, lines, vertices):
        if len(vertices) > 1:
            coords.point.setValues(0, len(vertices), vertices)
            lines.numVertices.setValue(len(vertices))
        else:
            lines.numVertices.setValue(0)

    def preview_wire_guides(self, circle, radii):
        if self._wire_guides is None:
            if not circle and not radii:
                return
            from pivy import coin

            light = coin.SoBaseColor()
            light.rgb = (0.9, 0.9, 0.9)
            self._wire_guides = []
            for color in (self.preview_color, light):
                group = coin.SoSeparator()
                style = coin.SoDrawStyle()
                style.style = coin.SoDrawStyle.LINES
                style.linePattern = _LINE_PATTERNS['Dashed']
                style.lineWidth = 1.0
                coords, lines = coin.SoCoordinate3(), coin.SoLineSet()
                lines.numVertices.setValue(0)
                for child in (color, style, coords, lines):
                    group.addChild(child)
                self.node.addChild(group)
                self._wire_guides.append((coords, lines))
        for (coords, lines), vertices in zip(self._wire_guides, (circle, radii)):
            self._draw_polyline(coords, lines, list(vertices))

    def create_wire(self, points, closed):
        import Draft
        self.create_geometry(tr('UniStation Wire'), lambda: Draft.make_wire(
            points, closed=closed, face=False))

    def create_mixed_wire(self, points, arcs, closed):
        import Part

        def make_wire():
            ends = points[1:] + ([points[0]] if closed else [])
            edges = []
            for index, (start, end) in enumerate(zip(points, ends)):
                arc = arcs.get(index)
                if arc is None:
                    edges.append(Part.makeLine(start, end))
                else:
                    middle = self.make_point(arc.frame.point_at(arc.sweep / 2))
                    edges.append(self.arc_edge(start, middle, end))
            wire = Part.Wire(edges)
            if len(wire.Edges) != len(edges) or wire.isClosed() != closed:
                raise RuntimeError(tr('Could not build a continuous wire.'))
            obj = self.doc.addObject('Part::Feature', 'Wire')
            obj.Shape = wire
            return obj

        self.create_geometry(tr('UniStation Wire'), make_wire)

    def create_geometry(self, title, factory):
        if not self.alive():
            raise RuntimeError(tr('The original document/view is no longer active'))
        # Read again before commit even if a queued toolbar refresh has not run.
        self.refresh_active_attributes()
        from unistation.attributes import (
            COLOR_SOURCE, STYLE_SOURCE, WEIGHT_SOURCE,
            active_level_sources, placement_level_id, set_element_level_sources,
        )
        from unistation.levels import capture_element, finish_membership
        level_id = placement_level_id(self.doc)
        sources = active_level_sources(self.doc)
        # Read immediately before the transaction: abortTransaction does not
        # remove objects when Undo is off, and the Draft factory may have added
        # one before it raised.
        existing = {obj.Name for obj in self.doc.Objects} if not self.doc.UndoMode else None
        self.doc.openTransaction(title)
        try:
            obj = factory()
            if obj is None:
                raise RuntimeError(tr('Draft factory returned no object'))
            self.doc.recompute()
            if obj.Shape.isNull() or not obj.Shape.isValid():
                raise RuntimeError(tr('Draft produced invalid geometry'))
            if self.active_color_index is not None:
                from unistation.palette import apply_index_in_transaction
                apply_index_in_transaction(self.doc, [obj], self.active_color_index)
            elif self.active_color_rgb is not None and obj.ViewObject is not None:
                obj.ViewObject.LineColor = tuple(
                    channel / 255.0 for channel in self.active_color_rgb)
            if self.active_line_style is not None:
                from unistation.attributes import apply_line_style_in_transaction
                apply_line_style_in_transaction(self.doc, obj, self.active_line_style)
            if self.active_line_weight is not None:
                from unistation.line_weights import apply_in_transaction
                apply_in_transaction(self.doc, obj, self.active_line_weight)
            elif self.active_line_width is not None and obj.ViewObject is not None:
                obj.ViewObject.LineWidth = float(self.active_line_width)
            set_element_level_sources(obj, sources)
            # Capture after the explicit attributes and before Draft Group
            # overwrites LineColor, DrawStyle, LineWidth and Visibility.
            # Only a field this command set, and not By Level, replaces a saved value.
            edited = 0
            has_color = self.active_color_index is not None or self.active_color_rgb is not None
            if has_color and not (sources & COLOR_SOURCE):
                edited |= COLOR_SOURCE
            if self.active_line_style is not None and not (sources & STYLE_SOURCE):
                edited |= STYLE_SOURCE
            has_weight = self.active_line_weight is not None or self.active_line_width is not None
            if has_weight and not (sources & WEIGHT_SOURCE):
                edited |= WEIGHT_SOURCE
            finish_membership(self.doc, obj, level_id, capture_element(obj), sources, edited)
            self.doc.commitTransaction()
        except Exception:
            abort_failed_operation(self.doc)
            if existing is not None:
                remove_created_objects(self.doc, existing)
            raise
        from unistation.operation_selection import finish
        finish(self.doc, [obj])

    def clear_preview(self):
        self.lines.numVertices.setValue(0)
        self.preview_wire_guides((), ())

    def reset_input(self):
        self.clear_preview()
        if self.panel is not None:
            self.panel.reset_input()

    def set_circle_plane(self, u, v, normal):
        """Use the same live compass frame for validation, preview and creation."""
        self.circle_rotation = App.Rotation(App.Vector(*u), App.Vector(*v),
                                            App.Vector(*normal), "ZXY")

    def preview_circle(self, center, radius):
        # Polygon only for display; final geometry is an exact Draft/OCC circle.
        vertices = [center + self.circle_rotation.multVec(App.Vector(
            radius * math.cos(2 * math.pi * i / 128),
            radius * math.sin(2 * math.pi * i / 128), 0)) for i in range(129)]
        self.preview_wire(vertices, None)

    def create_circle(self, center, radius):
        import Draft
        placement = App.Placement(center, self.circle_rotation)
        self.create_geometry(tr('UniStation Circle'), lambda: Draft.make_circle(
            radius, placement=placement, face=False))

    def arc_edge(self, first, through, last):
        import Part
        return Part.Arc(first, through, last).toShape()

    def preview_arc(self, first, through, last):
        edge = self.arc_edge(first, through, last)
        self.preview_wire(edge.discretize(Number=129), None)

    def create_arc(self, first, through, last):
        import Draft
        edge = self.arc_edge(first, through, last)
        # Draft preserves the circular segment, including arcs greater than 180 degrees.
        self.create_geometry(tr('UniStation Arc'), lambda: Draft.make_circle(
            edge, placement=App.Placement(App.Vector(), self.circle_rotation), face=False))

    def _cleanup_step(self, action):
        """Run one release step. A failure is reported and does not stop the others."""
        try:
            action()
        except Exception as exc:
            _report_cleanup_error(exc)
            return False
        return True

    def _remove_document_observer(self):
        if self._observing and self._cleanup_step(lambda: Gui.removeDocumentObserver(self)):
            self._observing = False

    def close(self):
        global _session
        if self.closed:
            return
        self.closed = True
        timer = getattr(self, "timer", None)
        if timer is not None:
            self._cleanup_step(timer.stop)
        close_save_filter = self.close_save_filter
        self.close_save_filter = None
        if close_save_filter is not None:
            self._cleanup_step(close_save_filter.stop)
        if self._observing and not self._in_delete_notification:
            self._remove_document_observer()
        if getattr(self, "_node_attached", False) and self.graph is not None:
            node = self.node
            if self._cleanup_step(lambda: self.graph.removeChild(node)):
                self._node_attached = False
        if getattr(self, "_graph_held", False) and self.graph is not None:
            if self._cleanup_step(self.graph.unref):
                self._graph_held = False
        if _session is not None and getattr(_session, "backend", None) is self:
            _session = None
        panel = getattr(self, "panel", None)
        form = getattr(panel, "form", None) if panel is not None else None
        _close_task_dialog(form, self.dialog_scope)


def key_hint(axisflow, action):
    """Display actual bindings, including two-key chords, without rebinding."""
    try:
        bindings = axisflow.getSettings()["hotkeys"][action]
        return " / ".join(
            " ".join(QtGui.QKeySequence(key).toString() for key in
                     (binding if isinstance(binding, (list, tuple)) else [binding]))
            for binding in bindings) or "unassigned"
    except (AttributeError, KeyError, TypeError):
        return tr('see AxisFlow settings')


class Panel:
    def __init__(self, axisflow, session):
        self.session = session
        self.form = QtWidgets.QWidget()
        wire = isinstance(session, WireSession)
        circle = isinstance(session, CircleSession)
        arc = isinstance(session, ArcSession)
        transform = isinstance(session, TransformSession)
        title = QT_TRANSLATE_NOOP('UniStation', 'UniStation Copy') if transform and session.copy else QT_TRANSLATE_NOOP('UniStation', 'UniStation Move')
        bind(self.form, 'setWindowTitle', title if transform else
             QT_TRANSLATE_NOOP('UniStation', 'UniStation Arc') if arc else
             QT_TRANSLATE_NOOP('UniStation', 'UniStation Circle') if circle else
             QT_TRANSLATE_NOOP('UniStation', 'UniStation Wire') if wire else
             QT_TRANSLATE_NOOP('UniStation', 'UniStation Line'))
        layout = QtWidgets.QVBoxLayout(self.form)
        if isinstance(session, LineSession):
            check = bind(QtWidgets.QCheckBox(self.form), 'setText', 'Continue drawing')
            check.setObjectName("unistation_continue_line")
            check.setChecked(session.continue_drawing)
            check.toggled.connect(self.set_continue_drawing)
            layout.addWidget(check)
        if wire:
            segment = bind(QtWidgets.QGroupBox(self.form), 'setTitle', 'Segment type')
            segment_layout = QtWidgets.QHBoxLayout(segment)
            arc_type = bind(QtWidgets.QRadioButton(segment), 'setText', 'Arc')
            line_type = bind(QtWidgets.QRadioButton(segment), 'setText', 'Line')
            arc_type.setObjectName('unistation_wire_arc')
            line_type.setObjectName('unistation_wire_line')
            line_type.setChecked(True)
            arc_type.toggled.connect(session.set_arc_enabled)
            segment_layout.addWidget(arc_type)
            segment_layout.addWidget(line_type)
            layout.addWidget(segment)
            for text, name, callback in (
                    (QT_TRANSLATE_NOOP('UniStation', 'Finish wire'), "unistation_finish_wire", session.finish),
                    (QT_TRANSLATE_NOOP('UniStation', 'Close contour'), "unistation_close_contour", session.close_contour)):
                button = translated_button(text)
                button.setObjectName(name)
                button.setAutoDefault(False)
                button.setDefault(False)
                button.clicked.connect(callback)
                layout.addWidget(button)
        reset_button = translated_button('Reset')
        reset_button.setObjectName("unistation_reset")
        reset_button.setAutoDefault(False)
        reset_button.clicked.connect(lambda: reset(expected=session, source="task"))
        layout.addWidget(reset_button)

    def set_continue_drawing(self, checked):
        self.session.continue_drawing = checked

    def reset_input(self):
        from unistation.coordinate_input import reset_for
        reset_for(self.session)

    def getStandardButtons(self):
        return QtWidgets.QDialogButtonBox.Close

    def reject(self):
        cancel()
        return True

    def isAllowedAlterDocument(self):
        return False

    def isAllowedAlterView(self):
        return True

    def isAllowedAlterSelection(self):
        return False


def _content_widgets(content):
    """Normalize getDialogContent() to QWidget items without assuming a list."""
    if content is None:
        return ()
    if isinstance(content, (list, tuple)):
        return tuple(content)
    return (content,)


def _dialog_shows_form(form, dialog_scope=None):
    """True when the active task shows this command's form widget.

    activeDialog() is only a bool. activeTaskDialog() is a different Python
    wrapper on every call, so ownership is the form QWidget from
    getDialogContent(), either as that widget or as its contained form.
    """
    if form is None:
        return False
    try:
        if dialog_scope is not None:
            dialog = dialog_scope.active_task()
        else:
            # Retain active-document introspection for existing diagnostic macros.
            if not Gui.Control.activeDialog():
                return False
            dialog = Gui.Control.activeTaskDialog()
        content = None if dialog is None else dialog.getDialogContent()
    except Exception as exc:
        _report_cleanup_error(exc)
        return False
    try:
        from shiboken6 import getCppPointer
    except ImportError:
        try:
            from shiboken2 import getCppPointer
        except ImportError:
            getCppPointer = None

    for widget in _content_widgets(content):
        if widget is form:
            return True
        if not isinstance(widget, QtWidgets.QWidget):
            continue
        try:
            if widget.isAncestorOf(form):
                return True
            if getCppPointer is not None and getCppPointer(widget) == getCppPointer(form):
                return True
        except (RuntimeError, TypeError):
            continue
    return False


def _close_task_dialog(form, dialog_scope):
    """Close only our form in its original scope, never an active-doc fallback."""
    try:
        if dialog_scope is not None and _dialog_shows_form(form, dialog_scope):
            return dialog_scope.close()
    except Exception as exc:
        _report_cleanup_error(exc)
    return False


def _release_failed_start(backend, session):
    """Release this failed command while preserving the original start error."""
    try:
        if session is not None:
            session.cancel()
        elif backend is not None:
            backend.close()
    except Exception as exc:
        _report_cleanup_error(exc)


def _close_save_filter_supported(version):
    try:
        parts = tuple(int(part) for part in version[:3])
        return parts == (1, 1, 4) or parts[:2] == (26, 3)
    except (TypeError, ValueError):
        return False


def start(kind="line"):
    global _session
    if kind not in ("line", "wire", "circle", "arc", "move", "copy"):
        raise ValueError(tr('Unknown command: ') + kind)
    cancel()
    if not App.ActiveDocument or Gui.Control.activeDialog():
        raise RuntimeError(tr('Open a document and finish the current task first'))
    if getattr(App, "activeDraftCommand", None):
        raise RuntimeError(tr('Finish the current Draft command first'))
    active_index = None
    active_style = None
    active_weight = None
    is_transform = kind in ("move", "copy")
    if is_transform:
        from unistation.transform_gui import selected_objects, transform_levels, TransformBackend
        objects = selected_objects()
        transform_levels(App.ActiveDocument, objects, copy=kind == "copy")
    else:
        from unistation.attributes import drawing_snapshot, placement_level_id
        placement_level_id(App.ActiveDocument)
        drawing = drawing_snapshot(App.ActiveDocument)
        active_index, active_style, active_weight = (
            drawing.color_index, drawing.style, drawing.weight_index)
    import AxisFlow
    required = ("getPoint", "endSession", "setPlane", "isActive")
    if kind in ("line", "wire", "circle"):
        required += ("confirm", "setBasePoint")
    if kind in ("circle", "arc"):
        required += ("getCompassInfo",)
    if kind == "wire":
        required += ("getCompassInfo", "setMode")
    for name in required:
        if not callable(getattr(AxisFlow, name, None)):
            raise RuntimeError(tr('Incompatible AxisFlow: missing ') + name)
    if AxisFlow.isActive():
        raise RuntimeError(tr('Finish the current AxisFlow session first'))
    import WorkingPlane
    wp = WorkingPlane.get_working_plane()
    AxisFlow.setPlane(wp.u, wp.v, wp.axis)
    backend = None
    session = None
    try:
        if is_transform:
            backend = TransformBackend(AxisFlow, objects)
        else:
            backend = Backend(AxisFlow, active_color_index=active_index,
                              active_line_style=active_style, active_line_weight=active_weight,
                              active_color_rgb=drawing.color_rgb, active_line_width=drawing.line_width,
                              drawing=True)
        session_type = {"line": LineSession, "wire": WireSession,
                        "circle": CircleSession, "arc": ArcSession,
                        "move": TransformSession, "copy": TransformSession}[kind]
        options = {}
        if is_transform:
            options["copy"] = kind == "copy"
        if kind in ("circle", "arc"):
            backend.circle_rotation = App.Rotation(wp.u, wp.v, wp.axis, "ZXY")
            options["normal"] = tuple(wp.axis)
        session = session_type(backend, AxisFlow, origin=App.Vector(wp.position), **options)
        _session = session
        backend.panel = Panel(AxisFlow, session)
        backend.dialog_scope.show(backend.panel)
        if _close_save_filter_supported(App.Version()):
            backend.close_save_filter = _CloseSaveFilter(session)
        backend.timer.start()
        session.start()
    except Exception:
        _release_failed_start(backend, session)
        raise


def _console_warning(text):
    App.Console.PrintWarning(text)


def _console_error(text):
    App.Console.PrintError(text)


def _console_log(text):
    App.Console.PrintLog(text)


def _report_start_failure(exc, warning=False, log_traceback=False):
    """Show the startup refusal. The console category stays warning or error."""
    message = str(exc)
    try:
        Gui.getMainWindow().statusBar().showMessage(message, 8000)
    except Exception as status_exc:
        _report_cleanup_error(status_exc)
    text = "UniStation: " + message + "\n"
    if warning:
        _console_warning(text)
    else:
        _console_error(text)
    if log_traceback:
        import traceback
        trace = traceback.format_exc()
        if not trace.endswith("\n"):
            trace += "\n"
        _console_log(trace)


def _activate_input(kind):
    from unistation.levels import LevelUnavailableError

    try:
        start(kind)
    except LevelUnavailableError as exc:
        _report_start_failure(exc, warning=True)
    except Exception as exc:
        _report_start_failure(exc, log_traceback=True)


class LineCommand:
    def GetResources(self):
        return {"Pixmap": str(_ICON_DIR / "line.svg"),
                "MenuText": QT_TRANSLATE_NOOP('UniStation_Line', 'UniStation Line'),
                "ToolTip": QT_TRANSLATE_NOOP('UniStation_Line', 'Create a two-point Draft line using AxisFlow')}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        _activate_input("line")


class WireCommand(LineCommand):
    def GetResources(self):
        return {"Pixmap": str(_ICON_DIR / "wire.svg"),
                "MenuText": QT_TRANSLATE_NOOP('UniStation_Wire', 'UniStation Wire'),
                "ToolTip": QT_TRANSLATE_NOOP('UniStation_Wire', 'Create an open or closed Draft polyline using AxisFlow')}

    def Activated(self):
        _activate_input("wire")


class CircleCommand(LineCommand):
    def GetResources(self):
        return {"Pixmap": str(_ICON_DIR / "circle.svg"),
                "MenuText": QT_TRANSLATE_NOOP('UniStation_Circle', 'UniStation Circle'),
                "ToolTip": QT_TRANSLATE_NOOP('UniStation_Circle', 'Create a Draft circle from center and radius point using AxisFlow')}

    def Activated(self):
        _activate_input("circle")


class ArcCommand(LineCommand):
    def GetResources(self):
        return {"Pixmap": str(_ICON_DIR / "arc.svg"),
                "MenuText": QT_TRANSLATE_NOOP('UniStation_Arc', 'UniStation Arc'),
                "ToolTip": QT_TRANSLATE_NOOP('UniStation_Arc', 'Create a Draft arc through start, through-point and end using AxisFlow')}

    def Activated(self):
        _activate_input("arc")


class TransformCommand(LineCommand):
    def __init__(self, copy=False):
        self.kind = "copy" if copy else "move"

    def GetResources(self):
        if self.kind == "copy":
            label = QT_TRANSLATE_NOOP("UniStation_Copy", "UniStation Copy")
            tip = QT_TRANSLATE_NOOP("UniStation_Copy", "Select independent whole objects, then pick base and target using AxisFlow")
        else:
            label = QT_TRANSLATE_NOOP("UniStation_Move", "UniStation Move")
            tip = QT_TRANSLATE_NOOP("UniStation_Move", "Select independent whole objects, then pick base and target using AxisFlow")
        return {"Pixmap": str(_ICON_DIR / (self.kind + ".svg")),
                "MenuText": label,
                "ToolTip": tip}

    def Activated(self):
        _activate_input(self.kind)


class PendingCommand:
    """Visible placeholders; even a forced activation must leave the model alone."""

    def __init__(self, kind, label, tip):
        self.kind = kind
        self.label = label
        self.tip = tip

    def GetResources(self):
        return {"Pixmap": str(_ICON_DIR / (self.kind + ".svg")),
                "MenuText": self.label,
                "ToolTip": self.tip}

    def IsActive(self):
        return False

    def Activated(self):
        pass


class CancelCommand:
    def GetResources(self):
        return {"CmdType": "ForEdit NoTransaction",
                "MenuText": QT_TRANSLATE_NOOP('UniStation_Cancel', 'Cancel Command'),
                "ToolTip": QT_TRANSLATE_NOOP('UniStation_Cancel', 'Cancel the current UniStation input')}

    def IsActive(self):
        return active_input() is not None

    def Activated(self):
        cancel()


class ResetCommand(CancelCommand):
    def GetResources(self):
        return {"CmdType": "ForEdit NoTransaction",
                "MenuText": QT_TRANSLATE_NOOP('UniStation_Reset', 'Reset'),
                "ToolTip": QT_TRANSLATE_NOOP('UniStation_Reset',
                    'Send Reset to the current command: step back, then exit on another Reset')}

    def Activated(self):
        reset(source="menu")


def register():
    Gui.addCommand("UniStation_Line", LineCommand())
    Gui.addCommand("UniStation_Wire", WireCommand())
    Gui.addCommand("UniStation_Circle", CircleCommand())
    Gui.addCommand("UniStation_Arc", ArcCommand())
    Gui.addCommand("UniStation_Rectangle", PendingCommand("rectangle",
        QT_TRANSLATE_NOOP("UniStation_Rectangle", "Rectangle"),
        QT_TRANSLATE_NOOP("UniStation_Rectangle", "Rectangle — not available yet")))
    Gui.addCommand("UniStation_Freeform", PendingCommand("freeform",
        QT_TRANSLATE_NOOP("UniStation_Freeform", "Freeform Shape"),
        QT_TRANSLATE_NOOP("UniStation_Freeform", "Freeform Shape — not available yet")))
    Gui.addCommand("UniStation_Move", TransformCommand())
    Gui.addCommand("UniStation_Copy", TransformCommand(copy=True))
    Gui.addCommand("UniStation_Scale", PendingCommand("scale",
        QT_TRANSLATE_NOOP("UniStation_Scale", "Scale"),
        QT_TRANSLATE_NOOP("UniStation_Scale", "Scale — not available yet")))
    Gui.addCommand("UniStation_Rotate", PendingCommand("rotate",
        QT_TRANSLATE_NOOP("UniStation_Rotate", "Rotate"),
        QT_TRANSLATE_NOOP("UniStation_Rotate", "Rotate — not available yet")))
    Gui.addCommand("UniStation_Mirror", PendingCommand("mirror",
        QT_TRANSLATE_NOOP("UniStation_Mirror", "Mirror"),
        QT_TRANSLATE_NOOP("UniStation_Mirror", "Mirror — not available yet")))
    Gui.addCommand("UniStation_Array", PendingCommand("array",
        QT_TRANSLATE_NOOP("UniStation_Array", "Array"),
        QT_TRANSLATE_NOOP("UniStation_Array", "Array — not available yet")))
    Gui.addCommand("UniStation_Cancel", CancelCommand())
    Gui.addCommand("UniStation_Reset", ResetCommand())
