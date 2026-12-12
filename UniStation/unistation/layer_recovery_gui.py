"""One appearance choice when UniStation becomes active on a document."""

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

from unistation import preferences
from unistation.i18n import tr
from unistation.layer_recovery import apply_plan, prepare, same_plan


_controller = None


class RecoveryDialog(QtWidgets.QDialog):
    def __init__(self, plan, parent):
        super().__init__(parent)
        self.setObjectName("unistation_layer_recovery")
        self.setModal(False)
        self.setWindowTitle(tr("UniStation appearance"))
        layout = QtWidgets.QVBoxLayout(self)
        message = QtWidgets.QLabel(tr(
            "Draft changed {0} appearance values on UniStation elements."
        ).format(len(plan.edits)))
        message.setWordWrap(True)
        layout.addWidget(message)
        buttons = QtWidgets.QHBoxLayout()
        self.restore = QtWidgets.QPushButton(tr("Restore UniStation"))
        self.restore.setObjectName("unistation_restore_appearance")
        self.keep = QtWidgets.QPushButton(tr("Keep Draft appearance"))
        self.keep.setObjectName("unistation_keep_draft_appearance")
        self.restore.clicked.connect(self.accept)
        self.keep.clicked.connect(self.reject)
        buttons.addWidget(self.restore)
        buttons.addWidget(self.keep)
        layout.addLayout(buttons)


class RecoveryController:
    def __init__(self):
        self.timer = QtCore.QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._run)
        self.scheduled = None
        self.handled = None
        self.dialog = None
        self.plan = None
        App.addDocumentObserver(self)

    def detach(self):
        self.timer.stop()
        self.scheduled = None
        self.handled = None
        self._close_dialog()
        try:
            App.removeDocumentObserver(self)
        except (RuntimeError, ReferenceError):
            pass

    def reset_entry(self):
        self.timer.stop()
        self.scheduled = None
        self.handled = None
        self._close_dialog()

    def schedule(self, document):
        if document is None:
            return
        if self.dialog is not None and self.plan is not None and self.plan.document_name == document.Name:
            return
        if self.handled == document.Name:
            return
        self.scheduled = document.Name
        self.timer.start(0)

    def slotActivateDocument(self, _document):
        document = App.ActiveDocument
        if document is None:
            self.timer.stop()
            self.scheduled = None
            self._close_dialog()
            return
        if self.plan is not None and self.plan.document_name != document.Name:
            self._close_dialog()
        if self.handled not in (None, document.Name):
            self.handled = None
        self.schedule(document)

    def slotDeletedDocument(self, document):
        name = getattr(document, "Name", None)
        if not name:
            return
        if self.scheduled == name:
            self.timer.stop()
            self.scheduled = None
        if self.handled == name:
            self.handled = None
        if self.plan is not None and self.plan.document_name == name:
            self._close_dialog()

    def _run(self):
        name = self.scheduled
        self.scheduled = None
        if _controller is not self:
            return
        document = App.ActiveDocument
        if document is None or document.Name != name:
            return
        if self.handled == name or self.dialog is not None:
            return
        self.handled = name
        if _busy(document):
            return
        try:
            plan = prepare(document)
        except Exception as exc:
            _warn(exc)
            return
        if not plan.edits or _controller is not self:
            return
        if preferences.appearance_recovery() == preferences.ASK:
            self.plan = plan
            self.dialog = RecoveryDialog(plan, Gui.getMainWindow())
            self.dialog.finished.connect(self._finished)
            self.dialog.show()
            return
        try:
            apply_plan(document, plan)
        except Exception as exc:
            _warn(exc)

    def _finished(self, result):
        dialog = self.dialog
        plan = self.plan
        self.dialog = None
        self.plan = None
        if dialog is not None:
            dialog.deleteLater()
        accepted = int(QtWidgets.QDialog.Accepted)
        if plan is None or int(result) != accepted or _controller is not self:
            return
        document = App.ActiveDocument
        if document is None or _busy(document):
            return
        try:
            if not same_plan(document, plan):
                return
            apply_plan(document, plan)
        except Exception as exc:
            _warn(exc)

    def _close_dialog(self):
        dialog = self.dialog
        if dialog is not None:
            dialog.reject()


def activate():
    global _controller
    if _controller is None:
        _controller = RecoveryController()
    else:
        _controller.reset_entry()
    _controller.schedule(App.ActiveDocument)


def deactivate():
    global _controller
    controller = _controller
    _controller = None
    if controller is not None:
        controller.detach()


def _busy(document):
    if document.HasPendingTransaction:
        return True
    try:
        if Gui.Control.activeDialog():
            return True
        from unistation.gui import active_input
        return active_input() is not None
    except Exception:
        return True


def _warn(exc):
    App.Console.PrintWarning(
        tr("UniStation could not restore appearance: {0}").format(exc) + "\n")
