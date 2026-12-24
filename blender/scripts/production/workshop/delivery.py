"""Read-only single-mesh evidence review. No scene access on import or CLI."""
from argparse import ArgumentParser
from collections import Counter
import json
from math import isfinite
from pathlib import Path
import sys


def inspect_mesh(obj, *, deform_names=None):
    """Read the supplied Object-mode mesh, not selection, depsgraph or disk."""
    if obj.type != 'MESH' or obj.mode != 'OBJECT':
        raise ValueError('pass an explicit Object-mode mesh; do not switch modes here')
    mesh = obj.data
    directed, used = Counter(), set()
    triangles = degenerate = 0
    for face in mesh.polygons:
        verts = tuple(face.vertices)
        directed.update(zip(verts, verts[1:] + verts[:1]))
        triangles += max(0, len(verts) - 2)
        degenerate += len(verts) < 3 or not isfinite(face.area) or face.area <= 0
        used.add(face.material_index)

    boundary = faulty = 0
    for edge in mesh.edges:
        a, b = edge.vertices
        forward, backward = directed[a, b], directed[b, a]
        if forward + backward == 1:
            boundary += 1
        elif (forward, backward) != (1, 1):
            faulty += 1
    slots = obj.material_slots
    result = {
        'mesh': obj.name, 'triangles': triangles, 'degenerate': degenerate,
        'boundary': boundary, 'edge_faults': faulty,
        'bad_slots': sum(not 0 <= i < len(slots) or slots[i].material is None for i in used),
        'unused_slots': len(set(range(len(slots))) - used),
        'active_uv': mesh.uv_layers.active.name if mesh.uv_layers.active is not None else None,
    }
    if deform_names is not None:
        if isinstance(deform_names, str):
            raise ValueError('deform_names must be a collection of deform bone names')
        names = set(deform_names)
        indices = {g.index for g in obj.vertex_groups if g.name in names}
        zero = peak = 0
        for vertex in mesh.vertices:
            n = sum(g.group in indices and g.weight > 0 for g in vertex.groups)
            zero += n == 0
            peak = max(peak, n)
        result.update(unweighted=zero, max_influences=peak)
    return result


def review(data):
    errors, warnings = [], []
    report = {'ok': False, 'scope': 'declared_mesh_evidence_only', 'errors': errors, 'warnings': warnings}
    if not isinstance(data, dict):
        errors.append('expected JSON object')
        return report

    def count(key, minimum=0):
        value = data.get(key)
        if type(value) is not int or value < minimum:
            errors.append(f'{key}: need measured integer >= {minimum}')
            return None
        return value

    def clean(*keys):
        for key in keys:
            n = count(key)
            if n:
                errors.append(f'{key}: {n} unresolved')

    def limit(metric, budget):
        measured, cap = count(metric, 1), count(budget, 1)
        if measured and cap and measured > cap:
            errors.append(f'{metric}: {measured} exceeds {budget}={cap}')

    for key in ('mesh', 'evidence'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f'{key}: identify mesh and review evidence')
    target, surface = data.get('target'), data.get('surface')
    if target not in ('game', 'render', 'print'):
        errors.append('target: game, render or print required')
    if surface not in ('sheet', 'solid'):
        errors.append('surface: specify sheet or solid')
    clean('degenerate', 'edge_faults')
    if target == 'print' or surface == 'solid':
        clean('boundary')
    elif count('boundary'):
        warnings.append('sheet: compare exposed borders and backfaces with the approved silhouette')
    if target == 'game':
        limit('triangles', 'tri_budget')
    else:
        count('triangles', 1)

    if target == 'print':
        if surface != 'solid':
            errors.append('print requires a closed solid')
        clean('intersections')
        wall, minimum = data.get('wall_mm'), data.get('min_wall_mm')
        if not all((type(n) is int or type(n) is float and isfinite(n)) and n > 0 for n in (wall, minimum)):
            errors.append('wall_mm and min_wall_mm: need positive physical dimensions')
        elif wall < minimum:
            errors.append(f'wall_mm: {wall} below required {minimum}')
    elif target in ('render', 'game'):
        clean('bad_slots')
        if count('unused_slots'):
            warnings.append('unused_slots: inspect before export; do not delete reserved assignments')
        for flag in ('skinned', 'textured'):
            if type(data.get(flag)) is not bool:
                errors.append(f'{flag}: require explicit boolean')
        if data.get('textured') is True:
            clean('texture_faults', 'uv_bad_faces')
            if not isinstance(data.get('active_uv'), str) or not data['active_uv'].strip():
                errors.append('active_uv: identify the UV set actually used')
        if data.get('skinned') is True:
            clean('unweighted')
            if target == 'game':
                limit('max_influences', 'influence_limit')
            else:
                count('max_influences', 1)
    report['ok'] = not errors
    return report


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('evidence', help='UTF-8 JSON file or - for stdin')
    args = parser.parse_args()
    try:
        text = sys.stdin.buffer.read() if args.evidence == '-' else Path(args.evidence).read_bytes()
        result = review(json.loads(text.decode('utf-8-sig')))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['ok'] else 1)
