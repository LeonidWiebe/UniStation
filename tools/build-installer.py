"""Prepare one pinned Windows target, or compile when installer.enabled is true.

--prepare-only returns before the compiler. An enabled target requires
--makensis to name an existing file; that check is not a trusted hash, and
the config NSIS pin is not runtime verification of the compiler. Target
Python, FreeCAD bounds and AxisFlow inputs come from build-targets.json.
No FreeCAD process or AxisFlow import is started.
"""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NS = 'https://wiki.freecad.org/Package_Metadata'
ET.register_namespace('', NS)
REMOVED_CONFIG_KEYS = {
    'input_archive', 'input_archive_sha256', 'axisflow_binary_sha256',
    'default_mod_directory', 'freecad_min', 'freecad_max', 'python_version',
}
COMPILER_SHA = '56581f90db321581c5381193d796fffcf2d24b2f8fed2160a6c6a3baa67f2c4f'
RUNTIME_SUFFIXES = {'.py', '.svg', '.ts', '.qm'}
INSTALLER_SOURCES = (
    'packaging/build-targets.json',
    'packaging/installer/UniStation.nsi',
    'packaging/installer/FreeCAD.nsh',
    'packaging/installer/Launch-UniStation.nsi',
    'packaging/installer/Start-UniStation.FCMacro',
    'packaging/installer/unistation.ico',
    'packaging/installer/unistation-setup.ico',
    'packaging/installer/config.json',
    'packaging/installer/USER-GUIDE.md',
    'packaging/installer/USER-CHECK.md',
    'packaging/installer/BUILD.md',
    'tools/build-installer.py',
    'LICENSE',
    'package.xml',
    'THIRD_PARTY_NOTICES.md',
)
GROUP_ORDER = ('UniRuntime', 'UniDocs', 'AxisFlow', 'Support')
TOKEN_RE = re.compile(r'@[A-Z][A-Z0-9_]*@')
PYTHON_DLL_RE = re.compile(r'^python3\d+\.dll$', re.IGNORECASE)
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
IMAGE_FILE_MACHINE_AMD64 = 0x8664
PE32_PLUS = 0x20B


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError as exc:
        raise ValueError('Required JSON is missing: ' + str(path)) from exc
    except json.JSONDecodeError as exc:
        raise ValueError('Required JSON is invalid: ' + str(path)) from exc


def same_or_inside(path, root):
    try:
        child = os.path.normcase(os.path.abspath(path))
        parent = os.path.normcase(os.path.abspath(root))
        return os.path.commonpath([child, parent]) == parent
    except ValueError:
        return False


def is_reparse_point(path):
    if os.path.islink(path):
        return True
    try:
        attrs = os.lstat(path).st_file_attributes
    except (AttributeError, OSError):
        return False
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def reject_unsafe_zip_name(name):
    """Reject absolute, UNC, drive, traversal, backslash, NUL, and ADS names."""
    if not isinstance(name, str) or name == '':
        raise ValueError('Empty ZIP member name')
    if '\x00' in name:
        raise ValueError('NUL in ZIP member name')
    if '\\' in name:
        raise ValueError('Backslash in ZIP member name: ' + name)
    if ':' in name:
        raise ValueError('Drive or ADS in ZIP member name: ' + name)
    if name.startswith('//') or name.startswith('/'):
        raise ValueError('Absolute or UNC ZIP member name: ' + name)
    body = name[:-1] if name.endswith('/') else name
    parts = body.split('/')
    if not parts or any(part in ('', '.', '..') for part in parts):
        raise ValueError('Unsafe ZIP member name: ' + name)
    for part in parts:
        if part.endswith((' ', '.')) or any(ord(char) < 32 for char in part):
            raise ValueError('Unsafe Windows ZIP member name: ' + name)
        if re.match(r'^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)', part, re.IGNORECASE):
            raise ValueError('Windows device name in ZIP: ' + name)


def zip_member_is_symlink(info):
    return stat.S_ISLNK(info.external_attr >> 16)


def read_zip_members(data, *, pinned_windows_package=False):
    """Read safe members; a hash-verified Windows package may use backslashes."""
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError('ZIP data must be bytes')
    files = {}
    seen = {}
    namespace = {}
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError('Input is not a readable ZIP') from exc
    with archive:
        for info in archive.infolist():
            name = info.orig_filename
            if pinned_windows_package:
                # PowerShell Compress-Archive writes Windows separators. Callers
                # must have verified the complete versioned package SHA first.
                name = name.replace('\\', '/')
            reject_unsafe_zip_name(name)
            if zip_member_is_symlink(info):
                raise ValueError('ZIP symlink entry: ' + name)
            key = (name[:-1] if name.endswith('/') else name).casefold()
            if key in seen:
                previous = seen[key]
                if previous == name:
                    raise ValueError('Duplicate ZIP member name: ' + name)
                raise ValueError('Windows case collision in ZIP: ' + previous + ' / ' + name)
            seen[key] = name
            parts = name.rstrip('/').split('/')
            for count in range(1, len(parts) + 1):
                path = '/'.join(parts[:count])
                kind = 'directory' if count < len(parts) or name.endswith('/') else 'file'
                previous = namespace.get(path.casefold())
                if previous is not None and previous != (path, kind):
                    raise ValueError('Windows path collision in ZIP: ' + path)
                namespace[path.casefold()] = (path, kind)
            if name.endswith('/'):
                continue
            files[name] = archive.read(info)
    return files


def _u16(data, offset):
    return struct.unpack_from('<H', data, offset)[0]


def _u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def _sections(data, offset, count):
    if count < 1 or count > 96:
        raise ValueError('Unexpected PE section count')
    sections = []
    for index in range(count):
        at = offset + index * 40
        if at + 24 > len(data):
            raise ValueError('Truncated PE section table')
        virtual_size, virtual_address, raw_size, raw_pointer = struct.unpack_from('<IIII', data, at + 8)
        sections.append((virtual_address, raw_pointer, raw_size, virtual_size))
    return sections


def _rva_to_offset(sections, rva):
    for virtual_address, raw_pointer, raw_size, virtual_size in sections:
        span = max(raw_size, virtual_size)
        if virtual_address <= rva < virtual_address + span:
            delta = rva - virtual_address
            if delta >= raw_size:
                raise ValueError('PE RVA is not present in the file')
            return raw_pointer + delta
    raise ValueError('PE RVA is outside a section')


def _c_string(data, offset):
    if offset < 0 or offset >= len(data):
        raise ValueError('PE string is outside the file')
    end = data.find(b'\x00', offset, min(len(data), offset + 512))
    if end < 0:
        raise ValueError('Unterminated PE string')
    return data[offset:end].decode('ascii')


def inspect_pe_module(data, expected_dll):
    """Check an x64 PE export PyInit_AxisFlow and one Python minor DLL."""
    try:
        if not isinstance(data, (bytes, bytearray)) or len(data) < 64 or data[:2] != b'MZ':
            raise ValueError('Input is not a PE file')
        e_lfanew = _u32(data, 0x3C)
        if e_lfanew <= 0 or e_lfanew + 24 > len(data) or data[e_lfanew:e_lfanew + 4] != b'PE\0\0':
            raise ValueError('Invalid PE signature')
        coff = e_lfanew + 4
        machine = _u16(data, coff)
        if machine != IMAGE_FILE_MACHINE_AMD64:
            raise ValueError('PE is not x64: machine %#x' % machine)
        section_count = _u16(data, coff + 2)
        optional_size = _u16(data, coff + 16)
        optional = coff + 20
        if optional + optional_size > len(data) or optional_size < 112:
            raise ValueError('Invalid PE optional header')
        if _u16(data, optional) != PE32_PLUS:
            raise ValueError('PE32 is not an x64 image')
        directory_count = _u32(data, optional + 108)
        directory = optional + 112
        if directory_count < 2 or directory + 16 > optional + optional_size:
            raise ValueError('PE data directories are incomplete')
        sections = _sections(data, optional + optional_size, section_count)
        export_rva = _u32(data, directory)
        import_rva = _u32(data, directory + 8)
        if export_rva == 0 or import_rva == 0:
            raise ValueError('PE export or import directory is missing')
        export_at = _rva_to_offset(sections, export_rva)
        if export_at + 40 > len(data):
            raise ValueError('Truncated PE export directory')
        name_count = _u32(data, export_at + 24)
        names_rva = _u32(data, export_at + 32)
        if name_count > 4096:
            raise ValueError('PE export table is unreasonably large')
        exports = []
        if name_count:
            names_at = _rva_to_offset(sections, names_rva)
            for index in range(name_count):
                if names_at + (index + 1) * 4 > len(data):
                    raise ValueError('Truncated PE export names')
                exports.append(_c_string(data, _rva_to_offset(sections, _u32(data, names_at + index * 4))))
        import_at = _rva_to_offset(sections, import_rva)
        imported = []
        for index in range(256):
            at = import_at + index * 20
            if at + 20 > len(data):
                raise ValueError('Truncated PE import directory')
            name_rva = _u32(data, at + 12)
            if name_rva == 0 and _u32(data, at) == 0 and _u32(data, at + 16) == 0:
                break
            imported.append(_c_string(data, _rva_to_offset(sections, name_rva)))
        else:
            raise ValueError('PE import directory is not terminated')
        expected = expected_dll.casefold()
        basenames = [item.replace('\\', '/').rsplit('/', 1)[-1].casefold() for item in imported]
        foreign = [base for base in basenames if PYTHON_DLL_RE.fullmatch(base) and base != expected]
        if foreign:
            raise ValueError('PE imports a different Python minor: ' + foreign[0])
        if expected not in basenames:
            raise ValueError('PE does not import ' + expected_dll)
        if 'PyInit_AxisFlow' not in exports:
            raise ValueError('PE does not export PyInit_AxisFlow')
    except struct.error as exc:
        raise ValueError('Truncated or invalid PE') from exc


def source_zip(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 11, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return stream.getvalue()


def require_text(value, pattern, label):
    if not isinstance(value, str) or re.fullmatch(pattern, value) is None:
        raise ValueError('Invalid ' + label)
    return value


def load_common_config(root):
    config = load_json(root / 'packaging/installer/config.json')
    removed = REMOVED_CONFIG_KEYS.intersection(config)
    if removed:
        raise ValueError(
            'Per-target settings do not belong in the common config: ' + ', '.join(sorted(removed)))
    if config.get('schema_version') != 2:
        raise ValueError('Common config schema_version 2 is required')
    version = require_text(config.get('version'), r'\d+\.\d+\.\d+(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?',
                           'UniStation version')
    file_version = require_text(config.get('file_version'), r'\d+(?:\.\d+){3}', 'Windows file version')
    if file_version.split('.')[:3] != version.split('-', 1)[0].split('.'):
        raise ValueError('Windows file version and UniStation version must have the same base')
    if any(int(part) > 65535 for part in file_version.split('.')):
        raise ValueError('Windows file version components must fit 16 bits')
    if config.get('scope') != 'current-user':
        raise ValueError('Install scope must remain current-user')
    if config.get('freecad_bundled') is not False:
        raise ValueError('FreeCAD is installed separately; freecad_bundled must be false')
    require_text(config.get('targets'), r'packaging/build-targets\.json', 'targets reference')
    compiler = config.get('compiler')
    if not isinstance(compiler, dict) or compiler.get('name') != 'NSIS' or compiler.get('version') != '3.12':
        raise ValueError('NSIS 3.12 compiler pin is required')
    if compiler.get('archive_sha256') != COMPILER_SHA:
        raise ValueError('NSIS compiler archive pin does not match the common config')
    return config


def load_build_targets(root, config):
    relative = PurePosixPath(config['targets'])
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Targets path must stay inside the checkout')
    path = root / relative
    if not same_or_inside(path, root):
        raise ValueError('Targets path escapes the checkout')
    document = load_json(path)
    if document.get('schema_version') != 1 or document.get('kind') != 'build-targets':
        raise ValueError('Unsupported build target document')
    if not isinstance(document.get('targets'), dict):
        raise ValueError('Build target document has no targets')
    return document


def select_target(document, target_id):
    if target_id not in document['targets']:
        known = ', '.join(sorted(document['targets']))
        raise ValueError('Unknown target: ' + str(target_id) + '. Known targets: ' + known)
    target = document['targets'][target_id]
    if target.get('os') != 'windows' or target.get('architecture') != 'x86_64':
        raise ValueError('Target is not Windows x64: ' + str(target_id))
    version = require_text(target.get('python_version'), r'3\.\d+', 'Python version')
    minor = version.split('.')[1]
    if target.get('python_abi') != 'cp3' + minor or target.get('python_dll') != 'python3' + minor + '.dll':
        raise ValueError('Python ABI or DLL does not match the target Python version')
    freecad = target.get('freecad') or {}
    require_text(freecad.get('minimum'), r'\d+(?:\.\d+){2}', 'FreeCAD runtime minimum')
    require_text(freecad.get('maximum'), r'\d+(?:\.\d+){2}', 'FreeCAD runtime maximum')
    require_text(freecad.get('metadata_minimum'), r'\d+(?:\.\d+){2,3}', 'FreeCAD metadata minimum')
    require_text(freecad.get('metadata_maximum'), r'\d+(?:\.\d+){2,3}', 'FreeCAD metadata maximum')
    revision = freecad.get('build_revision')
    commit = freecad.get('source_commit')
    if (revision is None) != (commit is None):
        raise ValueError('FreeCAD revision and source commit must both be set or both be absent')
    if revision is not None:
        require_text(revision, r'\d+', 'FreeCAD build revision')
        require_text(commit, r'[0-9a-f]{40}', 'FreeCAD source commit')
    pinned = target.get('input') or {}
    for key in (
            'package_sha256', 'module_sha256', 'source_archive_sha256',
            'source_info_sha256', 'license_sha256'):
        require_text(pinned.get(key), r'[0-9a-f]{64}', key)
    if not isinstance(pinned.get('package_bytes'), int) or pinned['package_bytes'] < 1:
        raise ValueError('Target package size is missing')
    prefix = pinned.get('payload_prefix')
    if not isinstance(prefix, str) or not prefix.endswith('/') or prefix.startswith('/'):
        raise ValueError('Target payload prefix must be a relative directory')
    reject_unsafe_zip_name(prefix)
    if not isinstance(pinned.get('payload_file_count'), int) or pinned['payload_file_count'] < 1:
        raise ValueError('Target payload file count is missing')
    if not isinstance(pinned.get('source_file_count'), int) or pinned['source_file_count'] < 1:
        raise ValueError('Target source file count is missing')
    require_text(pinned.get('axisflow_version'), r'\d+\.\d+\.\d+', 'AxisFlow version')
    require_text(pinned.get('axisflow_build_id'), r'[A-Za-z0-9._-]+', 'AxisFlow build id')
    require_text(pinned.get('source_commit'), r'[0-9a-f]{40}', 'AxisFlow source commit')
    for relative in (pinned.get('source_archive_path'), pinned.get('source_info_path')):
        reject_unsafe_zip_name(relative)
        if relative.endswith('/'):
            raise ValueError('Target payload path must be a file: ' + str(relative))
    supplements = pinned.get('supplement_paths')
    if not isinstance(supplements, list):
        raise ValueError('Target supplement list is missing')
    for relative in supplements:
        reject_unsafe_zip_name(relative)
        if relative.endswith('/'):
            raise ValueError('Supplement path must be a file: ' + relative)
        if relative not in (pinned['source_archive_path'], pinned['source_info_path']):
            raise ValueError('Supplement is not a pinned source or SOURCE-INFO path: ' + relative)
    installer = target.get('installer') or {}
    if 'enabled' not in installer:
        raise ValueError('Target installer.enabled is missing')
    return target


def ensure_prepare_only(args, target, target_id):
    if args.prepare_only:
        return
    installer = target['installer']
    if not installer.get('enabled'):
        reason = installer.get('reason') or 'installer disabled'
        raise ValueError(
            'installer.enabled is false for target ' + target_id + ' (' + reason + '). '
            'Only --prepare-only is supported. No compiler is started and no output is written.')
    if not args.makensis:
        raise ValueError('--makensis is required when installing is enabled')
    if not Path(args.makensis).is_file():
        raise ValueError('makensis was not found: ' + str(args.makensis))


def _manifest_sha(manifest, key):
    value = manifest.get(key)
    if isinstance(value, dict):
        return value.get('sha256')
    return None


def require_manifest_matches_target(manifest, target, target_id):
    if manifest.get('target_id') != target_id:
        raise ValueError('Input manifest target does not match the selected target')
    platform = manifest.get('platform')
    if not isinstance(platform, dict):
        raise ValueError('Input manifest platform does not match target')
    if platform.get('os') != target['os'] or platform.get('architecture') != target['architecture']:
        raise ValueError('Input manifest OS or architecture does not match target')
    if manifest.get('python_abi') != target['python_abi']:
        raise ValueError('Input manifest Python ABI does not match target')
    freecad = manifest.get('freecad')
    spec = target['freecad']
    if not isinstance(freecad, dict) or ('declared_range' not in freecad and 'version' not in freecad):
        raise ValueError('Input manifest FreeCAD description does not match target')
    if 'declared_range' in freecad and list(freecad['declared_range']) != [spec['minimum'], spec['maximum']]:
        raise ValueError('FreeCAD bounds do not match target')
    if 'version' in freecad and (freecad.get('version') != spec['minimum'] or spec['minimum'] != spec['maximum']):
        raise ValueError('FreeCAD version does not match target')
    manifest_commit = freecad.get('commit', freecad.get('source_commit'))
    if freecad.get('build_revision') != spec['build_revision'] or manifest_commit != spec['source_commit']:
        raise ValueError('FreeCAD build revision or source commit does not match target')
    pinned = target['input']
    label = manifest.get('axisflow_version')
    combined = pinned['axisflow_version'] + '/' + pinned['axisflow_build_id']
    if label not in (pinned['axisflow_version'], combined):
        raise ValueError('AxisFlow version does not match target')
    if manifest.get('axisflow_source_commit') != pinned['source_commit']:
        raise ValueError('AxisFlow source commit does not match target')
    package = manifest.get('package')
    if not isinstance(package, dict):
        raise ValueError('Input manifest package does not match target')
    if package.get('sha256') != pinned['package_sha256'] or package.get('bytes') != pinned['package_bytes']:
        raise ValueError('Input manifest package SHA or size does not match target')
    if manifest.get('payload_prefix') != pinned['payload_prefix']:
        raise ValueError('Input manifest payload prefix does not match target')
    declared = manifest.get('payload_files')
    if not isinstance(declared, dict) or len(declared) != pinned['payload_file_count']:
        raise ValueError('Input manifest payload file count does not match target')
    for name, digest in declared.items():
        reject_unsafe_zip_name(name)
        if not isinstance(digest, str):
            raise ValueError('Input manifest payload hash is invalid: ' + str(name))
    if declared.get('AxisFlow.pyd') != pinned['module_sha256']:
        raise ValueError('Input manifest module SHA does not match target')
    if declared.get('LICENSE') != pinned['license_sha256']:
        raise ValueError('Input manifest license SHA does not match target')
    info_path = pinned['source_info_path']
    source_path = pinned['source_archive_path']
    if info_path in declared and declared[info_path] != pinned['source_info_sha256']:
        raise ValueError('Input manifest SOURCE-INFO SHA does not match target')
    if source_path in declared and declared[source_path] != pinned['source_archive_sha256']:
        raise ValueError('Input manifest source archive SHA does not match target')
    source = manifest.get('source') if isinstance(manifest.get('source'), dict) else {}
    if source.get('sha256') not in (None, pinned['source_archive_sha256']):
        raise ValueError('Input manifest source archive SHA does not match target')
    declared_count = source.get('source_files', manifest.get('source_files'))
    if 'source_files' in source and 'source_files' in manifest and source['source_files'] != manifest['source_files']:
        raise ValueError('Input manifest source file counts disagree')
    if declared_count not in (None, pinned['source_file_count']):
        raise ValueError('Input manifest source file count does not match target')
    if _manifest_sha(manifest, 'source_info') not in (None, pinned['source_info_sha256']):
        raise ValueError('Input manifest SOURCE-INFO SHA does not match target')
    if _manifest_sha(manifest, 'license') not in (None, pinned['license_sha256']):
        raise ValueError('Input manifest license SHA does not match target')
    supplements = manifest.get('supplements', {})
    if not isinstance(supplements, dict) or set(supplements) != set(pinned['supplement_paths']):
        raise ValueError('Input manifest supplements do not match the target allow-list')
    for relative, entry in supplements.items():
        expected = supplement_sha(relative, pinned)
        if not isinstance(entry, dict) or entry.get('sha256') != expected:
            raise ValueError('Supplement SHA in the input manifest does not match target: ' + relative)
    return declared


def supplement_sha(relative, pinned):
    if relative == pinned['source_info_path']:
        return pinned['source_info_sha256']
    if relative == pinned['source_archive_path']:
        return pinned['source_archive_sha256']
    raise ValueError('Supplement is not a pinned source or SOURCE-INFO path: ' + relative)


def read_input_file(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError('Input file is missing: ' + str(path))
    return path.read_bytes()


def locate_package(args, manifest):
    if args.payload_archive:
        return Path(args.payload_archive)
    recorded = manifest.get('package', {}).get('path')
    if not recorded:
        raise ValueError('Input manifest package path is missing')
    return Path(recorded)


def locate_supplement(relative, args, entry):
    if args.supplement_root:
        root = Path(os.path.abspath(args.supplement_root))
        candidate = Path(os.path.abspath(root / relative))
        if not same_or_inside(candidate, root):
            raise ValueError('Supplement path escapes the supplement root: ' + relative)
        return candidate
    recorded = entry.get('path') if isinstance(entry, dict) else None
    if not recorded:
        raise ValueError('Supplement path is missing from the input manifest: ' + relative)
    return Path(recorded)


def select_payload(members, prefix):
    selected = {}
    ignored = 0
    for name, payload in members.items():
        if not name.startswith(prefix):
            ignored += 1
            continue
        relative = name[len(prefix):]
        if not relative:
            continue
        reject_unsafe_zip_name(relative)
        if relative.endswith('/'):
            raise ValueError('Payload prefix contains a directory entry: ' + relative)
        selected[relative] = payload
    return selected, ignored


def require_payload_inventory(selected, declared, pinned):
    if set(selected) != set(declared) or len(selected) != pinned['payload_file_count']:
        raise ValueError('Package payload inventory does not match the target')
    for name, digest in declared.items():
        if sha(selected[name]) != digest:
            raise ValueError('Payload file does not match the input manifest: ' + name)
    for name, expected, label in (
            ('AxisFlow.pyd', pinned['module_sha256'], 'AxisFlow module'),
            ('LICENSE', pinned['license_sha256'], 'AxisFlow license')):
        if sha(selected[name]) != expected:
            raise ValueError(label + ' SHA-256 does not match target')


def load_supplements(args, manifest, selected, pinned):
    added = {}
    occupied = {name.casefold() for name in selected}
    for relative in pinned['supplement_paths']:
        if relative.casefold() in occupied:
            raise ValueError('Supplement collides with an original payload file: ' + relative)
        entry = manifest['supplements'][relative]
        data = read_input_file(locate_supplement(relative, args, entry))
        expected = supplement_sha(relative, pinned)
        if sha(data) != expected:
            raise ValueError('Supplement bytes do not match target: ' + relative)
        if entry.get('bytes') not in (None, len(data)):
            raise ValueError('Supplement size in the input manifest does not match the file: ' + relative)
        added[relative] = data
        occupied.add(relative.casefold())
    return added


def require_source_archive(payload, pinned):
    relative = pinned['source_archive_path']
    if relative not in payload:
        raise ValueError('Source archive is missing from the AxisFlow payload')
    data = payload[relative]
    if sha(data) != pinned['source_archive_sha256']:
        raise ValueError('Source archive SHA-256 does not match target')
    members = read_zip_members(data)
    if len(members) != pinned['source_file_count']:
        raise ValueError('Source archive file count does not match target')
    if not any(name == 'LICENSE' or name.endswith('/LICENSE') for name in members):
        raise ValueError('Source archive does not contain LICENSE')
    info = pinned['source_info_path']
    if info not in payload or sha(payload[info]) != pinned['source_info_sha256']:
        raise ValueError('SOURCE-INFO SHA-256 does not match target')
    if sha(payload['LICENSE']) != pinned['license_sha256']:
        raise ValueError('AxisFlow license SHA-256 does not match target')


def verify_external_package(args, manifest, target, target_id):
    pinned = target['input']
    declared = require_manifest_matches_target(manifest, target, target_id)
    package_path = locate_package(args, manifest)
    data = read_input_file(package_path)
    if len(data) != pinned['package_bytes'] or sha(data) != pinned['package_sha256']:
        raise ValueError('Input package SHA-256 or size does not match target')
    selected, ignored = select_payload(
        read_zip_members(data, pinned_windows_package=True), pinned['payload_prefix'])
    require_payload_inventory(selected, declared, pinned)
    supplements = load_supplements(args, manifest, selected, pinned)
    selected.update(supplements)
    require_source_archive(selected, pinned)
    inspect_pe_module(selected['AxisFlow.pyd'], target['python_dll'])
    return {
        'package_path': package_path,
        'payload': selected,
        'original_count': pinned['payload_file_count'],
        'ignored_members': ignored,
        'supplements': supplements,
    }


def collect_runtime(root):
    runtime = {}
    base = root / 'UniStation'
    for path in sorted(base.rglob('*')):
        if not path.is_file() or '__pycache__' in path.parts or path.suffix == '.pyc':
            continue
        if path.suffix not in RUNTIME_SUFFIXES:
            raise ValueError('Unexpected runtime source: ' + str(path))
        name = path.relative_to(base).as_posix()
        payload = path.read_bytes()
        if name.endswith('.py'):
            ast.parse(payload.decode('utf-8-sig'), feature_version=(3, 11))
        elif name.endswith(('.svg', '.ts')):
            ET.fromstring(payload)
        runtime[name] = payload
    if 'InitGui.py' not in runtime or 'unistation/__init__.py' not in runtime:
        raise ValueError('Missing workbench entry points')
    return runtime


def installed_package_xml(root, config, target):
    """Build the installed metadata copy. The checkout package.xml is not written.

    FreeCAD 1.1 keeps metadata maximum 1.1.5 so a fourth revision component
    still matches the supported 1.1.4 line. That boundary is not extra support:
    startup and the setup probe keep the runtime maximum. FreeCAD 26.3 uses the
    target metadata minimum and maximum, both 26.3.0 plus the pinned revision.
    """
    metadata = ET.parse(root / 'package.xml').getroot()
    if metadata.findtext(f'{{{NS}}}version') != config['version']:
        raise ValueError('Metadata/config version mismatch')
    freecad = target['freecad']
    metadata.find(f'{{{NS}}}freecadmin').text = freecad['metadata_minimum']
    metadata.find(f'{{{NS}}}freecadmax').text = freecad['metadata_maximum']
    metadata.find(f'{{{NS}}}pythonmin').text = target['python_version']
    dependency = None
    for element in metadata.findall(f'{{{NS}}}depend'):
        if (element.text or '').strip() == 'AxisFlow' and element.get('type') == 'addon':
            dependency = element
    if dependency is None:
        raise ValueError('AxisFlow dependency is missing from package metadata')
    dependency.set('version_gte', target['input']['axisflow_version'])
    subdirectory = metadata.find(f'{{{NS}}}content/{{{NS}}}workbench/{{{NS}}}subdirectory')
    if subdirectory is None:
        raise ValueError('Workbench subdirectory is missing from package metadata')
    subdirectory.text = './'
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(metadata, encoding='utf-8') + b'\n'


def render_startup_macro(root, target):
    freecad = target['freecad']
    major, minor = target['python_version'].split('.')
    tokens = {
        '@PYTHON_MAJOR@': major,
        '@PYTHON_MINOR@': minor,
        '@PYTHON_VERSION@': target['python_version'],
        '@FREECAD_MIN@': freecad['minimum'],
        '@FREECAD_MAX@': freecad['maximum'],
        '@FREECAD_REVISION@': freecad['build_revision'] or '',
        '@FREECAD_SOURCE_COMMIT@': freecad['source_commit'] or '',
    }
    for value in tokens.values():
        if not re.fullmatch(r'[0-9A-Za-z.+-]*', value):
            raise ValueError('Refusing an unsafe startup-macro value')
    text = (root / 'packaging/installer/Start-UniStation.FCMacro').read_text(encoding='utf-8-sig')
    for token, value in tokens.items():
        text = text.replace(token, value)
    leftover = TOKEN_RE.findall(text)
    if leftover:
        raise ValueError('Unreplaced startup-macro tokens: ' + ', '.join(sorted(set(leftover))))
    ast.parse(text, feature_version=(3, 11))
    return text


def collect_docs(root):
    guide = root / 'packaging/installer/USER-GUIDE.md'
    docs = {'INSTALL.md': guide.read_bytes()}
    for path in sorted((root / 'docs').iterdir()):
        if path.is_file() and path.suffix in {'.md', '.json'}:
            docs[path.relative_to(root).as_posix()] = path.read_bytes()
    for path in sorted((root / 'packaging').rglob('*.md')):
        docs[path.relative_to(root).as_posix()] = path.read_bytes()
    return docs


def build_runtime_payload(root, config, target, verified):
    sources = collect_runtime(root)
    source_hashes = {name: sha(payload) for name, payload in sorted(sources.items())}
    runtime = dict(sources)
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        runtime[name] = (root / name).read_bytes()
    runtime['package.xml'] = installed_package_xml(root, config, target)
    manifest = {
        'version': config['version'],
        'kind': 'Windows installer runtime',
        'status': 'preparation-only',
        'target_id': verified['target_id'],
        'input_package_sha256': target['input']['package_sha256'],
        'source_kind': 'current UniStation source tree',
        'runtime_sources': source_hashes,
        'generated_files': ['package.xml'],
        'files': {name: sha(payload) for name, payload in sorted(runtime.items())},
    }
    runtime['PACKAGE-MANIFEST.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode('utf-8')
    return runtime, source_hashes


def build_support(root, config, target, runtime, axisflow, docs, macro):
    own_sources = {name: (root / name).read_bytes() for name in INSTALLER_SOURCES}
    own_sources.update({
        'UniStation/' + name: payload
        for name, payload in runtime.items()
        if name not in ('LICENSE', 'THIRD_PARTY_NOTICES.md', 'package.xml', 'PACKAGE-MANIFEST.json')
    })
    for name in docs:
        if name != 'INSTALL.md':
            own_sources[name] = (root / name).read_bytes()
    licenses = (
        b'UniStation: GPL-3.0-only\r\n\r\n' + runtime['LICENSE']
        + b'\r\n\r\nAxisFlow: LGPL-2.1-or-later\r\n\r\n' + axisflow['LICENSE'])
    return {
        'Start-UniStation.FCMacro': macro.encode('utf-8'),
        'USER-GUIDE.txt': b'\xef\xbb\xbf' + docs['INSTALL.md'],
        'USER-CHECK.txt': b'\xef\xbb\xbf' + (root / 'packaging/installer/USER-CHECK.md').read_bytes(),
        'LICENSE-UniStation.txt': runtime['LICENSE'],
        'LICENSE-AxisFlow.txt': axisflow['LICENSE'],
        'Installer-source.zip': source_zip(own_sources),
        'LICENSES.txt': licenses,
    }


def render_target_nsh(config, target, target_id):
    freecad = target['freecad']
    lines = [
        '; Generated preview defines for one Windows target.',
        '; This is not a release tag and not a declaration of FreeCAD support.',
        '; FreeCADCmd --version does not prove the source commit or a full ABI.',
        '!define TARGET_ID "' + target_id + '"',
        '!define VERSION "' + config['version'] + '"',
        '!define FILEVERSION "' + config['file_version'] + '"',
        '!define FREECAD_MIN "' + freecad['minimum'] + '"',
        '!define FREECAD_MAX "' + freecad['maximum'] + '"',
        '!define PYTHON_VERSION "' + target['python_version'] + '"',
        '!define PYTHON_DLL "' + target['python_dll'] + '"',
        '!define PYTHON_ABI "' + target['python_abi'] + '"',
        '!define AXISFLOW_VERSION "' + target['input']['axisflow_version'] + '"',
        '!define AXISFLOW_BUILD_ID "' + target['input']['axisflow_build_id'] + '"',
    ]
    if freecad.get('build_revision'):
        lines.append('!define FREECAD_BUILD_REVISION "' + freecad['build_revision'] + '"')
    if freecad.get('source_commit'):
        lines.append('!define FREECAD_SOURCE_COMMIT "' + freecad['source_commit'] + '"')
    installer = target.get('installer', {})
    for key, value in installer.items():
        if isinstance(value, str) and key in {
                'registry_key', 'uninstall_key', 'owner', 'shortcut_label',
                'start_menu_folder', 'display_prefix'}:
            lines.append('!define ' + key.upper() + ' "' + value + '"')
    return '\n'.join(lines) + '\n'


def render_copy_tables(groups):
    lines = ['; Generated from the exact payload inventory. Do not edit.']
    for group in GROUP_ORDER:
        lines.append('!macro Copy' + group + ' SOURCE DEST')
        for name in sorted(groups[group]):
            relative = name.replace('/', '\\')
            parent = str(PurePosixPath(name).parent).replace('/', '\\')
            destination = '${DEST}' if parent == '.' else '${DEST}\\' + parent
            lines.extend([
                '  CreateDirectory "' + destination + '"',
                '  ClearErrors',
                '  CopyFiles /SILENT "${SOURCE}\\' + relative + '" "' + destination + '"',
                '  IfErrors install_failed',
            ])
        lines.append('!macroend')
    return '\n'.join(lines) + '\n'


def git_text(root, *args):
    result = subprocess.run(
        ['git', '-c', 'safe.directory=' + root.resolve().as_posix(), '-C', str(root), *args],
        env=dict(os.environ, GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never'),
        capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise ValueError('Git provenance could not be read: ' + detail)
    return result.stdout.replace('\r\n', '\n').rstrip('\n')


def read_git_provenance(root):
    commit = require_text(git_text(root, 'rev-parse', 'HEAD'), r'[0-9a-f]{40}', 'git commit')
    branch = git_text(root, 'rev-parse', '--abbrev-ref', 'HEAD')
    status = git_text(root, '-c', 'core.quotepath=false', 'status', '--porcelain')
    dirty = bool(status)
    return {
        'commit': commit,
        'branch': branch,
        'dirty': dirty,
        'status': status,
        'provenance_kind': 'dirty-preview' if dirty else 'clean-commit',
        'is_release_commit': False,
        'release_tag': None,
        'note': ('Working-tree preview at the recorded base commit. Dirty state is explicit. '
                 'This is not a clean release commit or tag.' if dirty else
                 'Clean commit from a clean working tree. Tag/release association is not '
                 'asserted by the builder and must be verified separately at publication.'),
    }


def input_trees(root, manifest_path, package_path, supplement_paths, supplement_root):
    trees = [Path(os.path.abspath(root)), Path(os.path.abspath(manifest_path)).parent]
    if supplement_root:
        trees.append(Path(os.path.abspath(supplement_root)))
    for path in supplement_paths:
        trees.append(Path(os.path.abspath(path)).parent)
    package_parent = Path(os.path.abspath(package_path)).parent
    trees.append(package_parent)
    for tree in list(trees):
        if 'installer-inputs' in tree.parts:
            index = tree.parts.index('installer-inputs')
            trees.append(Path(*tree.parts[:index + 1]))
    return trees


def assert_output_available(output, forbidden):
    absolute = os.path.abspath(output)
    cursor = Path(absolute)
    while not cursor.exists():
        parent = cursor.parent
        if parent == cursor:
            break
        cursor = parent
    while True:
        if cursor.exists() and is_reparse_point(cursor):
            raise ValueError('Output path uses a symlink or reparse point: ' + str(cursor))
        parent = cursor.parent
        if parent == cursor:
            break
        cursor = parent
    if os.path.lexists(absolute):
        raise ValueError('Refusing to overwrite existing output: ' + absolute)
    for tree in forbidden:
        if same_or_inside(absolute, tree):
            if same_or_inside(tree, ROOT):
                raise ValueError('Output directory is inside the checkout: ' + absolute)
            raise ValueError('Output directory is inside an input tree: ' + absolute)


def stage_destination(stage, group, name):
    reject_unsafe_zip_name(name)
    if name.endswith('/'):
        raise ValueError('Unsafe stage path: ' + name)
    destination = stage / group / PurePosixPath(name)
    if not same_or_inside(destination, stage / group):
        raise ValueError('Stage path escapes its group: ' + name)
    return destination


def write_verified_output(output, groups, extras):
    output.mkdir(parents=True, exist_ok=False)
    expected = {}
    seen = {}
    for group in GROUP_ORDER:
        for name, payload in groups[group].items():
            relative = 'stage/' + group + '/' + name
            key = relative.casefold()
            if key in seen:
                raise ValueError('Windows case collision in stage: ' + relative)
            seen[key] = relative
            destination = stage_destination(output / 'stage', group, name)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(payload)
            expected[relative] = payload
    for name, payload in extras.items():
        destination = output / name
        if destination.parent != output:
            raise ValueError('Generated file must stay in the output directory: ' + name)
        destination.write_bytes(payload)
        expected[name] = payload
    actual = {}
    for path in output.rglob('*'):
        if path.is_file():
            actual[path.relative_to(output).as_posix()] = path.read_bytes()
    if set(actual) != set(expected) or any(actual[name] != payload for name, payload in expected.items()):
        raise ValueError('Written output does not match the computed file list')
    return {name: sha(payload) for name, payload in sorted(actual.items())}


def run_makensis(makensis, script, definitions, cwd):
    command = [str(makensis), '/V2', '/INPUTCHARSET', 'UTF8']
    command.extend('/D' + name + '=' + str(value) for name, value in definitions.items())
    command.append(str(script))
    result = subprocess.run(
        command, cwd=str(cwd), capture_output=True, text=True, encoding='utf-8',
        errors='replace', timeout=180)
    log = (result.stdout or '') + (result.stderr or '')
    if result.returncode:
        raise ValueError('makensis failed for ' + str(script) + ':\n' + log[-4000:])
    return log


def verify_makensis(config, makensis):
    expected = config.get('compiler', {}).get('executable_sha256')
    if not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{64}', expected):
        raise ValueError('compiler.executable_sha256 must pin the trusted makensis.exe')
    path = Path(makensis)
    if not path.is_file():
        raise ValueError('makensis was not found: ' + str(path))
    actual = sha(path.read_bytes())
    if actual != expected:
        raise ValueError('makensis SHA-256 does not match the trusted compiler pin: ' + actual)


def verify_current_documentation(docs, config):
    text = docs.get('docs/installation.md', b'').decode('utf-8', 'replace')
    if config['version'] not in text:
        raise ValueError('docs/installation.md must identify the release version ' + config['version'])


def installer_definitions(config, target, target_id, payload, outfile):
    freecad = target['freecad']
    installer = target['installer']
    display = '1.1' if freecad['minimum'].startswith('1.1.') else freecad['minimum']
    default_mod = target.get('default_mod_directory', r'%APPDATA%\FreeCAD\v1-1\Mod')
    return {
        'VERSION': config['version'],
        'FILEVERSION': config['file_version'],
        'FREECAD_MIN': freecad['minimum'],
        'FREECAD_MAX': freecad['maximum'],
        'PYTHON_VERSION': target['python_version'],
        'PYTHON_DLL': target['python_dll'],
        'PAYLOAD': str(payload),
        'TABLES': str(payload.parent / 'payload.nsh'),
        'OUTFILE': str(outfile),
        'OWNER': installer['owner'],
        'REGKEY': installer['registry_key'],
        'UNKEY': installer['uninstall_key'],
        'FREECAD_DISPLAY': display,
        'DEFAULT_MOD_DIR': default_mod.replace('%APPDATA%', '$APPDATA'),
        'DEFAULT_MOD_DISPLAY': default_mod,
        'START_MENU_FOLDER': installer.get('start_menu_folder', 'UniStation'),
        'SHORTCUT_LABEL': installer.get(
            'shortcut_label', 'UniStation - FreeCAD' if display == '1.1' else 'UniStation - FreeCAD ' + display),
        'DISPLAY_NAME': installer.get('display_prefix', 'UniStation') + ' ' + config['version'] + ' / AxisFlow',
    }


def release_manifest(config, target, target_id, verified, source_hashes, provenance,
                     args, output, exe_name, launcher_sha, makensis, written):
    files = {}
    for path in output.rglob('*'):
        if path.is_file() and path.name not in ('BUILD-MANIFEST.json', 'SHA256SUMS.txt'):
            files[path.relative_to(output).as_posix()] = sha(path.read_bytes())
    exe = output / exe_name
    launcher = output / 'Launch-UniStation.exe'
    pinned = target['input']
    return {
        'schema_version': 2,
        'kind': 'release-build-manifest',
        'status': 'installer-built',
        'target_id': target_id,
        'version': config['version'],
        'file_version': config['file_version'],
        'artifact_suffix': target.get('artifact_suffix'),
        'exe': exe_name,
        'exe_sha256': sha(exe.read_bytes()),
        'exe_bytes': exe.stat().st_size,
        'launcher_sha256': launcher_sha,
        'launcher_bytes': launcher.stat().st_size,
        'compiler': {
            'name': config['compiler']['name'],
            'version': config['compiler']['version'],
            'makensis_sha256': sha(Path(makensis).read_bytes()),
        },
        'git': provenance,
        'runtime_source_count': len(source_hashes),
        'runtime_source_hashes': source_hashes,
        'generated_runtime_files': ['package.xml', 'PACKAGE-MANIFEST.json'],
        'inputs': {
            'input_manifest_sha256': sha(Path(args.input_manifest).read_bytes()),
            'package_sha256': pinned['package_sha256'],
            'package_bytes': pinned['package_bytes'],
            'module_sha256': pinned['module_sha256'],
            'axisflow_version': pinned['axisflow_version'],
            'axisflow_build_id': pinned['axisflow_build_id'],
            'axisflow_source_commit': pinned['source_commit'],
            'source_archive_sha256': pinned['source_archive_sha256'],
            'source_file_count': pinned['source_file_count'],
            'source_info_sha256': pinned['source_info_sha256'],
            'payload_file_count': verified['original_count'],
            'supplements': sorted(verified['supplements']),
        },
        'metadata': {
            'freecad_runtime_minimum': target['freecad']['minimum'],
            'freecad_runtime_maximum': target['freecad']['maximum'],
            'freecad_metadata_minimum': target['freecad']['metadata_minimum'],
            'freecad_metadata_maximum': target['freecad']['metadata_maximum'],
            'pythonmin': target['python_version'],
            'axisflow_version_gte': pinned['axisflow_version'],
        },
        'build_executed': True,
        'native_launcher_built': True,
        'installer_exe_present': True,
        'installer_executed': False,
        'tests_executed': False,
        'gui_executed': False,
        'manual_acceptance': False,
        'files': files,
    }


def build_prepare_manifest(config, target, target_id, verified, source_hashes, written, provenance, args):
    pinned = target['input']
    freecad = target['freecad']
    supplements = {
        name: {'sha256': sha(payload), 'bytes': len(payload)}
        for name, payload in sorted(verified['supplements'].items())
    }
    return {
        'schema_version': 1,
        'kind': 'prepare-manifest',
        'status': 'preparation-only',
        'target_id': target_id,
        'version': config['version'],
        'file_version': config['file_version'],
        'preview_is_release': False,
        'release_tag': None,
        'tests_executed': False,
        'gui_executed': False,
        'installer_executed': False,
        'build_executed': False,
        'freecad_support_declared': False,
        'manual_acceptance': False,
        'support_complete': False,
        'native_launcher_built': False,
        'omitted_until_native_build': ['Launch-UniStation.exe', 'NSIS-COPYING.txt'],
        'installer_exe_present': False,
        'git': provenance,
        'runtime_source_count': len(source_hashes),
        'runtime_source_hashes': source_hashes,
        'generated_runtime_files': ['package.xml', 'PACKAGE-MANIFEST.json'],
        'metadata': {
            'freecad_runtime_minimum': freecad['minimum'],
            'freecad_runtime_maximum': freecad['maximum'],
            'freecad_metadata_minimum': freecad['metadata_minimum'],
            'freecad_metadata_maximum': freecad['metadata_maximum'],
            'metadata_maximum_extends_runtime_support': False,
            'metadata_note': (
                'The metadata bounds are the package comparison values. '
                'Startup and the setup probe use the runtime minimum and maximum. '
                'A higher metadata maximum, including 1.1.5 for the 1.1 line, '
                'does not add a supported release. FreeCAD 26.3 keeps metadata '
                'minimum equal to metadata maximum at the pinned revision.'),
            'pythonmin': target['python_version'],
            'axisflow_version_gte': pinned['axisflow_version'],
            'axisflow_build_id': pinned['axisflow_build_id'],
            'subdirectory': './',
        },
        'inputs': {
            'input_manifest_sha256': sha(Path(args.input_manifest).read_bytes()),
            'input_manifest_bytes': Path(args.input_manifest).stat().st_size,
            'package_sha256': pinned['package_sha256'],
            'package_bytes': pinned['package_bytes'],
            'payload_prefix': pinned['payload_prefix'],
            'original_payload_file_count': verified['original_count'],
            'ignored_package_member_count': verified['ignored_members'],
            'module_sha256': pinned['module_sha256'],
            'license_sha256': pinned['license_sha256'],
            'source_archive_path': pinned['source_archive_path'],
            'source_archive_sha256': pinned['source_archive_sha256'],
            'source_file_count': pinned['source_file_count'],
            'source_info_path': pinned['source_info_path'],
            'source_info_sha256': pinned['source_info_sha256'],
            'axisflow_source_commit': pinned['source_commit'],
            'supplements': supplements,
            'payload_archive_overridden': bool(args.payload_archive),
            'supplement_root_overridden': bool(args.supplement_root),
        },
        'axisflow_file_count': verified['original_count'] + len(verified['supplements']),
        'profile_id': target.get('profile_id'),
        'artifact_suffix': target.get('artifact_suffix'),
        'files': written,
    }


def prepare_installation(args):
    config = load_common_config(ROOT)
    document = load_build_targets(ROOT, config)
    target = select_target(document, args.target)
    ensure_prepare_only(args, target, args.target)
    manifest_path = Path(args.input_manifest)
    manifest = load_json(manifest_path)
    if manifest.get('target_id') != args.target:
        raise ValueError('Input manifest target does not match the selected target')
    verified = verify_external_package(args, manifest, target, args.target)
    verified['target_id'] = args.target
    macro = render_startup_macro(ROOT, target)
    runtime, source_hashes = build_runtime_payload(ROOT, config, target, verified)
    docs = collect_docs(ROOT)
    axisflow = verified['payload']
    provenance = read_git_provenance(ROOT)
    supplement_paths = []
    if not args.supplement_root:
        for relative in target['input']['supplement_paths']:
            supplement_paths.append(locate_supplement(relative, args, manifest['supplements'][relative]))
    forbidden = input_trees(
        ROOT, manifest_path, verified['package_path'], supplement_paths, args.supplement_root)
    assert_output_available(args.output_dir, forbidden)
    output = Path(os.path.abspath(args.output_dir))
    if args.prepare_only:
        support = build_support(ROOT, config, target, runtime, axisflow, docs, macro)
        groups = {'UniRuntime': runtime, 'UniDocs': docs, 'AxisFlow': axisflow, 'Support': support}
        extras = {
            'target.nsh': render_target_nsh(config, target, args.target).encode('utf-8-sig'),
            'payload.nsh': render_copy_tables(groups).encode('utf-8-sig'),
        }
        written = write_verified_output(output, groups, extras)
    else:
        makensis = Path(args.makensis).resolve()
        verify_makensis(config, makensis)
        verify_current_documentation(docs, config)
        exe_name = f"UniStation-{config['version']}-{target['artifact_suffix']}-setup.exe"
        with tempfile.TemporaryDirectory(prefix='ustn-launcher-') as temporary:
            launcher_out = Path(temporary) / 'Launch-UniStation.exe'
            launcher_defs = {
                'FILEVERSION': config['file_version'],
                'OUTFILE': str(launcher_out),
                'OWNER': target['installer']['owner'],
            }
            launcher_log = run_makensis(
                makensis, ROOT / 'packaging/installer/Launch-UniStation.nsi',
                launcher_defs, ROOT / 'packaging/installer')
            launcher = launcher_out.read_bytes()
        support = build_support(ROOT, config, target, runtime, axisflow, docs, macro)
        support['Launch-UniStation.exe'] = launcher
        groups = {'UniRuntime': runtime, 'UniDocs': docs, 'AxisFlow': axisflow, 'Support': support}
        extras = {
            'target.nsh': render_target_nsh(config, target, args.target).encode('utf-8-sig'),
            'payload.nsh': render_copy_tables(groups).encode('utf-8-sig'),
            'Launch-UniStation.exe': launcher,
            'launcher-compile.log': launcher_log.encode('utf-8'),
        }
        written = write_verified_output(output, groups, extras)
        definitions = installer_definitions(
            config, target, args.target, output / 'stage', output / exe_name)
        install_log = run_makensis(
            makensis, ROOT / 'packaging/installer/UniStation.nsi',
            definitions, ROOT / 'packaging/installer')
        (output / 'compile.log').write_text(install_log, encoding='utf-8')
        if not (output / exe_name).is_file():
            raise ValueError('makensis did not produce the expected installer: ' + exe_name)
        manifest = release_manifest(
            config, target, args.target, verified, source_hashes, provenance, args,
            output, exe_name, sha(launcher), makensis, written)
        (output / 'BUILD-MANIFEST.json').write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        checksums = []
        for path in sorted(output.rglob('*')):
            if path.is_file() and path.name != 'SHA256SUMS.txt':
                checksums.append(sha(path.read_bytes()) + '  ' + path.relative_to(output).as_posix())
        (output / 'SHA256SUMS.txt').write_text('\n'.join(checksums) + '\n', encoding='utf-8')
        return {
            'target': args.target, 'status': 'installer-built',
            'version': config['version'], 'installer': exe_name,
            'exe_sha256': manifest['exe_sha256'], 'exe_bytes': manifest['exe_bytes'],
            'runtime_sources': len(source_hashes),
            'build_executed': True, 'installer_executed': False,
            'tests_executed': False, 'gui_executed': False,
        }
    prepare_manifest = build_prepare_manifest(
        config, target, args.target, verified, source_hashes, written, provenance, args)
    manifest_path_out = Path(os.path.abspath(args.output_dir)) / 'PREPARE-MANIFEST.json'
    manifest_path_out.write_text(
        json.dumps(prepare_manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return {
        'target': args.target,
        'status': 'preparation-only',
        'version': config['version'],
        'runtime_sources': len(source_hashes),
        'axisflow_files': prepare_manifest['axisflow_file_count'],
        'support_complete': False,
        'tests_executed': False,
        'gui_executed': False,
        'installer_executed': False,
        'build_executed': False,
    }


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True)
    parser.add_argument('--input-manifest', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--payload-archive', type=Path)
    parser.add_argument('--supplement-root', type=Path)
    parser.add_argument('--makensis', type=Path)
    return parser.parse_args(argv)


def main(argv=None):
    try:
        summary = prepare_installation(parse_args(argv))
    except Exception as exc:
        print('Installer build failed: ' + str(exc), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
