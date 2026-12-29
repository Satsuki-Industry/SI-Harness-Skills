"""Review a declared scene graph and measurements without mutating scene or gates."""
from collections import defaultdict, deque
import math

import scene_families


CONTACT = {'SUPPORTED_BY', 'RESTING_ON', 'ATTACHED_TO'}
VISUAL = {'ILLUMINATES', 'OCCLUDES'}
PHYSICAL = CONTACT | {'HINGED_TO', 'CONTAINED_IN', 'CLEARANCE_FROM'}


def _require(ok, label):
    if not ok:
        raise ValueError(label)


def _rows(value):
    _require(isinstance(value, list), 'expected_array')
    return value


def _key(value):
    _require(isinstance(value, str) and value.strip(), 'invalid_id')
    return value


def _index(items):
    result = {}
    for row in _rows(items):
        key = _key(row['id'])
        _require(key not in result, 'duplicate_id:' + key)
        result[key] = row
    return result


def _number(x):
    _require(type(x) in (float, int) and math.isfinite(x), 'expected_finite_number')
    return x


def _sweep(edge):
    """Continuous signed Z rotation: endpoints and any closest azimuth in the arc."""
    x, y, _ = map(_number, _rows(edge['pivot']))
    travel = _number(edge['travel_deg'])
    limit = _number(edge['minimum'])
    _require(limit >= 0 and 0 < abs(travel) <= 360, 'invalid_sweep')
    sign = 1 if travel > 0 else -1

    def spheres(items):
        for row in _rows(items):
            a, b, z, radius = map(_number, _rows(row))
            _require(radius > 0, 'invalid_radius')
            yield math.hypot(a-x, b-y), math.atan2(b-y, a-x), z, radius

    fixed = list(spheres(edge['fixed']))
    best = math.inf, None
    for r, alpha, z, radius in spheres(edge['moving']):
        for s, beta, h, other in fixed:
            alignment = sign * (math.degrees(sign * (beta-alpha)) % 360)
            for angle in (0, travel, alignment):
                if abs(angle) <= abs(travel):
                    d = alpha + math.radians(angle) - beta
                    gap = math.hypot(r*math.cos(d)-s, r*math.sin(d), z-h) - radius - other
                    best = min(best, (_number(gap), angle))
    _require(best[1] is not None, 'empty_sweep')
    return dict(status='FAIL' if best[0] < limit else 'PASS', min_gap=best[0], angle_deg=best[1])


def _measure(edge):
    if edge['type'] in CONTACT and edge.get('gaps') != [] and 'gaps' in edge:
        gaps = [_number(x) for x in _rows(edge['gaps'])]
        tolerance = _number(edge['tolerance'])
        _require(tolerance >= 0, 'invalid_tolerance')
        worst = max(gaps, key=abs)
        return dict(status='FAIL' if abs(worst) > tolerance else 'PASS', worst_gap=worst)
    if edge['type'] == 'CLEARANCE_FROM' and 'pivot' in edge:
        return _sweep(edge)
    return dict(status='REVIEW_REQUIRED')


def _review(data):
    objects = _index(data['objects'])
    _require(objects, 'empty_objects')
    evidence = _index(data.get('evidence', []))
    edges = _index(data.get('relationships', []))
    sources, families, shared, graph = (defaultdict(set) for _ in range(4))
    for name, obj in objects.items():
        for key, index in [('source_id', sources), ('family', families)]:
            if obj.get(key) is not None:
                index[_key(obj[key])].add(name)
        for key in _rows(obj.get('shared_ids', [])):
            shared[_key(key)].add(name)
    for key, edge in edges.items():
        a, b, kind = edge['subject'], edge['target'], edge['type']
        _require(a in objects and b in objects and a != b, 'invalid_endpoints:' + key)
        _require(kind in VISUAL | PHYSICAL | {'DEPENDS_ON', 'MAY_DEPEND_ON'}, 'invalid_relation:' + key)
        origin, dependent = (a, b) if kind in VISUAL else (b, a)
        graph[origin].add((dependent, kind))
        if kind == 'CLEARANCE_FROM':
            graph[dependent].add((origin, kind))

    queue = deque()
    stale, similar, preserved = set(), set(), set()
    for event in _rows(data.get('changes', [])):
        name, kind = event['target'], event['kind']
        _require(name in objects and kind in {'geometry','transform','material','lighting','camera','shared'},
                 'invalid_change')
        targets = {name}
        if kind == 'geometry':
            targets.update(sources.get(objects[name].get('source_id'), ()))
        elif kind == 'shared':
            targets = shared[_key(event['shared_id'])]
            _require(name in targets, 'shared_owner_mismatch')
        queue.extend((obj, kind not in {'material','lighting','camera'}, False) for obj in targets)
    feedback = _rows(data.get('feedback', []))
    selected = scene_families.selection(feedback, objects)
    for event in feedback:
        stale.update(_rows(event.get('invalidate', [])))
        preserved.update(_rows(event.get('preserve', [])))
    _require(stale <= evidence.keys() and preserved <= objects.keys(), 'unknown_feedback_reference')
    extra = {}
    if selected:
        for field, mapping in [('source_id', sources), ('family', families)]:
            for value in {objects[k].get(field) for k in selected} - {None}:
                similar.update(mapping[value])
        similar.difference_update(selected)
        direct = selected | similar
        queue.extend((obj, True, False) for obj in direct)
        # Never enqueue inferred candidates. Their evidence and protected scope stay intact.
        extra['family_review'] = scene_families.discover(objects, selected, direct)
    visited = set()
    while queue:
        item = queue.popleft()
        if item in visited:
            continue
        visited.add(item)
        node, physical, uncertain = item
        for child, kind in graph[node]:
            if physical or kind not in PHYSICAL:
                queue.append((child, physical and kind not in VISUAL, uncertain or kind == 'MAY_DEPEND_ON'))
    # A confirmed path wins even if an uncertain path reached the same node first.
    affected = {node for node, _, uncertain in visited if not uncertain}
    spatial = {node for node, physical, uncertain in visited if physical and not uncertain}
    pending = {node for node, _, uncertain in visited if uncertain} - affected
    affected_edges, pending_edges, pending_evidence = set(), set(), set()
    for key, row in edges.items():
        if row['type'] == 'MAY_DEPEND_ON':
            if not affected or row['target'] in affected or row['target'] in pending:
                pending_edges.add(key)
        elif {row['subject'], row['target']} & (spatial if row['type'] in PHYSICAL else affected):
            affected_edges.add(key)
    for key, row in evidence.items():
        members = set(_rows(row['objects']))
        _require(members and members <= objects.keys(), 'invalid_evidence_scope:' + key)
        if members & affected:
            stale.add(key)
        elif key not in stale and members & pending:
            pending_evidence.add(key)

    checks, errors, warnings = [], [], []
    if affected:
        warnings.append('impact_review_required')
    if pending_edges:
        warnings.append('unconfirmed_dependency')
        extra.update(pending_relations=sorted(pending_edges), pending_objects=sorted(pending),
                     pending_evidence=sorted(pending_evidence))
    if selected:
        candidates = extra['family_review']
        if candidates['candidate_count']:
            warnings.append('family_candidates_require_review')
        if any(candidates[k] for k in ('unmapped_targets', 'unknown_render', 'incomplete_meshes')):
            warnings.append('family_scope_incomplete')
    for key, edge in edges.items():
        if edge['type'] not in CONTACT | {'CLEARANCE_FROM'}:
            continue
        if affected and key not in affected_edges:
            continue
        result = _measure(edge)
        checks.append(dict(id=key, **result))
        if result['status'] == 'FAIL':
            errors.append('relation_out_of_tolerance:' + key)
        elif result['status'] != 'PASS':
            warnings.append('relation_unmeasured:' + key)
    if not checks and not affected:
        warnings.append('no_measurements')
    return dict(status='FAIL' if errors else 'REVIEW_REQUIRED' if warnings else 'PASS',
                errors=errors, warnings=warnings, affected_objects=sorted(affected),
                protected_objects=sorted((objects.keys() - affected - pending) | preserved),
                similar_objects=sorted(similar), stale_evidence=sorted(stale), relation_checks=checks,
                affected_relations=sorted(affected_edges), **extra)


def review(data: dict) -> dict:
    try:
        return _review(data)
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        return dict(status='FAIL', errors=['invalid_impact:' + str(exc)], warnings=[], relation_checks=[],
                    affected_objects=[], similar_objects=[], protected_objects=[], stale_evidence=[], affected_relations=[])


def contact_gaps(depsgraph, subject, target, anchors):
    """Nearest surface signed distances in world units; anchors are subject-local XYZ."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    src = subject.evaluated_get(depsgraph)
    dst = target.evaluated_get(depsgraph)
    mesh = dst.to_mesh()
    try:
        _require(mesh and mesh.polygons, 'empty_support_mesh')
        tree = BVHTree.FromPolygons([dst.matrix_world @ v.co for v in mesh.vertices],
                                    [tuple(p.vertices) for p in mesh.polygons])
        gaps = []
        for xyz in anchors:
            point = src.matrix_world @ Vector(xyz)
            hit, normal, _, dist = tree.find_nearest(point)
            _require(hit is not None, 'missing_surface')
            gaps.append(dist if normal.dot(point-hit) >= 0 else -dist)
        return gaps
    finally:
        dst.to_mesh_clear()
