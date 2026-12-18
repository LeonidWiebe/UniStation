"""Document task ownership with doubles; no FreeCAD/Qt/AxisFlow import or GUI."""
import ast
import copy
import importlib.util
from pathlib import Path
import sys
from types import MethodType, ModuleType, SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'UniStation/unistation'
SPEC = importlib.util.spec_from_file_location('task_dialogs', SOURCE / 'task_dialogs.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
TaskDialogScope = MODULE.TaskDialogScope


def load_functions(filename, names, namespace, class_name=None):
    """Use actual teardown bodies without executing modules' Qt/Coin imports."""
    tree = ast.parse((SOURCE / filename).read_text(encoding='utf-8-sig'))
    nodes = tree.body
    if class_name:
        nodes = next(node.body for node in nodes if isinstance(node, ast.ClassDef) and node.name == class_name)
    functions = [copy.deepcopy(node) for node in nodes if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in functions} != set(names):
        raise AssertionError('Requested production functions not found')
    exec(compile(ast.fix_missing_locations(ast.Module(body=functions, type_ignores=[])), filename, 'exec'), namespace)


class Widget:
    def __init__(self, children=(), pointer=None):
        self.children = children
        self.pointer = pointer if pointer is not None else id(self)

    def isAncestorOf(self, form):
        return form in self.children


class Control:
    def __init__(self, app, documents, scoped):
        self.app, self.documents, self.scoped = app, documents, scoped
        self.tasks, self.calls = {}, []
        self.failure = None

    def key(self, args):
        if self.failure:
            raise self.failure
        if self.scoped:
            if len(args) != 1:
                raise TypeError('Expected explicit original GUI document')
            return args[0].Document.Name
        if args:
            raise TypeError('Legacy API takes no GUI document')
        return 'global'

    def activeDialog(self, *args):
        key = self.key(args)
        self.calls.append(('active', key))
        return key in self.tasks

    def activeTaskDialog(self, *args):
        key = self.key(args)
        self.calls.append(('task', key))
        content = self.tasks.get(key)
        # A fresh wrapper each time, as in FreeCAD. Ownership is the QWidget.
        return None if content is None else SimpleNamespace(getDialogContent=lambda: content)

    def showDialog(self, panel, *args):
        key = self.key(args)
        if key in self.tasks:
            raise RuntimeError('Active task dialog found')
        self.calls.append(('show', key))
        self.tasks[key] = panel.form

    def closeDialog(self, *args):
        key = self.key(args)
        self.calls.append(('close', key))
        self.tasks.pop(key, None)


class TaskDialogTests(unittest.TestCase):
    def fixture(self, version):
        a, b = SimpleNamespace(Name='A'), SimpleNamespace(Name='B')
        app = SimpleNamespace(ActiveDocument=a, Version=lambda: version,
                              listDocuments=lambda: documents, removeDocumentObserver=lambda _: None)
        documents = {'A': a, 'B': b}
        gui_docs = {name: SimpleNamespace(Document=doc) for name, doc in documents.items()}
        control = Control(app, gui_docs, version[:2] == ['26', '3'])
        gui = SimpleNamespace(Control=control, getDocument=lambda name: gui_docs.get(name),
                              Selection=SimpleNamespace(clearPreselection=lambda: None))
        errors = []
        namespace = {'Gui': gui, 'QtWidgets': SimpleNamespace(QWidget=Widget), '_report_cleanup_error': errors.append}
        load_functions('gui.py', ['_content_widgets', '_dialog_shows_form', '_close_task_dialog'], namespace)
        scope = TaskDialogScope(app, gui, a)
        return SimpleNamespace(app=app, gui=gui, documents=documents, gui_docs=gui_docs,
                               control=control, scope=scope, a=a, b=b, errors=errors, ns=namespace)

    def setUp(self):
        shiboken = ModuleType('shiboken6')
        shiboken.getCppPointer = lambda obj: (obj.pointer,)
        self.patcher = mock.patch.dict(sys.modules, {'shiboken6': shiboken})
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def versions(self):
        return (['1', '1', '4'], ['26', '3', '0'])

    def test_show_uses_original_scope_for_both_api_families(self):
        for version in self.versions():
            with self.subTest(version=version):
                f = self.fixture(version)
                form = Widget()
                f.scope.show(SimpleNamespace(form=form))
                key = 'A' if f.scope.scoped else 'global'
                self.assertIs(f.control.tasks[key], form)
                self.assertEqual(f.control.calls, [('show', key)])

    def test_document_switch_closes_a_and_preserves_foreign_b(self):
        f = self.fixture(['26', '3', '0'])
        own, foreign = Widget(), Widget()
        f.scope.show(SimpleNamespace(form=own))
        f.control.tasks['B'] = foreign
        f.app.ActiveDocument = f.b
        self.assertTrue(f.ns['_close_task_dialog'](own, f.scope))
        self.assertEqual(f.control.tasks, {'B': foreign})
        self.assertEqual(f.control.calls[-3:], [('active', 'A'), ('task', 'A'), ('close', 'A')])
        f.app.ActiveDocument = f.a
        self.assertFalse(f.ns['_close_task_dialog'](own, f.scope))
        self.assertEqual(f.control.tasks, {'B': foreign})

    def test_foreign_form_in_same_scope_is_never_closed(self):
        for version in self.versions():
            with self.subTest(version=version):
                f = self.fixture(version)
                foreign = Widget()
                key = 'A' if f.scope.scoped else 'global'
                f.control.tasks[key] = foreign
                self.assertFalse(f.ns['_close_task_dialog'](Widget(), f.scope))
                self.assertIs(f.control.tasks[key], foreign)
                self.assertFalse(any(action == 'close' for action, _ in f.control.calls))

    def test_widget_container_pointer_and_fresh_task_wrapper_ownership(self):
        for content_kind in ('widget', 'list', 'container', 'pointer'):
            with self.subTest(content=content_kind):
                f = self.fixture(['26', '3', '0'])
                form = Widget()
                content = {'widget': form, 'list': [form], 'container': Widget([form]),
                           'pointer': Widget(pointer=form.pointer)}[content_kind]
                f.control.tasks['A'] = content
                self.assertTrue(f.ns['_close_task_dialog'](form, f.scope))
                self.assertNotIn('A', f.control.tasks)

    def test_deleted_document_and_reused_name_never_fall_back(self):
        for reused in (False, True):
            with self.subTest(reused=reused):
                f = self.fixture(['26', '3', '0'])
                f.documents.pop('A')
                if reused:
                    f.documents['A'] = SimpleNamespace(Name='A')
                f.app.ActiveDocument = f.b
                foreign = Widget()
                f.control.tasks['B'] = foreign
                self.assertFalse(f.ns['_close_task_dialog'](Widget(), f.scope))
                self.assertEqual(f.control.calls, [])
                self.assertIs(f.control.tasks['B'], foreign)

    def test_destroyed_gui_document_is_not_used(self):
        f = self.fixture(['26', '3', '0'])

        class Destroyed:
            @property
            def Document(self):
                raise ReferenceError('GUI document destroyed')

        f.scope.gui_document = Destroyed()
        self.assertIsNone(f.scope.active_task())
        self.assertFalse(f.scope.close())
        self.assertEqual(f.control.calls, [])

    def test_legacy_closes_owned_global_task_even_after_source_deleted(self):
        f = self.fixture(['1', '1', '4'])
        form = Widget()
        f.control.tasks['global'] = form
        f.documents.pop('A')
        f.app.ActiveDocument = f.b
        self.assertTrue(f.ns['_close_task_dialog'](form, f.scope))
        self.assertEqual(f.control.calls[-1], ('close', 'global'))

    def test_type_error_is_reported_without_active_document_retry(self):
        f = self.fixture(['26', '3', '0'])
        f.control.failure = TypeError('document API failed')
        self.assertFalse(f.ns['_close_task_dialog'](Widget(), f.scope))
        self.assertEqual(len(f.errors), 1)
        self.assertEqual(f.control.calls, [])

    def test_close_failure_is_reported(self):
        f = self.fixture(['26', '3', '0'])
        form = Widget()
        f.control.tasks['A'] = form
        f.gui.Control.closeDialog = mock.Mock(side_effect=RuntimeError('close failed'))
        self.assertFalse(f.ns['_close_task_dialog'](form, f.scope))
        self.assertEqual(len(f.errors), 1)
        self.assertIs(f.control.tasks['A'], form)

    def test_missing_form_or_scope_never_closes(self):
        f = self.fixture(['26', '3', '0'])
        self.assertFalse(f.ns['_close_task_dialog'](None, f.scope))
        self.assertFalse(f.ns['_close_task_dialog'](Widget(), None))
        self.assertEqual(f.control.calls, [])

    def test_show_refuses_changed_or_deleted_source_document(self):
        for version in self.versions():
            for deleted in (False, True):
                with self.subTest(version=version, deleted=deleted):
                    f = self.fixture(version)
                    if deleted:
                        f.documents.pop('A')
                    else:
                        f.app.ActiveDocument = f.b
                    with self.assertRaises(RuntimeError):
                        f.scope.show(SimpleNamespace(form=Widget()))
                    self.assertEqual(f.control.calls, [])

    def test_unqualified_future_api_is_not_guessed(self):
        for version in (['26', '4', '0'], ['27', '1', '0'], ['1', '2', '0']):
            with self.subTest(version=version), self.assertRaises(RuntimeError):
                self.fixture(version)

    def test_actual_owner_teardowns_are_idempotent_and_preserve_b(self):
        for owner in ('geometry', 'locate', 'attributes'):
            for version in self.versions():
                with self.subTest(owner=owner, version=version):
                    f = self.fixture(version)
                    form = Widget()
                    key = 'A' if f.scope.scoped else 'global'
                    f.control.tasks[key] = form
                    if f.scope.scoped:
                        foreign = Widget()
                        f.control.tasks['B'] = foreign
                    f.app.ActiveDocument = f.b
                    gui_module = ModuleType('unistation.gui')
                    gui_module._close_task_dialog = f.ns['_close_task_dialog']
                    package = ModuleType('unistation')
                    package.__path__ = []
                    with mock.patch.dict(sys.modules, {'unistation': package, 'unistation.gui': gui_module}):
                        obj = SimpleNamespace(closed=False, dialog_scope=f.scope, panel=SimpleNamespace(form=form))
                        ns = {'App': f.app, 'Gui': f.gui, '_close_task_dialog': f.ns['_close_task_dialog'],
                              '_report_cleanup_error': f.errors.append}
                        if owner == 'geometry':
                            obj.timer = None
                            obj.close_save_filter = mock.Mock()
                            close_save_filter = obj.close_save_filter
                            obj._node_attached = obj._graph_held = obj._in_delete_notification = False
                            obj._observing = True
                            f.gui.removeDocumentObserver = mock.Mock()
                            ns['_session'] = SimpleNamespace(backend=obj)
                            load_functions('gui.py', ['close', '_cleanup_step', '_remove_document_observer'],
                                           ns, 'Backend')
                            obj._cleanup_step = MethodType(ns['_cleanup_step'], obj)
                            obj._remove_document_observer = MethodType(ns['_remove_document_observer'], obj)
                            action = MethodType(ns['close'], obj)
                        elif owner == 'locate':
                            ns['_current'] = obj
                            obj.timer = SimpleNamespace(stop=lambda: None)
                            for name in ('_remove_callback', '_remove_filter', '_remove_marker', '_restore_cursor',
                                         '_restore_popup', '_remove_observer'):
                                setattr(obj, name, lambda: None)
                            obj.accepted = obj.panel_shown = True
                            obj.task = None
                            load_functions('locate.py', ['stop'], ns, '_Session')
                            action = MethodType(ns['stop'], obj)
                        else:
                            ns['_current'] = obj
                            obj.locator = None
                            obj.form = form
                            load_functions('change_attributes_gui.py', ['cancel', 'stop'], ns, 'ChangeAttributesTask')
                            obj.stop = MethodType(ns['stop'], obj)
                            action = MethodType(ns['cancel'], obj)
                        action()
                        action()
                        if owner == 'geometry':
                            f.gui.removeDocumentObserver.assert_called_once_with(obj)
                            close_save_filter.stop.assert_called_once_with()
                    self.assertTrue(obj.closed)
                    self.assertNotIn(key, f.control.tasks)
                    self.assertEqual(sum(name == 'close' for name, _ in f.control.calls), 1)
                    if f.scope.scoped:
                        self.assertIs(f.control.tasks['B'], foreign)
                    self.assertEqual(f.errors, [])

    def test_geometry_observer_detaches_after_document_callback(self):
        events, pending, errors = [], [], []
        document, node = object(), object()
        notification = SimpleNamespace(Document=document)
        obj = SimpleNamespace(
            doc=document, closed=False, _observing=True, _in_delete_notification=False,
            _node_attached=True, _graph_held=True, node=node, panel=None, dialog_scope=None,
            close_save_filter=None,
            timer=SimpleNamespace(stop=lambda: events.append('stop timer')),
            graph=SimpleNamespace(removeChild=lambda child: events.append(('remove preview', child)),
                                  unref=lambda: events.append('unref graph')),
        )
        session = SimpleNamespace(backend=obj)

        def cancel():
            events.append('cancel input')
            obj.close()

        def close_task(*args):
            events.append('close task')
            self.assertEqual(pending, [])
            obj.slotDeletedDocument(notification)

        ns = {
            'Gui': SimpleNamespace(removeDocumentObserver=lambda observer: events.append(('remove', observer))),
            'QtCore': SimpleNamespace(QTimer=SimpleNamespace(singleShot=lambda _, cb: pending.append(cb))),
            '_session': session, '_report_cleanup_error': errors.append,
            'cancel': cancel, '_close_task_dialog': close_task,
        }
        methods = ['slotDeletedDocument', 'close', '_cleanup_step', '_remove_document_observer']
        load_functions('gui.py', methods, ns, 'Backend')
        for name in methods:
            setattr(obj, name, MethodType(ns[name], obj))

        obj.slotDeletedDocument(SimpleNamespace(Document=object()))
        self.assertEqual(events, [])
        obj.slotDeletedDocument(notification)
        obj.slotDeletedDocument(notification)
        self.assertEqual(events, ['cancel input', 'stop timer', ('remove preview', node), 'unref graph', 'close task'])
        self.assertTrue(obj.closed and obj._observing)
        self.assertIsNone(ns['_session'])
        self.assertEqual(len(pending), 1)

        ns['_session'] = new_session = object()
        pending[0]()
        self.assertEqual(events[-1], ('remove', obj))
        self.assertFalse(obj._observing)
        self.assertIs(ns['_session'], new_session)
        self.assertEqual(errors, [])

    def test_close_confirmation_save_cancels_only_its_live_geometry_session(self):
        class MessageBox:
            StandardButton = SimpleNamespace(Save=SimpleNamespace(value=2048))

            def __init__(self, parent, name='confirmSave'):
                self.parent = parent
                self.name = name
                self.finished = mock.Mock()
                self.destroyed = mock.Mock()

            def parentWidget(self):
                return self.parent

            def objectName(self):
                return self.name

        tree = ast.parse((SOURCE / 'gui.py').read_text(encoding='utf-8-sig'))
        watcher = next(node for node in tree.body
                       if isinstance(node, ast.ClassDef) and node.name == '_CloseSaveFilter')
        viewer, direct, show = object(), object(), object()
        event = SimpleNamespace(type=lambda: show)
        owner = SimpleNamespace(inherits=lambda name: name == 'Gui::View3DInventor',
                                isAncestorOf=lambda widget: widget is viewer)
        foreign = SimpleNamespace(inherits=owner.inherits, isAncestorOf=lambda widget: False)
        app = mock.Mock()
        errors = []
        session = SimpleNamespace(cancel=mock.Mock(), backend=SimpleNamespace(
            view=SimpleNamespace(graphicsView=lambda: viewer)))
        ns = {
            'QtCore': SimpleNamespace(QObject=object, Slot=lambda *args: lambda method: method,
                                      QEvent=SimpleNamespace(Type=SimpleNamespace(Show=show)),
                                      Qt=SimpleNamespace(ConnectionType=SimpleNamespace(DirectConnection=direct))),
            'QtWidgets': SimpleNamespace(QApplication=SimpleNamespace(instance=lambda: app),
                                         QMessageBox=MessageBox),
            '_session': session, '_report_cleanup_error': errors.append,
        }
        exec(compile(ast.Module(body=[watcher], type_ignores=[]), 'gui.py', 'exec'), ns)
        hook = ns['_CloseSaveFilter'](session)
        app.installEventFilter.assert_called_once_with(hook)
        for box in (MessageBox(foreign), MessageBox(owner, 'unrelatedSave'), MessageBox(None)):
            self.assertFalse(hook.eventFilter(box, event))
            box.finished.connect.assert_not_called()

        box = MessageBox(owner)
        self.assertFalse(hook.eventFilter(box, event))
        self.assertFalse(hook.eventFilter(box, event))
        box.finished.connect.assert_called_once_with(hook._finished, direct)
        finish = box.finished.connect.call_args.args[0]
        destroy = box.destroyed.connect.call_args.args[0]
        finish(4194304)  # QMessageBox.Cancel
        session.cancel.assert_not_called()
        destroy()

        next_box = MessageBox(owner)
        self.assertFalse(hook.eventFilter(next_box, event))
        next_finish = next_box.finished.connect.call_args.args[0]
        ns['_session'] = new_session = SimpleNamespace(cancel=mock.Mock())
        next_finish(MessageBox.StandardButton.Save.value)
        session.cancel.assert_not_called()
        new_session.cancel.assert_not_called()
        next_box.destroyed.connect.call_args.args[0]()

        ns['_session'] = session
        final_box = MessageBox(owner)
        self.assertFalse(hook.eventFilter(final_box, event))
        final_finish = final_box.finished.connect.call_args.args[0]
        final_finish(MessageBox.StandardButton.Save.value)
        session.cancel.assert_called_once_with()
        hook.stop()
        app.removeEventFilter.assert_called_once_with(hook)
        final_finish(MessageBox.StandardButton.Save.value)
        session.cancel.assert_called_once_with()
        self.assertEqual(errors, [])

    def test_close_save_filter_supported_versions(self):
        namespace = {}
        load_functions('gui.py', ['_close_save_filter_supported'], namespace)
        supported = namespace['_close_save_filter_supported']
        for version in (('1', '1', '4', '20260928'), ('26', '3', '0', '20261203')):
            self.assertTrue(supported(version), version)
        for version in (('1', '1', '3'), ('1', '1', '5'), ('26', '2', '0'), (), None):
            self.assertFalse(supported(version), version)

    def test_change_attributes_delayed_cancel_preserves_new_owner(self):
        for version in self.versions():
            with self.subTest(version=version):
                f = self.fixture(version)
                old_form, new_form = Widget(), Widget()
                old = SimpleNamespace(closed=False, locator=None, form=old_form, dialog_scope=f.scope)
                new = SimpleNamespace(closed=False, form=new_form)
                f.app.ActiveDocument = f.b
                if f.scope.scoped:
                    f.control.tasks.update(A=old_form, B=new_form)
                else:
                    f.control.tasks['global'] = new_form
                ns = {'App': f.app, '_current': new}
                load_functions('change_attributes_gui.py', ['cancel', 'stop'], ns, 'ChangeAttributesTask')
                old.stop = MethodType(ns['stop'], old)
                gui_module = ModuleType('unistation.gui')
                gui_module._close_task_dialog = f.ns['_close_task_dialog']
                package = ModuleType('unistation')
                package.__path__ = []
                with mock.patch.dict(sys.modules, {'unistation': package, 'unistation.gui': gui_module}):
                    MethodType(ns['cancel'], old)()
                self.assertTrue(old.closed)
                self.assertIs(ns['_current'], new)
                self.assertFalse(new.closed)
                self.assertIs(f.control.tasks['B' if f.scope.scoped else 'global'], new_form)
                if f.scope.scoped:
                    self.assertNotIn('A', f.control.tasks)
                self.assertEqual(f.errors, [])


if __name__ == '__main__':
    unittest.main()
