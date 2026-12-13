"""Pinned Windows GUI-suite identity and document ownership; no GUI on import."""
import hashlib
import json
import os
from pathlib import Path
import sys

from runtime_metadata import native_modules

G3A_CASES = frozenset((
    'scenario_membership', 'scenario_move', 'scenario_copy', 'scenario_lock',
    'scenario_edit', 'scenario_refusals', 'scenario_live',
))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class GroupsRuntimeGate:
    def __init__(self, run_root, macro):
        self.root = Path(run_root).resolve()
        self.spec = json.loads((self.root / 'RUN.json').read_text(encoding='utf-8-sig'))
        self.macro = Path(macro).resolve()
        self.owned_process = False
        self.observing = False
        self.documents = {}
        self.app = None

    def verify(self, app, gui, qt_version):
        launch = json.loads((self.root / 'PROCESS.json').read_text(encoding='utf-8-sig'))
        require(launch['pid'] == os.getpid(), 'G3a reached a different FreeCAD process')
        self.owned_process = True
        spec = self.spec
        require(spec['batch'] == 'G3a', 'Wrong suite gate')
        require(self.macro == Path(spec['macro']).resolve(), 'Wrong macro path')
        for name in ('groups_runtime_gate', 'runtime_metadata'):
            path = getattr(sys.modules.get(name), '__file__', None)
            require(path and Path(path).resolve() == self.macro.parent / (name + '.py'),
                    'Wrong imported test helper: ' + name)
        for path, digest in spec['driver_sha256'].items():
            require(sha(path) == digest, 'Pinned test driver changed: ' + path)
        require(os.environ.get('USTN_FIX_002_CASES') == ','.join(spec['cases']),
                'G3a requires the exact pinned nonempty filter')
        require(0 < len(spec['cases']) == len(set(spec['cases'])) <= 7
                and set(spec['cases']) <= G3A_CASES, 'Invalid G3a selection')
        require(Path(os.environ['UNISTATION_TEST_OUTPUT']).resolve() == self.root,
                'Wrong suite output path')
        require(Path(os.environ['USTN_FIX_002_RUN']).resolve() == self.root, 'Wrong FIX-002 run root')
        require(spec['case_ids'] == ['environment'] + spec['cases'], 'Wrong G3a environment/scenario IDs')
        require(Path(os.environ['USTN_FIX_002_MODULE']).resolve() ==
                self.root / 'profile/data/Mod/UniStation', 'Wrong installed module root')
        version = list(app.Version())
        require(version[:3] == spec['freecad_version'] and version[7] == spec['freecad_commit'],
                'Wrong FreeCAD identity')
        require(list(sys.version_info[:2]) == spec['python_version'] and qt_version == spec['qt_version'],
                'Wrong Python/Qt identity')
        data = (self.root / 'profile/data').resolve()
        require(Path(app.getUserAppDataDir()).resolve() == data, 'Profile isolation failed')
        require(not app.listDocuments(), 'G3a requires a fresh process without documents')
        import AxisFlow
        import unistation
        require(Path(AxisFlow.__file__).resolve() == data / 'Mod/AxisFlow/AxisFlow.pyd',
                'Wrong AxisFlow import path')
        require(sha(AxisFlow.__file__) == spec['axisflow_sha256'], 'Wrong AxisFlow binary')
        require(Path(unistation.__file__).resolve() == data / 'Mod/UniStation/unistation/__init__.py',
                'Wrong UniStation import path')
        require('UniStationWorkbench' in gui.listWorkbenches(), 'Workbench metadata not discovered')
        require(not AxisFlow.isActive(), 'Unexpected input session at G3a entry')
        paths = native_modules()
        runtime = Path(spec['runtime_root']).resolve()
        require(len(spec['native_sha256']) == 8, 'Eight native DLL pins required')
        for name, digest in spec['native_sha256'].items():
            path = paths.get(name)
            require(path and Path(path).resolve().is_relative_to(runtime) and sha(path) == digest,
                    'Native DLL is missing, mixed or changed: ' + name)
        foreign = 'python313.dll' if spec['python_dll'] == 'python311.dll' else 'python311.dll'
        require(paths.get(foreign) is None, 'Foreign Python minor is loaded')
        self.check_payload()
        self.app = app
        app.addDocumentObserver(self)
        self.observing = True
        return {'pid': os.getpid(), 'target_id': spec['target_id'],
                'source_commit': spec['source_commit'], 'user_data': str(data),
                'native_modules': paths, 'axisflow_path': AxisFlow.__file__,
                'unistation_path': unistation.__file__, 'status': 'passed'}

    def check_payload(self):
        data = self.root / 'profile/data/Mod'
        for relative, digest in self.spec['installed_hashes'].items():
            require(sha(data / relative) == digest, 'Installed payload changed: ' + relative)
        package = (data / 'UniStation/unistation').resolve()
        for name, module in list(sys.modules.items()):
            if name == 'unistation' or name.startswith('unistation.'):
                path = getattr(module, '__file__', None)
                require(path and Path(path).resolve().is_relative_to(package),
                        'UniStation module escaped isolated Mod: ' + name)

    def slotCreatedDocument(self, document):
        self.documents[document.Name] = document

    def close_documents(self):
        errors = []
        for name, document in list(self.app.listDocuments().items()):
            if self.documents.get(name) is not document:
                errors.append('Refusing to close unowned document: ' + name)
                continue
            try:
                self.app.closeDocument(name)
            except Exception as exc:
                errors.append(name + ': ' + str(exc))
        require(not errors, '; '.join(errors))

    def detach(self):
        if self.observing:
            self.app.removeDocumentObserver(self)
            self.observing = False
