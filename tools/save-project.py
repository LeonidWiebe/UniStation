"""Save the approved public file set to the current work branch; never merge or release."""
import argparse
from datetime import datetime, timezone
import json
import subprocess
import sys

from repository_guard import INVENTORY, ROOT, git, inventory, names, source_files, validate

POLICY_FILES = [
    INVENTORY, '.gitignore', '.gitattributes', 'tools/repository_guard.py', 'tools/save-project.py',
    'packaging/git-hooks/pre-commit', 'packaging/git-hooks/pre-push',
]
ORIGIN = 'https://github.com/LeonidWiebe/UniStation.git'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--push', action='store_true')
    parser.add_argument('--check-only', action='store_true')
    parser.add_argument('--message')
    args = parser.parse_args()
    if git('remote', 'get-url', 'origin').stdout.decode().strip() != ORIGIN:
        raise ValueError('Unexpected origin; no files saved or sent')
    branch = git('branch', '--show-current').stdout.decode().strip()
    if not branch.startswith(('work/', 'fix/', 'feature/', 'autosave/')):
        raise ValueError('Saving requires a work/, fix/, feature/ or autosave/ branch')
    if git('config', '--get', 'core.hooksPath', check=False).stdout.decode().strip() != 'packaging/git-hooks':
        raise ValueError('Install the source guards: git config core.hooksPath packaging/git-hooks')
    git_dir = ROOT / git('rev-parse', '--git-dir').stdout.decode().strip()
    if any((git_dir / x).exists() for x in ['MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply', 'index.lock']):
        raise ValueError('Git operation or index lock in progress')
    if git('diff', '--cached', '--quiet', check=False).returncode:
        raise ValueError('Existing staged changes require manual review; index left untouched')
    if git('diff', 'HEAD', '--quiet', '--', *POLICY_FILES, check=False).returncode:
        raise ValueError('Inventory/guard changes require manual review and commit before scheduled saving')
    result = validate(source_files())
    print('Public inventory:', json.dumps(result))
    if args.check_only:
        return
    # Explicit paths only. Never stage the workspace or use git add . / git add -A alone.
    paths = inventory((ROOT / INVENTORY).read_bytes()) | set(names(git('ls-files', '-z').stdout))
    git('add', '-A', '--pathspec-from-file=-', '--pathspec-file-nul', data=b'\0'.join(x.encode() for x in sorted(paths)) + b'\0')
    validate(source_files('staged'))
    if git('diff', '--cached', '--quiet', check=False).returncode:
        message = args.message or 'Checkpoint ' + datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        git('commit', '-m', message)
        print('Saved:', git('rev-parse', '--short', 'HEAD').stdout.decode().strip(), branch)
    else:
        print('No source changes to commit')
    if args.push:
        # Ordinary push rejects divergence; never force, pull, reset or merge here.
        git('push', '--set-upstream', 'origin', 'HEAD:refs/heads/' + branch)
        head = git('rev-parse', 'HEAD').stdout.decode().strip()
        remote = git('ls-remote', '--exit-code', 'origin', 'refs/heads/' + branch).stdout.decode().split()
        if not remote or remote[0] != head:
            raise ValueError('Remote verification failed; inspect branch before retrying')
        print('GitHub branch verified:', branch, head)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, UnicodeError, subprocess.TimeoutExpired) as error:
        print('Save BLOCKED:', error, file=sys.stderr)
        sys.exit(1)
