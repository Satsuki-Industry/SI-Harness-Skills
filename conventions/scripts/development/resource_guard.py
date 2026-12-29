"""Publish a bounded, pinned file once in an approved local scratch root.

Caller owns a private work/ and a stable, trusted outbox/. Writers cooperate
by creating a new slot per generation, never replacing or recycling one.
This checks bytes only. Neither provenance, adoption nor write permission
can be established here. No defence against a hostile filesystem administrator.
"""
import argparse
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

from project_context import digest, encode, normalized, regular, require


LIMIT = 32 * 1024 * 1024


def directory(path):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and
            not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            'expected a local directory without links')
    return info


def destination(root, output, pin):
    require(root.is_absolute() and '..' not in root.parts and
            not str(root).startswith(('\\\\', '//')), 'use an absolute local root')
    directory(root)
    require(root.resolve(strict=True) == root, 'use the canonical root')
    require(re.fullmatch(r'outbox/[A-Za-z0-9][A-Za-z0-9_-]{0,95}\.candidate',
                         normalized(output)), 'expected outbox/<generation>.candidate')
    require(re.fullmatch('[a-f0-9]{64}', pin), 'expected lowercase SHA-256')
    directory(root/'outbox')
    return root/normalized(output)


def read_file(root, name):
    path = regular(root, name)
    with path.open('rb') as source:
        info = os.fstat(source.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                0 < info.st_size <= LIMIT, 'expected 1 byte to 32 MiB')
        data = source.read(info.st_size + 1)
        require(len(data) == info.st_size and
                os.path.samestat(info, regular(root, name).lstat()), 'file changed during read')
        return data


def verify(root, output, pin):
    destination(root, output, pin)
    try:
        actual = digest(read_file(root, output))
    except FileNotFoundError:
        return 'MISSING'
    return 'VERIFIED' if actual == pin else 'CHANGED'


def promote(staged, target):
    # Both names are in the same directory. Never fall back to replace/copy.
    if os.name == 'nt':
        os.rename(staged, target)  # Windows rename fails if target exists.
    else:
        os.link(staged, target, follow_symlinks=False)


def publish(root, candidate, output, pin):
    target = destination(root, output, pin)
    require(normalized(candidate).startswith('work/'), 'expected work/<candidate>')
    data = read_file(root, candidate)
    if digest(data) != pin:
        return 'CHANGED'
    folder = directory(target.parent)
    fd, temporary = tempfile.mkstemp(dir=target.parent, prefix='.stage-', suffix='.tmp')
    staged = Path(temporary)
    owner = os.fstat(fd)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(fd)
        require(os.path.samestat(folder, directory(target.parent)) and
                os.path.samestat(owner, staged.lstat()) and staged.lstat().st_nlink == 1,
                'staging location changed')
        try:
            promote(staged, target)
        except FileExistsError:
            # In a race POSIX may briefly show two names for the winner.
            # An ambiguous existing slot is never adopted or replaced.
            try:
                if verify(root, output, pin) == 'VERIFIED':
                    return 'ALREADY_PRESENT'
            except (OSError, ValueError):
                pass
            return 'CONFLICT'
    finally:
        # Remove only the temporary name created here. Keep interrupted
        # attempts for recovery; never enumerate or clean up another writer.
        try:
            if os.path.samestat(folder, directory(target.parent)) and os.path.samestat(owner, staged.lstat()):
                staged.unlink()
        except FileNotFoundError:
            pass
    return 'PUBLISHED' if verify(root, output, pin) == 'VERIFIED' else 'CHANGED'


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('action', choices=('publish', 'verify'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--candidate')
    args = parser.parse_args()
    if (args.action == 'publish') != (args.candidate is not None):
        parser.error('only publish requires --candidate')
    try:
        if args.action == 'publish':
            status = publish(args.root, args.candidate, args.output, args.sha256)
        else:
            status = verify(args.root, args.output, args.sha256)
    except (OSError, ValueError) as exc:
        parser.error(f'{exc}; verify the slot before any retry')
    sys.stdout.buffer.write(encode(dict(status=status, output=args.output,
                                       expected_sha256=args.sha256, production_ready=False)))
    return 0 if status in ('PUBLISHED', 'VERIFIED', 'ALREADY_PRESENT') else 1


if __name__ == '__main__':
    raise SystemExit(main())
