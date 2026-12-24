"""Read-only coverage check of a closed, per-frame cache sequence (Python 3.10+)."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat


def regular(info):
    # Reject symlinks and Windows reparse points, even if their targets exist.
    return (stat.S_ISREG(info.st_mode) and
            not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def unique_keys(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError('duplicate digest key')
    return result


def expected_hashes(path, names):
    if not regular(path.lstat()):
        raise ValueError('expected a regular digest file')
    data = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or set(data) != set(names):
        raise ValueError('digest keys must match the requested filenames exactly')
    if not all(isinstance(v, str) and re.fullmatch('[0-9a-fA-F]{64}', v) for v in data.values()):
        raise ValueError('expected hexadecimal SHA-256 values')
    return data


def inspect_frame(path, digest):
    try:
        info = path.lstat()
        if not regular(info):
            return 'not_regular'
        if not info.st_size:
            return 'empty'
        if digest:
            hasher = hashlib.sha256()
            with path.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    hasher.update(chunk)
            if hasher.hexdigest() != digest.lower():
                return 'hash_mismatch'
    except FileNotFoundError:
        return 'missing'
    except OSError:
        return 'io_error'
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('directory', type=Path)
    p.add_argument('--pattern', required=True, help='one filename, e.g. dust.####.vdb')
    p.add_argument('--start', type=int, required=True)
    p.add_argument('--end', type=int, required=True)
    p.add_argument('--step', type=int, default=1)
    p.add_argument('--sha256', type=Path, help='JSON object mapping filenames to expected digests')
    args = p.parse_args()
    if args.step < 1 or args.end < args.start or (args.end - args.start) % args.step:
        p.error('use an increasing range with a positive step landing on the end frame')
    if (args.end - args.start) // args.step >= 100000:
        p.error('check at most 100000 frames at a time')
    match = re.fullmatch(r'([^#<>:"/\\|?*\x00-\x1f]*)(#{1,16})([^#<>:"/\\|?*\x00-\x1f]*)', args.pattern)
    if not match or args.pattern.endswith((' ', '.')):
        p.error('use a plain filename with a single group of 1 to 16 # characters')
    prefix, pad, suffix = match.groups()
    frames = range(args.start, args.end + 1, args.step)
    names = {n: prefix + str(n).zfill(len(pad)) + suffix for n in frames}
    try:
        root = args.directory.resolve(strict=True)
        if not root.is_dir():
            p.error('expected a cache directory')
        hashes = expected_hashes(args.sha256, names.values()) if args.sha256 else {}
    except (OSError, ValueError, RuntimeError) as exc:
        p.error(str(exc))
    issues = []
    for frame, name in names.items():
        reason = inspect_frame(root / name, hashes.get(name))
        if reason:
            issues.append({'frame': frame, 'file': name, 'reason': reason})
    print(json.dumps({'directory': str(root), 'pattern': args.pattern, 'start': args.start,
                      'end': args.end, 'step': args.step, 'checked': len(names),
                      'hashes_checked': bool(hashes), 'issues': issues}))
    return int(bool(issues))


if __name__ == '__main__':
    raise SystemExit(main())
