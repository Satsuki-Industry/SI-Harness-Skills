"""Check explicit face assignments against an independently approved selection. No Blender startup."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


def fingerprint(path):
    digest = hashlib.sha256()
    if not path.is_file():
        raise ValueError('expected a regular source file')
    before = path.stat()
    if not before.st_size:
        raise ValueError('empty source')
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError('source changed during read')
    return digest.hexdigest()


def assignment(obj, material):
    """Capture all slots of one actual material on a caller-supplied base mesh."""
    if obj.type != 'MESH' or obj.mode != 'OBJECT' or material is None:
        raise ValueError('explicit Object-mode mesh and material required')
    slots = {i for i, slot in enumerate(obj.material_slots) if slot.material == material}
    if not slots:
        raise ValueError('material not bound to this object')
    faces = obj.data.polygons
    return dict(mesh=obj.name, polygons=len(faces),
                assigned=[f.index for f in faces if f.material_index in slots])


def face_set(values, count, required):
    if (not isinstance(values, list) or (required and not values)
            or any(type(i) is not int or not 0 <= i < count for i in values)):
        raise ValueError('invalid or missing face selection')
    ids = set(values)
    if len(ids) != len(values):
        raise ValueError('duplicate face index')
    return ids


def check(source, data):
    if not isinstance(data, dict) or not isinstance(data.get('sha256'), str) or not re.fullmatch(
            '[0-9a-fA-F]{64}', data['sha256']):
        raise ValueError('expected source sha256')
    observed = fingerprint(source)
    report = dict(ok=False, sha256=observed, scope='supplied_face_sets_only', meshes=[], issues=[])
    if observed != data['sha256'].lower():
        report['issues'].append('source_changed')
        return report
    meshes = data.get('meshes')
    if not isinstance(meshes, list) or not meshes:
        raise ValueError('no meshes')
    seen = set()
    for row in meshes:
        if not isinstance(row, dict):
            raise ValueError('invalid mesh record')
        name, count = row.get('mesh'), row.get('polygons')
        if not isinstance(name, str) or not name.strip() or name in seen or type(count) is not int or count < 1:
            raise ValueError('expected distinct mesh names and positive polygon counts')
        seen.add(name)
        wanted = face_set(row.get('approved'), count, True)
        actual = face_set(row.get('assigned'), count, False)
        missing, spill = wanted - actual, actual - wanted
        if missing or spill:
            report['issues'].append('assignment_mismatch:' + name)
        report['meshes'].append(dict(mesh=name, missing=sorted(missing)[:32], spill=sorted(spill)[:32],
                                     missing_count=len(missing), spill_count=len(spill)))
    report['ok'] = not report['issues']
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('manifest')
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read() if args.manifest == '-' else Path(args.manifest).read_bytes()
        result = check(args.source, json.loads(raw.decode('utf-8-sig')))
    except (ValueError, OSError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(2)
    print(json.dumps(result))
    sys.exit(int(not result['ok']))
