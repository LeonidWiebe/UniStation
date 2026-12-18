"""One appearance choice when UniStation becomes active on a document."""

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

from unistation import preferences
from unistation.i18n import tr
from unistation.layer_recovery import apply_plan, prepare, same_plan


_controller = None
_BUSY_DELAY_MS = 250
_BUSY_LIMIT = 40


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
        self.entry = object()
        self.scheduled = None
        self.timer_entry = None
        self.wait_document = None
        self.wait_attempts = 0
        self.pending_plan = None
        self.saw_unreadable_busy = False
        self.unknown_busy = False
        self.finished = None
        self.dialog = None
        self.plan = None
        self.plan_document = None
        self.active_document = None
        App.addDocumentObserver(self)

    def detach(self):
        self._drop_wait()
        self._close_dialog()
        try:
            App.removeDocumentObserver(self)
        except (RuntimeError, ReferenceError):
            pass

    def reset_entry(self):
        self.timer.stop()
        self.entry = object()
        self.scheduled = None
        self.timer_entry = None
        self.wait_document = None
        self.wait_attempts = 0
        self.pending_plan = None
        self.saw_unreadable_busy = False
        self.unknown_busy = False
        self.finished = None
        self.active_document = None
        self._close_dialog()

    def _finished_for(self, document):
        done = self.finished
        return done is not None and done[0] is self.entry and done[1] is document

    def _mark_finished(self, document):
        self.finished = (self.entry, document)
        self.pending_plan = None
        self.timer.stop()
        self.scheduled = None
        self.timer_entry = None
        self.wait_document = None
        self.wait_attempts = 0
        self.saw_unreadable_busy = False
        self.unknown_busy = False

    def _same_live_document(self, document):
        if document is None or _controller is not self:
            return False
        try:
            name = document.Name
            listed = App.listDocuments().get(name)
        except (AttributeError, RuntimeError, ReferenceError):
            return False
        return listed is document and App.ActiveDocument is document

    def schedule(self, document):
        if not self._same_live_document(document):
            return
        if self._finished_for(document):
            return
        if self.dialog is not None and self.plan_document is document:
            return
        if self.wait_document is document:
            if not self.timer.isActive():
                self.scheduled = document.Name
                self.timer_entry = self.entry
                self.timer.start(_BUSY_DELAY_MS)
            return
        self.wait_document = document
        self.wait_attempts = 0
        self.pending_plan = None
        self.saw_unreadable_busy = False
        self.unknown_busy = False
        self.scheduled = document.Name
        self.timer_entry = self.entry
        # Observe the first free event turn. A transaction can open and close
        # before a delayed first poll; 250 ms is reserved for later retries.
        self.timer.start(0)

    def slotActivateDocument(self, _document):
        document = App.ActiveDocument
        if document is None:
            self.active_document = None
            self._drop_wait()
            self._close_dialog()
            return
        previous = self.active_document
        if previous is not None and previous is not document:
            # A real document switch starts a new logical entry. Merely
            # receiving another notification for the same document must not
            # reset the wait limit or a finished decision.
            self._drop_wait()
            self._close_dialog()
            self.entry = object()
            self.finished = None
        self.active_document = document
        if self.wait_document is not None and self.wait_document is not document:
            self._drop_wait()
        if self.plan_document is not None and self.plan_document is not document:
            self._close_dialog()
        self.schedule(document)

    def slotDeletedDocument(self, document):
        if document is None:
            return
        if self.active_document is document:
            self.active_document = None
        if self.wait_document is document or self.plan_document is document:
            self._drop_wait()
            self._close_dialog()
        finished = self.finished
        if finished is not None and finished[1] is document:
            self.finished = None

    def _drop_wait(self):
        self.timer.stop()
        self.scheduled = None
        self.timer_entry = None
        self.wait_document = None
        self.wait_attempts = 0
        self.pending_plan = None
        self.saw_unreadable_busy = False
        self.unknown_busy = False

    def _run(self):
        name = self.scheduled
        entry = self.timer_entry
        self.scheduled = None
        if entry is not self.entry or _controller is not self:
            return
        document = App.ActiveDocument
        if not self._same_live_document(document) or document.Name != name:
            return
        if self.wait_document is not None and document is not self.wait_document:
            return
        if self._finished_for(document) or self.dialog is not None:
            return
        reason = _busy(document)
        if reason:
            self._defer(document, reason)
            return
        self._act(document)

    def _defer(self, document, reason):
        if reason in ("dialog", "input") and self.pending_plan is None:
            if not self.saw_unreadable_busy and not self.unknown_busy:
                try:
                    self.pending_plan = prepare(document)
                except Exception as exc:
                    _warn(exc)
                    self._mark_finished(document)
                    return
        elif reason == "transaction":
            self.saw_unreadable_busy = True
        elif reason == "unknown":
            # An unreadable state cannot be used as evidence that a later
            # automatic write is safe, even if an older plan was stored.
            self.saw_unreadable_busy = True
            self.unknown_busy = True
        self.wait_attempts += 1
        if self.wait_attempts >= _BUSY_LIMIT:
            _warn(RuntimeError(tr("Finish the current task first.")))
            self._mark_finished(document)
            return
        self.wait_document = document
        self.scheduled = document.Name
        self.timer_entry = self.entry
        self.timer.start(_BUSY_DELAY_MS)

    def _act(self, document):
        stored = self.pending_plan
        try:
            plan = prepare(document)
            if not self._same_live_document(document):
                return
            if stored is not None and not same_plan(document, stored):
                self._mark_finished(document)
                return
        except Exception as exc:
            _warn(exc)
            self._mark_finished(document)
            return
        if not plan.edits:
            self._mark_finished(document)
            return
        automatic = preferences.appearance_recovery() != preferences.ASK
        if automatic and (self.unknown_busy or (stored is None and self.saw_unreadable_busy)):
            # A transaction hides whether the visible mismatch is still the
            # original one. Do not write until that case is decided.
            _warn(RuntimeError(tr("Finish the current task first.")))
            self._mark_finished(document)
            return
        self._mark_finished(document)
        if not automatic:
            self.plan = plan
            self.plan_document = document
            self.dialog = RecoveryDialog(plan, Gui.getMainWindow())
            self.dialog.finished.connect(self._finished)
            self.dialog.show()
            return
        try:
            fresh = prepare(document)
            if not same_plan(document, fresh) or not same_plan(document, plan):
                return
            apply_plan(document, fresh)
        except Exception as exc:
            _warn(exc)

    def _finished(self, result):
        dialog = self.dialog
        plan = self.plan
        document = self.plan_document
        self.dialog = None
        self.plan = None
        self.plan_document = None
        if dialog is not None:
            dialog.deleteLater()
        accepted = int(QtWidgets.QDialog.Accepted)
        if plan is None or int(result) != accepted or _controller is not self:
            return
        if not self._same_live_document(document) or _busy(document):
            return
        try:
            fresh = prepare(document)
            if not same_plan(document, plan) or not same_plan(document, fresh):
                return
            apply_plan(document, fresh)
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
    """Return a busy reason, or None when recovery may read and act."""
    try:
        if document.HasPendingTransaction:
            return "transaction"
        if Gui.Control.activeDialog():
            return "dialog"
        from unistation.gui import active_input
        if active_input() is not None:
            return "input"
    except Exception:
        return "unknown"
    return None


def _warn(exc):
    App.Console.PrintWarning(
        tr("UniStation could not restore appearance: {0}").format(exc) + "\n")
