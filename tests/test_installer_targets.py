"""Packaging checks only: no FreeCAD, AxisFlow import, GUI or native compiler.

Optional real inputs: USTN_PACKAGING_INPUTS points to the pinned INPUTS.json
directory. USTN_PACKAGING_RUN_ROOT retains CLI outputs for inspection.
Run directly: python -B tests/test_installer_targets.py -v
"""
import builtins
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import warnings
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('installer_targets', ROOT / 'tools/build-installer.py')
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)
TARGETS = json.loads((ROOT / 'packaging/build-targets.json').read_text(encoding='utf-8'))['targets']
IDS = tuple(TARGETS)
NS = '{https://wiki.freecad.org/Package_Metadata}'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def zip_bytes(entries):
    stream = io.BytesIO()
    with warnings.catch_warnings(), zipfile.ZipFile(stream, 'w') as archive:
        warnings.simplefilter('ignore', UserWarning)
        for name, value in entries:
            archive.writestr(name, value)
    return stream.getvalue()


def pe_fixture(dlls=('python311.dll',), export='PyInit_AxisFlow'):
    """Minimal in-memory PE tables for the parser, never an executable module."""
    data = bytearray(0x1000)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 0x3c, 0x80)
    data[0x80:0x84] = b'PE\0\0'
    struct.pack_into('<HH', data, 0x84, 0x8664, 1)
    struct.pack_into('<H', data, 0x94, 240)
    optional = 0x98
    struct.pack_into('<H', data, optional, 0x20b)
    struct.pack_into('<I', data, optional + 108, 16)
    struct.pack_into('<I', data, optional + 112, 0x1000)
    struct.pack_into('<I', data, optional + 120, 0x1200)
    struct.pack_into('<8sIIII', data, optional + 240, b'.data\0\0\0', 0x800, 0x1000, 0x800, 0x200)
    struct.pack_into('<I', data, 0x200 + 24, 1)
    struct.pack_into('<I', data, 0x200 + 32, 0x1100)
    struct.pack_into('<I', data, 0x300, 0x1120)
    value = export.encode() + b'\0'
    data[0x320:0x320 + len(value)] = value
    for index, name in enumerate(dlls):
        struct.pack_into('<I', data, 0x400 + index * 20 + 12, 0x1300 + index * 64)
        value = name.encode() + b'\0'
        start = 0x500 + index * 64
        data[start:start + len(value)] = value
    return bytes(data)


class ParserTests(unittest.TestCase):
    def test_safe_zip_and_directory_entries(self):
        data = zip_bytes([('Mod/', b''), ('Mod/AxisFlow/', b''), ('Mod/AxisFlow/a.py', b'x')])
        self.assertEqual(BUILDER.read_zip_members(data), {'Mod/AxisFlow/a.py': b'x'})

    def test_unsafe_names(self):
        for name in ['', '/x', '//host/x', 'C:/x', 'C:x', '../x', 'a/../x', 'a/./x',
                     'a//x', 'a\\x', 'a:x', 'a\0x', 'NUL', 'aux.txt', 'x/COM1.py', 'x.', 'x ']:
            with self.subTest(name=name), self.assertRaises(ValueError):
                BUILDER.reject_unsafe_zip_name(name)

    def test_nul_in_real_zip_header(self):
        data = zip_bytes([('safeXtail', b'data')]).replace(b'safeXtail', b'safe\0tail')
        with self.assertRaisesRegex(ValueError, 'NUL'):
            BUILDER.read_zip_members(data)

    def test_windows_package_adapter_is_explicit_and_still_checks_paths(self):
        data = zip_bytes([('safeXtail', b'data')]).replace(b'safeXtail', b'safe\\tail')
        with self.assertRaisesRegex(ValueError, 'Backslash'):
            BUILDER.read_zip_members(data)
        self.assertEqual(BUILDER.read_zip_members(data, pinned_windows_package=True),
                         {'safe/tail': b'data'})
        unsafe = zip_bytes([('safeX..Xtail', b'data')]).replace(b'safeX..Xtail', b'safe\\..\\tail')
        with self.assertRaises(ValueError):
            BUILDER.read_zip_members(unsafe, pinned_windows_package=True)

    def test_duplicate_case_and_file_directory_collisions(self):
        cases = [[('a', b'1'), ('a', b'2')], [('a', b'1'), ('A', b'2')],
                 [('a', b'1'), ('a/x', b'2')], [('a/x', b'1'), ('a', b'2')],
                 [('Dir/a', b'1'), ('dir/b', b'2')]]
        for entries in cases:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                BUILDER.read_zip_members(zip_bytes(entries))

    def test_symlink_entry(self):
        info = zipfile.ZipInfo('link')
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaisesRegex(ValueError, 'symlink'):
            BUILDER.read_zip_members(zip_bytes([(info, 'target')]))

    def test_pe_expected_abi(self):
        for dll in ['python311.dll', 'python313.dll']:
            BUILDER.inspect_pe_module(pe_fixture((dll,)), dll)

    def test_pe_rejects_foreign_missing_and_wrong_export(self):
        cases = [(pe_fixture(('python313.dll',)), 'different Python'),
                 (pe_fixture(('python311.dll', 'python312.dll')), 'different Python'),
                 (pe_fixture(('Qt6Core.dll',)), 'does not import'),
                 (pe_fixture(export='OtherExport'), 'does not export')]
        for value, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                BUILDER.inspect_pe_module(value, 'python311.dll')

    def test_pe_rejects_x86_and_truncation(self):
        x86 = bytearray(pe_fixture())
        struct.pack_into('<H', x86, 0x84, 0x14c)
        with self.assertRaisesRegex(ValueError, 'not x64'):
            BUILDER.inspect_pe_module(x86, 'python311.dll')
        for value in [b'', b'MZ', pe_fixture()[:100], pe_fixture()[:400]]:
            with self.subTest(length=len(value)), self.assertRaises(ValueError):
                BUILDER.inspect_pe_module(value, 'python311.dll')

    def test_common_version_is_configuration_not_alpha13_literal(self):
        with tempfile.TemporaryDirectory(prefix='ustn-config-') as name:
            root = Path(name)
            path = root / 'packaging/installer/config.json'
            path.parent.mkdir(parents=True)
            config = json.loads((ROOT / 'packaging/installer/config.json').read_text(encoding='utf-8'))
            config.update(version='0.1.0-alpha.14', file_version='0.1.0.14')
            path.write_bytes(json.dumps(config).encode())
            self.assertEqual(BUILDER.load_common_config(root)['version'], '0.1.0-alpha.14')
            config['file_version'] = '0.2.0.14'
            path.write_bytes(json.dumps(config).encode())
            with self.assertRaises(ValueError):
                BUILDER.load_common_config(root)

    def test_makensis_reads_utf8_scripts(self):
        completed = SimpleNamespace(returncode=0, stdout='ok', stderr='')
        with mock.patch.object(BUILDER.subprocess, "run", return_value=completed) as run:
            BUILDER.run_makensis(Path("makensis.exe"), Path("script.nsi"), {}, Path("."))
        command = run.call_args.args[0]
        self.assertIn("/INPUTCHARSET", command)
        self.assertEqual(command[command.index("/INPUTCHARSET") + 1], "UTF8")

    def test_makensis_pin_and_bundled_installation_version_are_checked(self):
        config = json.loads((ROOT / 'packaging/installer/config.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory(prefix='ustn-makensis-') as name:
            binary = Path(name) / 'makensis.exe'
            binary.write_bytes(b'not the trusted compiler')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                BUILDER.verify_makensis(config, binary)
            config['compiler']['executable_sha256'] = hashlib.sha256(binary.read_bytes()).hexdigest()
            BUILDER.verify_makensis(config, binary)
        BUILDER.verify_current_documentation(
            {'docs/installation.md': b'Alpha 0.1.0-alpha.16 setup'}, {'version': '0.1.0-alpha.16'})
        with self.assertRaisesRegex(ValueError, 'installation.md'):
            BUILDER.verify_current_documentation(
                {'docs/installation.md': b'Alpha.12 setup'}, {'version': '0.1.0-alpha.16'})

    def test_output_must_be_outside_relocated_package_parent(self):
        with tempfile.TemporaryDirectory(prefix='ustn-location-') as name:
            base = Path(name)
            package = base / 'packages/a.zip'
            forbidden = BUILDER.input_trees(ROOT, base / 'manifests/input.json', package, [], None)
            with self.assertRaisesRegex(ValueError, 'input tree'):
                BUILDER.assert_output_available(base / 'packages/output', forbidden)

    def test_output_reparse_detection(self):
        with tempfile.TemporaryDirectory(prefix='ustn-output-') as name:
            base = Path(name)
            with mock.patch.object(BUILDER, 'is_reparse_point', side_effect=lambda p: Path(p) == base):
                with self.assertRaisesRegex(ValueError, 'reparse'):
                    BUILDER.assert_output_available(base / 'output', [])


class MacroTests(unittest.TestCase):
    def run_macro(self, target_id, **changes):
        target = TARGETS[target_id]
        base = Path(tempfile.gettempdir()) / 'ustn-macro-profile'
        mod = base / 'Mod'
        version = ['26', '3', '0', '20261203 (Git shallow)', '', '', '',
                   target['freecad']['source_commit']] if '263' in target_id else ['1', '1', '4', '999', '', '', '', 'hash']
        version = changes.get('version', version)
        imports, errors, messages, activations = [], [], [], []
        app = SimpleNamespace(Version=lambda: version, getUserAppDataDir=lambda: str(changes.get('profile', base)),
                              Console=SimpleNamespace(PrintError=errors.append, PrintMessage=messages.append))
        gui = SimpleNamespace(listWorkbenches=lambda: {'UniStationWorkbench': object()},
                              activateWorkbench=lambda n: activations.append(n) or True, getMainWindow=lambda: None)
        modules = {'FreeCAD': app, 'FreeCADGui': gui,
                   'sys': SimpleNamespace(platform=changes.get('platform', 'win32'),
                                          version_info=changes.get('python', tuple(map(int, target['python_version'].split('.'))))),
                   'struct': SimpleNamespace(calcsize=lambda _: changes.get('pointer_size', 8)),
                   'os': SimpleNamespace(environ={'USTN_INSTALLER_MOD_ROOT': str(mod)}),
                   'unistation': SimpleNamespace(__file__=str(changes.get('unistation_path', mod/'UniStation/unistation/__init__.py'))),
                   'AxisFlow': SimpleNamespace(__file__=str(changes.get('axisflow_path', mod/'AxisFlow/AxisFlow.pyd'))),
                   'PySide': SimpleNamespace(QtWidgets=SimpleNamespace(QMessageBox=SimpleNamespace(critical=lambda *args: None)))}
        original = builtins.__import__

        def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
            if name in modules:
                if name in ('unistation', 'AxisFlow'):
                    imports.append(name)
                return modules[name]
            return original(name, globals, locals, fromlist, level)

        namespace = {'__builtins__': dict(vars(builtins), __import__=fake_import)}
        exec(compile(BUILDER.render_startup_macro(ROOT, target), 'generated-startup', 'exec'), namespace)
        return imports, errors, messages, activations

    def test_accepted_target_paths(self):
        for target in IDS:
            with self.subTest(target=target):
                imports, errors, messages, activation = self.run_macro(target)
                self.assertEqual(errors, [])
                self.assertEqual(imports, ['unistation', 'AxisFlow'])
                self.assertEqual(activation, ['DraftWorkbench', 'UniStationWorkbench'])
                self.assertTrue(messages)

    def test_platform_python_pointer_fail_before_module_import(self):
        for target in IDS:
            for change in [{'platform': 'linux'}, {'python': (3, 10)}, {'pointer_size': 4}]:
                with self.subTest(target=target, change=change):
                    imports, errors, _, activation = self.run_macro(target, **change)
                    self.assertTrue(errors)
                    self.assertEqual(imports, [])
                    self.assertEqual(activation, [])

    def test_fc11_boundaries(self):
        for patch, accepted in [(1, True), (4, True), (0, False), (5, False)]:
            with self.subTest(patch=patch):
                imports, errors, _, _ = self.run_macro(IDS[0], version=['1', '1', str(patch)])
                self.assertEqual(bool(errors), not accepted)
                self.assertEqual(bool(imports), accepted)

    def test_fc263_wrong_or_missing_identity_fails_before_import(self):
        target = IDS[1]
        valid = ['26', '3', '0', '20261203 (Git shallow)', '', '', '', TARGETS[target]['freecad']['source_commit']]
        cases = [valid[:3], valid[:7]]
        for index, value in [(0, '27'), (2, '1'), (3, ''), (3, '20261204'),
                             (3, '20261203bad'), (7, ''), (7, '0'*40)]:
            version = list(valid)
            version[index] = value
            cases.append(version)
        for version in cases:
            with self.subTest(version=version):
                imports, errors, _, activation = self.run_macro(target, version=version)
                self.assertTrue(errors)
                self.assertEqual(imports, [])
                self.assertEqual(activation, [])

    def test_profile_and_module_ownership(self):
        for target in IDS:
            for change in [{'profile': Path(tempfile.gettempdir())/'other-profile'},
                           {'axisflow_path': Path(tempfile.gettempdir())/'other/AxisFlow.pyd'},
                           {'unistation_path': Path(tempfile.gettempdir())/'other/__init__.py'}]:
                with self.subTest(target=target, change=change):
                    _, errors, _, activation = self.run_macro(target, **change)
                    self.assertTrue(errors)
                    self.assertEqual(activation, [])


@unittest.skipUnless(os.environ.get('USTN_PACKAGING_INPUTS'), 'Pinned real input directory not supplied')
class RealInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = Path(os.environ['USTN_PACKAGING_INPUTS'])
        cls.temporary = None
        if os.environ.get('USTN_PACKAGING_RUN_ROOT'):
            cls.work = Path(os.environ['USTN_PACKAGING_RUN_ROOT'])
            cls.work.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix='ustn-real-targets-')
            cls.work = Path(cls.temporary.name)
        cls.manifests = {key: cls.inputs/key/'INPUT-MANIFEST.json' for key in IDS}
        cls.prepared = {}
        cls.counter = 0

    @classmethod
    def tearDownClass(cls):
        if cls.temporary:
            assert cls.work.resolve().parent == Path(tempfile.gettempdir()).resolve()
            cls.temporary.cleanup()

    def cli(self, target, manifest=None, extra=(), prepare=True, output=None):
        type(self).counter += 1
        number = type(self).counter
        output = output or self.work/f'output-{number:03d}'
        command = [sys.executable, '-B', str(ROOT/'tools/build-installer.py'), '--target', target,
                   '--input-manifest', str(manifest or self.manifests.get(target, self.manifests[IDS[0]])),
                   '--output-dir', str(output)]
        if prepare:
            command.append('--prepare-only')
        command += list(map(str, extra))
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                                env=dict(os.environ, GIT_OPTIONAL_LOCKS='0'), timeout=60)
        (self.work/f'{number:03d}.stdout.log').write_bytes(result.stdout.encode())
        (self.work/f'{number:03d}.stderr.log').write_bytes(result.stderr.encode())
        return result, output

    def reject(self, target, manifest=None, extra=(), prepare=True, error=None):
        result, output = self.cli(target, manifest, extra, prepare)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse(output.exists())
        if error:
            self.assertIn(error, result.stderr)

    def test_real_preparations_and_manifests(self):
        expected_sources = {p.relative_to(ROOT/'UniStation').as_posix():digest(p.read_bytes())
                            for p in (ROOT/'UniStation').rglob('*')
                            if p.is_file() and p.suffix in BUILDER.RUNTIME_SUFFIXES and '__pycache__' not in p.parts}
        for target in IDS:
            with self.subTest(target=target):
                result, output = self.cli(target)
                self.assertEqual(result.returncode, 0, result.stderr)
                type(self).prepared[target] = output
                m = json.loads((output/'PREPARE-MANIFEST.json').read_text(encoding='utf-8'))
                self.assertEqual(m['runtime_source_hashes'], expected_sources)
                self.assertEqual(m['runtime_source_count'], len(expected_sources))
                self.assertEqual(m['axisflow_file_count'], 34 if target == IDS[0] else 33)
                self.assertEqual(m['target_id'], target)
                for flag in ['preview_is_release','tests_executed','gui_executed','installer_executed',
                             'build_executed','freecad_support_declared','manual_acceptance','support_complete',
                             'native_launcher_built','installer_exe_present']:
                    self.assertIs(m[flag], False, flag)
                actual = {p.relative_to(output).as_posix():digest(p.read_bytes()) for p in output.rglob('*')
                          if p.is_file() and p.name != 'PREPARE-MANIFEST.json'}
                self.assertEqual(m['files'], actual)
                status = subprocess.check_output(
                    ['git', '-c', 'safe.directory=' + ROOT.as_posix(), '-C', str(ROOT),
                     'status', '--porcelain'], env=dict(os.environ, GIT_OPTIONAL_LOCKS='0'))
                self.assertEqual(m['git']['dirty'], bool(status.strip()))
                self.assertFalse(list(output.rglob('*.exe')))
                metadata = ET.parse(output/'stage/UniRuntime/package.xml').getroot()
                spec = TARGETS[target]
                for key, expected in [('freecadmin',spec['freecad']['metadata_minimum']),
                                      ('freecadmax',spec['freecad']['metadata_maximum']),
                                      ('pythonmin',spec['python_version'])]:
                    self.assertEqual(metadata.findtext(NS+key), expected)
                self.assertEqual(metadata.findtext(NS+'content/'+NS+'workbench/'+NS+'subdirectory'), './')
                with zipfile.ZipFile(output/'stage/Support/Installer-source.zip') as archive:
                    self.assertIn('packaging/build-targets.json', archive.namelist())
                    self.assertFalse(any('INPUT-MANIFEST' in n or 'handoff/' in n for n in archive.namelist()))

    def test_relocated_inputs_produce_identical_payloads(self):
        for target in IDS:
            m = json.loads(self.manifests[target].read_text(encoding='utf-8'))
            relocated = self.work/'relocated'/target
            relocated.mkdir(parents=True)
            archive = relocated/'package.zip'
            archive.write_bytes(Path(m['package']['path']).read_bytes())
            extra = ['--payload-archive', archive]
            if m.get('supplements'):
                supplements = relocated/'supplements'
                for name, record in m['supplements'].items():
                    p = supplements/name
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(Path(record['path']).read_bytes())
                extra += ['--supplement-root', supplements]
            result, output = self.cli(target, extra=extra)
            self.assertEqual(result.returncode, 0, result.stderr)
            baseline = self.prepared.get(target)
            if baseline is None:
                result, baseline = self.cli(target)
                self.assertEqual(result.returncode, 0, result.stderr)
            files = lambda base: {p.relative_to(base).as_posix():digest(p.read_bytes())
                                  for p in base.rglob('*') if p.is_file() and p.name != 'PREPARE-MANIFEST.json'}
            self.assertEqual(files(output), files(baseline))

    def test_manifest_target_and_identity_tampering(self):
        for target in IDS:
            original = json.loads(self.manifests[target].read_text(encoding='utf-8'))
            variants = []
            for path, value in [('target_id','wrong'), ('python_abi','cp310'), ('axisflow_source_commit','0'*40)]:
                m = copy.deepcopy(original); m[path] = value; variants.append(m)
            for key, value in [('os','linux'), ('architecture','x86')]:
                m = copy.deepcopy(original); m['platform'][key] = value; variants.append(m)
            for key,value in [('build_revision','1'),('commit','0'*40)]:
                m = copy.deepcopy(original); m['freecad'][key] = value; variants.append(m)
            m = copy.deepcopy(original);m['package']['sha256']='0'*64;variants.append(m)
            m = copy.deepcopy(original);m['supplements']={'extra.txt':{'path':'missing','sha256':'0'*64}};variants.append(m)
            for index,m in enumerate(variants):
                path = self.work/f'bad-{target}-{index}.json';path.write_bytes(json.dumps(m).encode())
                with self.subTest(target=target,index=index):self.reject(target,path)
        self.reject(IDS[0], self.manifests[IDS[1]], error='target')
        self.reject('unknown', error='Unknown target')

    def test_modified_or_missing_package_and_supplements(self):
        target = IDS[1]
        package = self.work/'corrupt.zip'; package.write_bytes(b'changed')
        self.reject(target, extra=['--payload-archive',package], error='SHA-256 or size')
        self.reject(target, extra=['--payload-archive',self.work/'missing.zip'], error='missing')
        m = json.loads(self.manifests[target].read_text(encoding='utf-8'))
        for index, bad_name in enumerate(m['supplements']):
            base = self.work/f'bad-supplements-{index}'
            for name, record in m['supplements'].items():
                p=base/name;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(b'changed' if name == bad_name else Path(record['path']).read_bytes())
            self.reject(target,extra=['--supplement-root',base],error='Supplement bytes')

    def test_compilation_gate_before_io(self):
        for target in IDS:
            self.reject(target, manifest=self.work/'missing.json',prepare=False,error='--makensis')

    def test_existing_output_preserved(self):
        output=self.work/'existing';output.mkdir();(output/'sentinel').write_bytes(b'keep')
        result,_=self.cli(IDS[0],output=output)
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(list(output.iterdir()),[output/'sentinel'])
        self.assertEqual((output/'sentinel').read_bytes(),b'keep')

    def test_output_inside_checkout_rejected(self):
        output=ROOT/'forbidden-prepare-output'
        self.assertFalse(output.exists())
        result,_=self.cli(IDS[0],output=output)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('checkout',result.stderr)
        self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
