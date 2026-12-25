"""Audit a material plan or a local reuse evidence package. Never open Blender or approve work."""
import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import stat
import sys


def text(value):
    return isinstance(value, str) and bool(value) and value.strip() == value


def names(values):
    return (isinstance(values, list) and bool(values) and all(map(text, values))
            and len(set(values)) == len(values))


def plan(data, issues):
    regions, materials = data.get('regions'), data.get('materials')
    if not names(regions) or not isinstance(materials, dict) or not materials:
        issues.append('need distinct regions and material bindings')
        return {}
    owners, groups, controls = {}, {}, {'recolor': set(), 'swap': set(), 'disable': set()}
    for name, row in materials.items():
        if not text(name) or not isinstance(row, dict) or not names(row.get('regions')):
            issues.append(f'{name}: invalid material or region list')
            continue
        for region in row['regions']:
            if region in owners:
                issues.append(f'{region}: overlapping material assignments')
            owners[region] = name
        family, base, ink = (row.get(k) for k in ('family', 'base', 'print'))
        if not text(family) or not text(base) or 'print' not in row or (ink is not None and not text(ink)):
            issues.append(f'{name}: identify family, base control and print control or null')
            continue
        controls['recolor'].add(base)
        if ink is not None:
            controls['swap'].add(ink)
            controls['disable'].add(ink)
        finishes = []
        for layer in ('metal', 'coat'):
            key = row.get(layer)
            if key is not None:
                if not text(key):
                    issues.append(f'{name}: invalid {layer} control')
                    continue
                controls.setdefault('disable_' + layer, set()).add(key)
                finishes.append((layer, key))
        groups.setdefault((family, base, ink, tuple(finishes)), []).append(name)
    occupied = set()
    for op, keys in controls.items():
        if op == 'disable':  # same print layer as swap
            continue
        for key in sorted(occupied & keys):
            issues.append(f'{key}: base, print, metal and coat controls must be independent')
        occupied.update(keys)
    for name in sorted(set(regions) ^ set(owners)):
        issues.append(f'{name}: missing or undeclared region')
    for group in groups.values():
        if sum(not text(materials[m].get('reason')) for m in group) > 1:
            issues.append('explain independent variants or reuse: ' + ', '.join(sorted(group)))
    return {op: sorted(keys) for op, keys in controls.items() if keys}


def evidence(root, ref, role):
    """Resolve only regular files below an operator-selected package root."""
    if not isinstance(ref, dict) or not text(ref.get('path')):
        raise ValueError('missing file reference')
    raw = ref['path']
    parts = raw.split('/')
    if ('\\' in raw or ':' in raw or PureWindowsPath(raw).anchor or
            any(part in ('', '.', '..') or part.endswith((' ', '.')) or PureWindowsPath(part).is_reserved()
                for part in parts)):
        raise ValueError('use package-relative paths with /')
    digest = ref.get('sha256')
    if not text(digest) or not re.fullmatch('[a-f0-9]{64}', digest):
        raise ValueError('expected lowercase sha256')
    path = root
    for part in parts:
        path = path / part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('link or junction not permitted')
    if not stat.S_ISREG(info.st_mode) or not info.st_size or not path.resolve(strict=True).is_relative_to(root):
        raise ValueError('expected nonempty local regular file')
    if role == 'source' and path.suffix.lower() != '.blend':
        raise ValueError('editable .blend required')
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    after = path.stat()
    if (h.hexdigest() != digest or info.st_mtime_ns != after.st_mtime_ns
            or info.st_size != after.st_size or info.st_ino != after.st_ino):
        raise ValueError('digest mismatch or changed during read')
    return digest


def review(data, root, controls, issues):
    def verify(ref, role):
        try:
            return evidence(root, ref, role)
        except (ValueError, OSError) as exc:
            issues.append(f'{role}: {exc}')
            return None

    source = verify(data.get('source'), 'source')
    if not source:
        return
    if verify(data.get('guide'), 'guide') == source:
        issues.append('guide cannot be the source')
    deps = data.get('dependencies')
    if not isinstance(deps, list):
        issues.append('list external dependencies, [] only if self-contained')
    else:
        for i, ref in enumerate(deps):
            verify(ref, f'dependencies[{i}]')
    checks = data.get('checks')
    if not isinstance(checks, dict):
        issues.append('missing checks')
        return
    required = {'reopen': [], 'rerender': [], **controls}
    for op in sorted(set(checks) - set(required)):
        issues.append(f'{op}: unexpected check; verify scope')
    for op, keys in required.items():
        row = checks.get(op)
        if not isinstance(row, dict):
            issues.append(f'{op}: missing check')
            continue
        if row.get('source_sha256') != source:
            issues.append(f'{op}: wrong source revision')
        if row.get('passed') is not True or not text(row.get('observed')):
            issues.append(f'{op}: missing observation or not passed')
        if row.get('protected_changes') != []:
            issues.append(f'{op}: protected changes or not assessed')
        if keys and row.get('controls', keys if len(keys) == 1 else None) != keys:
            issues.append(f'{op}: list all tested controls in plan order')
        if verify(row.get('evidence'), op) == source:
            issues.append(f'{op}: source is not test evidence')


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError('duplicate JSON keys')
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('mode', choices=('plan', 'review'))
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--root', type=Path, help='approved local package root; default: manifest directory')
    args = parser.parse_args()
    report = dict(production_action='none', accepted=None, mode=args.mode, issues=[])
    try:
        data = json.loads(args.manifest.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
        if not isinstance(data, dict):
            raise ValueError('expected JSON object')
        report['controls'] = plan(data, report['issues'])
        if args.mode == 'review' and not report['issues']:
            root = (args.root or args.manifest.parent).resolve(strict=True)
            review(data, root, report['controls'], report['issues'])
        status = int(bool(report['issues']))
    except (ValueError, OSError, RecursionError) as exc:
        report['issues'].append(str(exc))
        status = 2
    print(json.dumps(report))
    return status


if __name__ == '__main__':
    sys.exit(main())
