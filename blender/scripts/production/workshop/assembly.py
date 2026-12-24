"""Turn geometry into review hypotheses; separately reconcile approved regions. No bpy or writes."""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import runpy

import numpy as np


_parts = runpy.run_path(str(Path(__file__).with_name('parts.py')))
_handoff = runpy.run_path(str(Path(__file__).with_name('handoff.py')))


def _check(scene, doc):
    if not scene or not isinstance(doc, dict) or _parts['_signature'](scene) != doc.get('geometry_sha256'):
        raise ValueError('geometry changed or missing; recapture and review the selections')


def _id(value):
    if (not isinstance(value, (tuple, list)) or len(value) != 2 or not isinstance(value[0], str)
            or type(value[1]) is not int or value[1] < 0):
        raise ValueError('expected [mesh, island seed]')
    return tuple(value)


def _cylinder(points, tolerance):
    """Conservative fit for complete rings/cylinders. No axis inference from a short arc."""
    if len(points) < 16:
        return None
    center = points.mean(axis=0)
    p = points - center
    _, axes = np.linalg.eigh(p.T @ p)
    for i in range(3):
        axis = axes[:, i]
        uv = p @ np.delete(axes, i, axis=1)
        r = np.linalg.norm(uv, axis=1)
        radius = np.median(r)
        if radius <= 5 * tolerance:
            continue
        shell = np.abs(r - radius) <= tolerance
        if shell.mean() < .95:
            continue
        angles = np.sort(np.arctan2(*uv[shell].T))
        if np.diff(np.r_[angles, angles[0] + 2 * np.pi]).max() > np.pi / 4:
            continue
        h = p[shell] @ axis
        if np.ptp(h) <= tolerance:
            continue
        return dict(center=center.tolist(), axis=axis.tolist(), radius=float(radius), length=float(np.ptp(h)))
    return None


def _orientation(mesh, indices, cylinder):
    """Area-weighted radial winding. Caps contribute no radial area."""
    axis = np.asarray(cylinder['axis'])
    net = total = 0.
    for start in range(0, len(indices), 32768):
        v = mesh['points'][mesh['tri'][indices[start:start+32768]]]
        normals = np.cross(v[:, 1]-v[:, 0], v[:, 2]-v[:, 0])
        delta = v.mean(axis=1) - cylinder['center']
        radial = delta - np.outer(delta @ axis, axis)
        weights = np.einsum('ij,ij->i', radial, normals)
        net += weights.sum()
        total += np.abs(weights).sum()
    if not total or abs(net) < .95 * total:
        return 'unknown'
    return 'inward' if net < 0 else 'outward'


def _features(scene, limit, tolerance):
    # One stable sort per mesh, not a mesh scan per seed. Largest islands first.
    ranked, spans = [], {}
    for name, mesh in scene.items():
        labels = mesh['seeds'][mesh['faces']]
        order = np.argsort(labels, kind='stable')
        counts = np.bincount(labels)
        stop = counts.cumsum()
        spans[name] = order, stop, counts
        ids = np.flatnonzero(counts)
        for seed in ids[np.argsort(-counts[ids], kind='stable')[:limit + 1]]:
            ranked.append((-int(counts[seed]), name, int(seed)))
    features = {}
    for _, name, seed in sorted(ranked)[:limit]:
        order, stop, counts = spans[name]
        mesh = scene[name]
        indices = order[stop[seed] - counts[seed]:stop[seed]]
        xyz = mesh['points'][np.unique(mesh['tri'][indices])]
        lo, hi = xyz.min(0), xyz.max(0)
        dims = hi - lo
        cylinder = _cylinder(xyz, tolerance)
        if cylinder:
            cylinder['orientation'] = _orientation(mesh, indices, cylinder)
        desc = 'cylindrical' if cylinder else 'thin' if dims.min() <= .12 * dims.max() else 'volume'
        features[name, seed] = dict(target=[name, seed], shape=desc, center=((lo + hi) / 2).tolist(),
                                    dimensions=dims.tolist(), vertices=len(xyz), cylinder=cylinder)
    return features, len(ranked) > limit


def _resolve(row, observations):
    motions, functions, sources, part_ids = set(), set(), set(), set()
    for hint in observations:
        src = hint.get('evidence')
        if not _handoff['text'](src):
            raise ValueError('each observation needs a provenance reference')
        if 'motion' in hint:
            if hint['motion'] not in ('fixed', 'rotate', 'slide', 'press', 'flex'):
                raise ValueError('unsupported motion')
            motions.add(hint['motion'])
        if 'function' in hint:
            if not _known(hint['function']):
                raise ValueError('missing physical function')
            functions.add(hint['function'])
        if 'part_id' in hint:
            if not _known(hint['part_id']):
                raise ValueError('unresolved part ID')
            part_ids.add(hint['part_id'])
        if not {'part_id', 'motion', 'function'} & hint.keys():
            raise ValueError('observation has no part, motion or function')
        sources.add(src)
    motion = next(iter(motions)) if len(motions) == 1 else None
    role = {'rotate': 'rotary_component', 'press': 'press_control', 'slide': 'slider',
            'flex': 'flexible_component'}.get(motion, 'unresolved')
    if not motion or motion == 'fixed':
        if row['cylinder']:
            role = 'possible_bore' if row['cylinder']['orientation'] == 'inward' else 'sleeve_or_shaft'
        elif row['shape'] == 'thin':
            role = 'panel_or_insert'
    confidence = 'low'
    if len(functions) > 1 or len(motions) > 1 or len(part_ids) > 1:
        role, confidence = 'unresolved', 'conflict'
    elif functions or motion:
        role = next(iter(functions), role)
        confidence = 'supported' if functions and motion and len(sources) >= 2 else 'provisional'
    row.update(role=role, confidence=confidence, motion=motion, evidence=sorted(sources),
               functions=sorted(functions), part_ids=sorted(part_ids))


def infer(scene, cad, hints, *, tolerance, limit=128):
    """Rank shape hypotheses and veto conflicting CAD unions; never approve a part graph."""
    _check(scene, cad)
    if (type(limit) is not int or not 1 <= limit <= 256 or type(tolerance) not in (int, float)
            or not np.isfinite(tolerance) or tolerance <= 0):
        raise ValueError('expected positive world tolerance and 1..256 islands')
    rows, truncated = _features(scene, limit, tolerance)
    issues, relations, groups = [], [], []
    if truncated:
        issues.append('partial_island_scope')
    observations = defaultdict(list)
    for hint in hints:
        if not isinstance(hint, dict):
            raise ValueError('expected observation dictionary')
        key = _id(hint.get('target'))
        if key not in rows:
            raise ValueError('unknown or out-of-scope target')
        observations[key].append(hint)
    for key, row in rows.items():
        _resolve(row, observations[key])
        if row['confidence'] == 'conflict':
            issues.append(f'contradictory_evidence:{key}')
    repeated = set()
    for a, b in combinations(rows.values(), 2):
        pair = dict(a=a['target'], b=b['target'])
        if (tuple(b['target']) not in repeated and tuple(a['target']) not in repeated
                and a['shape'] == b['shape'] and a['vertices'] == b['vertices']
                and np.max(np.abs(np.subtract(a['dimensions'], b['dimensions']))) <= tolerance):
            relations.append(dict(pair, kind='repeat', basis='same bounds and vertex count only'))
            repeated.add(tuple(b['target']))
        ca, cb = a['cylinder'], b['cylinder']
        if ca and cb:
            axis = np.asarray(ca['axis'])
            delta = np.subtract(ca['center'], cb['center'])
            separation = float(np.linalg.norm(np.cross(delta, axis)))
            if abs(np.dot(axis, cb['axis'])) >= .99999 and separation <= tolerance:
                relations.append(dict(pair, kind='coaxial', axis_distance=separation,
                                      radial_difference=abs(ca['radius'] - cb['radius'])))
    for contact in cad['contacts']:
        a, b = _id(contact['a']), _id(contact['b'])
        if a not in rows or b not in rows:
            continue
        relations.append(dict(a=list(a), b=list(b), kind='boundary', status=contact['status'],
                              gap=contact['gap_max'], reasons=contact['reasons']))
    for group in cad['groups']:
        keys = [_id(end) for end in group]
        if not all(key in rows for key in keys):
            issues.append('incomplete_group')
            continue
        members = [rows[key] for key in keys]
        motions = {m['motion'] for m in members if m['motion']}
        functions = {f for m in members for f in m['functions']}
        part_ids = {f for m in members for f in m['part_ids']}
        if max(len(motions), len(functions), len(part_ids)) > 1 or any(m['confidence'] == 'conflict' for m in members):
            issues.append(f'split_review:{keys}')
        else:
            groups.append(group)
    return dict(geometry_sha256=cad['geometry_sha256'], candidates=list(rows.values()), relations=relations,
                groups=groups, truncated=truncated, issues=issues, cad_issues=cad['issues'],
                production_action='none', accepted=None)


def _known(value):
    return _handoff['text'](value) and value.lower() not in {'unknown', 'unresolved', 'pending', '待定', '未决'}


def bind(scene, approved, *, verify=True):
    """Convert independently reviewed base regions into a handoff plan. No writes or remapping."""
    _check(scene, approved)
    parts, materials = approved.get('parts'), approved.get('materials')
    if (not isinstance(parts, dict) or not parts or not isinstance(materials, dict) or not materials
            or type(verify) is not bool or any(not _known(k) or not isinstance(v, dict) for k, v in materials.items())):
        raise ValueError('expected named parts, named materials and boolean verify')
    planned = {key: dict(value, regions=[]) for key, value in materials.items()}
    order = sorted(planned)
    indices = {key: i for i, key in enumerate(order)}
    targets = {name: np.full(len(mesh['slots']), -1, np.int32) for name, mesh in scene.items()}
    issues, regions, differences = [], [], {}
    for part_id, part in parts.items():
        if not _known(part_id) or '/' in part_id or not isinstance(part, dict):
            raise ValueError('invalid part ID')
        if not _known(part.get('function')) or not _known(part.get('evidence')):
            issues.append(f'unresolved:{part_id}')
        areas = part.get('regions')
        if not isinstance(areas, dict) or not areas:
            raise ValueError('missing part regions')
        for area, row in areas.items():
            if not _known(area) or '/' in area or not isinstance(row, dict):
                raise ValueError('invalid region')
            name, mat = row.get('mesh'), row.get('material')
            if not _known(name) or not _known(mat) or name not in scene or mat not in planned:
                raise ValueError('unknown mesh or material')
            region = part_id + '/' + area
            selection = {k: v for k, v in row.items() if k not in ('mesh', 'material')}
            mask = _parts['_selection'](selection, scene[name]['seeds'])
            if np.any(targets[name][mask] != -1):
                issues.append(f'overlap:{region}')
            targets[name][mask] = indices[mat]
            planned[mat]['regions'].append(region)
            regions.append(region)
    for name, mesh in scene.items():
        if np.any(targets[name] < 0):
            issues.append(f'unmapped:{name}')
        if verify:
            lookup = np.array([indices.get(k, -2) for k in mesh['materials']] + [-2], dtype=np.int32)
            slots = mesh['slots']
            actual = lookup[np.where((slots >= 0) & (slots < len(lookup) - 1), slots, -1)]
            wrong = np.flatnonzero(actual != targets[name])
            if len(wrong):
                issues.append(f'mismatch:{name}')
                differences[name] = dict(count=len(wrong), sample=wrong[:32].tolist())
    payload = dict(regions=regions, materials=planned)
    controls = _handoff['plan'](payload, issues)
    return dict(ok=not issues, plan=payload if not issues else None, controls=controls, issues=issues,
                differences=differences, verified_slots=verify, geometry_sha256=approved['geometry_sha256'],
                production_action='none', accepted=None)
