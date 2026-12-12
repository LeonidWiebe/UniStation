"""Validate the public source inventory without importing or running UniStation."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = 'packaging/source-files.json'
ROOT_FILES = {
    '.gitattributes', '.gitignore', 'CHANGELOG.md', 'CONTRIBUTING.md',
    'LICENSE', 'README.md', 'README.ru.md', 'THIRD_PARTY_NOTICES.md', 'package.xml',
}
EXTENSIONS = {
    'UniStation': {'.py', '.svg', '.ts', '.qm'},
    'docs': {'.md', '.json'},
    'tests': {'.py', '.FCMacro', '.json'},
    'tools': {'.py', '.ps1'},
    'packaging': {'.md', '.json', '.nsi', '.nsh', '.FCMacro', '.ico', '.ps1'},
}
HOOKS = {'packaging/git-hooks/pre-commit', 'packaging/git-hooks/pre-push'}
MAX_FILE = 1024 * 1024
MAX_TOTAL = 8 * MAX_FILE
SECRET = re.compile(
    r'gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,}'
    r'|-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'
    r'|https?://[^\s/:@]+:[^\s/@]+@|\bAKIA[A-Z0-9]{16}\b'
)


def git(*args, data=None, check=True):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never')
    result = subprocess.run(
        ['git', '-c', 'safe.directory=' + ROOT.as_posix(), '-C', str(ROOT), *args],
        input=data, capture_output=True, env=env, check=False, timeout=120,
    )
    if check and result.returncode:
        raise ValueError('git ' + args[0] + ' failed: ' + result.stderr.decode('utf-8', 'replace').strip())
    return result


def names(data):
    return [x.decode('utf-8') for x in data.split(b'\0') if x]


def inventory(data):
    doc = json.loads(data)
    files = doc.get('files')
    if doc.get('schema_version') != 1 or not isinstance(files, list):
        raise ValueError('Invalid source inventory')
    if not all(isinstance(x, str) for x in files) or files != sorted(set(files)):
        raise ValueError('Source inventory must contain sorted unique paths')
    if INVENTORY not in files:
        raise ValueError('Source inventory must include itself')
    return set(files)


def allowed_path(name):
    p = PurePosixPath(name)
    if p.as_posix() != name or p.is_absolute() or any(x in {'.', '..'} or x.startswith('.') for x in p.parts[1:]):
        return False
    if '\\' in name or ':' in name or any(x in {'__pycache__', 'tmp', 'dist', 'test-output', 'user-data', 'handoff'} for x in p.parts):
        return False
    return name in ROOT_FILES or name in HOOKS or (
        len(p.parts) > 1 and p.parts[0] in EXTENSIONS and p.suffix in EXTENSIONS[p.parts[0]]
    )


def blobs(entries):
    ids = list(dict.fromkeys(entries.values()))
    raw = git('cat-file', '--batch', data=('\n'.join(ids) + '\n').encode()).stdout
    values, offset = {}, 0
    for oid in ids:
        end = raw.index(b'\n', offset)
        got, kind, size = raw[offset:end].split()
        size = int(size)
        if got.decode() != oid or kind != b'blob':
            raise ValueError('Expected a regular Git blob')
        values[oid] = raw[end + 1:end + 1 + size]
        offset = end + 2 + size
    return {name: values[oid] for name, oid in entries.items()}


def source_files(mode='worktree', commit=None):
    if mode == 'worktree':
        paths = names(git('ls-files', '-z', '--cached', '--others', '--exclude-standard').stdout)
        result = {}
        for name in paths:
            path = ROOT / name
            if not path.exists():
                continue
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or not path.is_file():
                raise ValueError('Not a regular source file: ' + name)
            result[name] = path.read_bytes()
        return result
    entries = {}
    if mode == 'staged':
        raw = git('ls-files', '--stage', '-z').stdout
        for item in raw.split(b'\0'):
            if not item:
                continue
            header, name = item.split(b'\t', 1)
            file_mode, oid, stage = header.split()
            if stage != b'0' or file_mode not in {b'100644', b'100755'}:
                raise ValueError('Conflict, symlink or submodule in index')
            entries[name.decode('utf-8')] = oid.decode()
    else:
        raw = git('ls-tree', '-r', '-z', commit).stdout
        for item in raw.split(b'\0'):
            if not item:
                continue
            header, name = item.split(b'\t', 1)
            file_mode, kind, oid = header.split()
            if kind != b'blob' or file_mode not in {b'100644', b'100755'}:
                raise ValueError('Symlink or submodule in commit')
            entries[name.decode('utf-8')] = oid.decode()
    return blobs(entries)


def validate(files):
    if INVENTORY not in files:
        raise ValueError('Missing source inventory')
    expected = inventory(files[INVENTORY])
    extra, missing = set(files) - expected, expected - set(files)
    if extra or missing:
        raise ValueError('Inventory mismatch; extra=' + repr(sorted(extra)) + '; missing=' + repr(sorted(missing)))
    total = 0
    for name, data in files.items():
        if not allowed_path(name):
            raise ValueError('Forbidden public path: ' + name)
        if len(data) > MAX_FILE:
            raise ValueError('Source file exceeds 1 MiB: ' + name)
        total += len(data)
        if PurePosixPath(name).suffix in {'.ico', '.qm'}:
            continue
        text = data.decode('utf-8-sig')
        if SECRET.search(text):
            raise ValueError('Possible credential in ' + name + ' (value withheld)')
        if name.endswith('.md'):
            for target in re.findall(r'!?\[[^\]\n]*\]\(([^)\n]+)\)', text):
                target = target.strip().strip('<>')
                if re.match(r'^[A-Za-z]:[\\/]', target) or target.lower().startswith('file:'):
                    raise ValueError('Machine-local documentation link in ' + name)
                url = urlsplit(target)
                if url.scheme or url.netloc or not url.path:
                    continue
                resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path)))
                if resolved not in files:
                    raise ValueError('Missing public documentation target: ' + name + ' -> ' + target)
    if total > MAX_TOTAL:
        raise ValueError('Public sources exceed 8 MiB')
    return {'files': len(files), 'bytes': total}


def pre_push(stream):
    checked = set()
    for line in stream:
        local_ref, local_sha, remote_ref, remote_sha = line.split()
        if set(local_sha) == {'0'}:
            raise ValueError('Branch/tag deletion requires a separate reviewed procedure')
        # Inspect intermediate outgoing trees as well as the tip. Exclude only
        # history already reachable from fetched origin refs for a new branch.
        commits = git('rev-list', local_sha, '--not', '--remotes=origin').stdout.decode().splitlines()
        for commit in [local_sha, *commits]:
            if commit not in checked:
                validate(source_files('commit', commit))
                checked.add(commit)
    print('Public source guard: checked', len(checked), 'outgoing commit(s)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--staged', action='store_true')
    group.add_argument('--commit')
    group.add_argument('--pre-push', nargs='*')
    args = parser.parse_args()
    if args.pre_push is not None:
        pre_push(sys.stdin)
    else:
        mode = 'staged' if args.staged else 'commit' if args.commit else 'worktree'
        print('Public source guard:', json.dumps(validate(source_files(mode, args.commit))))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, UnicodeError, subprocess.TimeoutExpired) as error:
        print('Public source guard BLOCKED:', error, file=sys.stderr)
        sys.exit(1)
