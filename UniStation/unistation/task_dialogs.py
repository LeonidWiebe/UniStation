"""Document-bound Task Dialog calls for the two supported FreeCAD API families.

App and Gui are supplied by the caller so ownership can be checked without
importing a GUI binding. Never retry a failed document call against the active
document: that could close another command's task.
"""


class TaskDialogScope:
    def __init__(self, app, gui, document):
        version = tuple(int(part) for part in app.Version()[:2])
        if version not in ((1, 1), (26, 3)):
            raise RuntimeError('Unsupported FreeCAD Task Dialog API family')
        self.app = app
        self.gui = gui
        self.document = document
        self.name = document.Name
        self.scoped = version == (26, 3)
        self.gui_document = gui.getDocument(self.name) if self.scoped else None
        if self.scoped and self.gui_document is None:
            raise RuntimeError('The command GUI document is unavailable')

    def _live(self):
        try:
            if self.app.listDocuments().get(self.name) is not self.document:
                return False
            return not self.scoped or self.gui_document.Document is self.document
        except (RuntimeError, ReferenceError, AttributeError):
            return False

    def _arguments(self):
        if self.scoped:
            return (self.gui_document,) if self._live() else None
        return ()

    def show(self, panel):
        if not self._live() or self.app.ActiveDocument is not self.document:
            raise RuntimeError('The command document changed before showing its task')
        arguments = self._arguments()
        if arguments is None:
            raise RuntimeError('The command GUI document is unavailable')
        return self.gui.Control.showDialog(panel, *arguments)

    def active_task(self):
        arguments = self._arguments()
        if arguments is None or not self.gui.Control.activeDialog(*arguments):
            return None
        return self.gui.Control.activeTaskDialog(*arguments)

    def close(self):
        arguments = self._arguments()
        if arguments is None:
            return False
        self.gui.Control.closeDialog(*arguments)
        return True
