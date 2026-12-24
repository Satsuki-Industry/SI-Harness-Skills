"""Read-only projection checks. Only capture() requires a running Blender context."""
from collections import Counter
from copy import deepcopy
from math import atan2, degrees, dist, isfinite


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _number(value):
    return type(value) in (float, int) and isfinite(value)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _array(value, rows, columns, key):
    _require(isinstance(value, list) and len(value) == rows and all(
        isinstance(row, list) and len(row) == columns and all(map(_number, row))
        for row in value), key)
    return value


def _index(records, label, reject):
    """Discard *all* records of a contested ID; first-wins depends on input order."""
    _require(isinstance(records, list), label)
    result, duplicates = {}, set()
    for i, row in enumerate(records):
        if not isinstance(row, dict) or not _text(row.get('id')):
            reject(None, f'{label}:id:{i}')
            continue
        key = row['id']
        if key in result:
            duplicates.add(key)
        result[key] = row
    for key in sorted(duplicates):
        del result[key]
        reject(key, f'duplicate:{label}:{key}')
    return result


def _binding(anchor):
    v = anchor['vertices']
    _require(_text(anchor['object']) and isinstance(v, list) and len(v) == 2
             and all(type(i) is int and i >= 0 for i in v) and v[0] != v[1], 'edge_binding')
    return anchor['object'], tuple(v)


def _project(matrix, xyz, width, height, key):
    p = [*xyz, 1]
    x, y, z, w = [sum(a*b for a, b in zip(row, p)) for row in matrix]
    _require(all(map(isfinite, (x,y,z,w))) and w > 0 and -w <= z <= w, 'clip_depth:' + key)
    result = [(1+x/w)*width/2, (1-y/w)*height/2]
    _require(all(map(isfinite, result)), 'invalid_projection:' + key)
    return result


def _in_frame(pair, size, excluded, key):
    """Clip only declared non-corresponding ends. Preserve the raw projection for diagnostics."""
    lo, hi = 0., 1.
    error = 'outside_frame:' + key
    for a, b, bound in zip(*pair, size):
        if a == b:
            _require(0 <= a <= bound, error)
            continue
        t0, t1 = sorted((-a/(b-a), (bound-a)/(b-a)))
        lo, hi = max(lo,t0), min(hi,t1)
    _require(lo < hi, error)
    clipped = [name for name, flag in [('start',lo>0),('end',hi<1)] if flag]
    _require(all(name in excluded for name in clipped), error)
    segment = [[a + t*(b-a) for a,b in zip(*pair)] for t in (lo,hi)] if clipped else pair
    return segment, clipped


def _support(ref, projected, length):
    """Measure over the shared interval on the reference tangent, including vertical lines."""
    (x, y), (u, v) = ref
    tx, ty = (u-x)/length, (v-y)/length
    # Normal distance is affine on a non-degenerate tangent interval, so extrema
    # occur at its endpoints. Do not extrapolate beyond either measured segment.
    (s, a), (t, b) = sorted(((px-x)*tx + (py-y)*ty, (py-y)*tx - (px-x)*ty)
                            for px, py in projected)
    lo, hi = max(0., s), min(length, t)
    if hi-lo <= 1e-6:
        return 0., None
    return hi-lo, max(abs(a+(b-a)*(p-s)/(t-s)) for p in (lo, hi))


def _measure(ref, projected, directed, key, size, excluded):
    def angle(pair):
        (x, y), (u, v) = pair
        return degrees(atan2(v-y, u-x))

    lengths = [dist(*pair) for pair in (ref, projected)]
    _require(all(map(isfinite,lengths)) and min(lengths) > 1e-6, 'degenerate:' + key)
    period = 360 if directed else 180
    delta = (angle(projected)-angle(ref)+period/2) % period - period/2
    paired = projected
    if not directed and abs((angle(projected)-angle(ref)+180) % 360-180) > 90:
        paired = projected[::-1]
    distances = [dist(a, b) for a, b in zip(ref, paired)]
    position = max(distances)
    if not directed:  # Keep legacy minimax metric even for badly rotated lines.
        position = min(position, max(dist(a,b) for a,b in zip(ref, paired[::-1])))
    segment, clipped = _in_frame(paired, size, excluded, key)
    overlap, normal = _support(ref, segment, lengths[0])
    return {'projected_px': projected, 'reference_angle_deg': angle(ref),
            'clipped_ends': clipped, 'support_segment_px': segment,
            'projected_angle_deg': angle(projected), 'angle_error_deg': abs(delta),
            'overlap_px': overlap, 'coverage': overlap / lengths[0], 'normal_error_px': normal,
            'endpoint_errors_px': dict(zip(('start', 'end'), distances)),
            'position_error_px': position, 'length_error_px': abs(lengths[0]-lengths[1])}


def _visibility(anchor, key):
    mode = anchor.get('mode', 'full')
    _require(mode in ('full', 'visible'), 'mode:' + key)
    if mode == 'full':
        _require('visibility' not in anchor, 'unexpected_visibility:' + key)
        return [], None
    basis = anchor.get('visibility')
    _require(isinstance(basis, dict) and _text(basis.get('evidence')) and
             basis['evidence'].strip().casefold() not in {'unknown', 'none', 'n/a', 'unresolved', 'pending', '未知', '待定'},
             'visibility_evidence:' + key)
    ends, minimum = basis.get('ends'), basis.get('min_coverage')
    _require(isinstance(ends, list) and ends and all(e in ('start', 'end') for e in ends)
             and len(set(ends)) == len(ends) and _number(minimum) and .7 <= minimum <= 1,
             'visibility_range:' + key)
    return ends, minimum


def _assess(m, anchor, angle_limit, px_limit, errors, warnings, visibility):
    key = m['id']
    excluded, minimum = visibility
    mode = m['mode'] = anchor.get('mode', 'full')
    if m['confidence'] < .7 or (mode == 'visible' and 0 < m['overlap_px'] < 2):
        warnings.append(('low_confidence:' if m['confidence'] < .7 else 'short_support:') + key)
        m.update(status='REVIEW_REQUIRED', angle_status='REVIEW_REQUIRED', endpoint_status='REVIEW_REQUIRED')
        return
    failures = []
    m['angle_status'] = 'PASS'
    if m['angle_error_deg'] > angle_limit + 1e-8:
        m['angle_status'] = 'FAIL'
        failures.append('angle:' + key)
    m['endpoint_status'] = 'PASS'
    distance = m['position_error_px']
    if mode == 'visible':
        m['endpoint_status'] = 'PARTIAL' if len(excluded) == 1 else 'NOT_EVALUATED'
        distance = max((v for k,v in m['endpoint_errors_px'].items() if k not in excluded), default=0.)
        if m['coverage'] + 1e-10 < minimum:
            failures.append('coverage:' + key)
        if m['normal_error_px'] is not None and m['normal_error_px'] > px_limit + 1e-8:
            failures.append('normal:' + key)
    if distance > px_limit + 1e-8:
        m['endpoint_status'] = 'FAIL'
        failures.append('position:' + key)
    errors.extend(failures)
    m['status'] = 'FAIL' if failures else 'PASS'


_BAD_INPUT = (KeyError, ValueError, TypeError, OverflowError)


def _compare(data, errors, warnings, measurements, unmeasured):
    _require(isinstance(data, dict) and _text(data.get('reference_id')), 'reference_id')
    size = data['size']
    _require(isinstance(size, list) and len(size) == 2 and all(
        type(x) is int and 0 < x <= 2**31-1 for x in size), 'size')
    capture_data = data['capture']
    _require(isinstance(capture_data, dict) and _text(capture_data.get('camera'))
             and type(capture_data.get('frame')) is int, 'camera_frame')
    _require(capture_data['size'] == size, 'size_mismatch')
    matrix = _array(capture_data['world_to_clip'], 4, 4, 'world_to_clip')
    angle_limit, px_limit = data['angle_tolerance_deg'], data['position_tolerance_px']
    _require(_number(angle_limit) and 0 <= angle_limit < 90 and _number(px_limit)
             and 0 <= px_limit < max(size), 'tolerances')
    rejected = set()

    def reject(key, reason):
        errors.append('invalid_orientation:' + reason)
        if key is None or key not in rejected:
            unmeasured.append({'id': key, 'reason': reason})
            rejected.add(key)

    anchors = _index(data['anchors'], 'anchors', reject)
    segments = _index(capture_data['segments'], 'segments', reject)
    _require(anchors or errors, 'anchors')
    for extra in sorted(segments.keys() - anchors.keys() - rejected):
        reject(extra, 'segments_mismatch:' + extra)
    # Count reference and mesh identity before projection. An invalid capture may
    # not let the same fitted line masquerade as an independent holdout.
    counts, prepared, families = Counter(), {}, set()
    for key, anchor in anchors.items():
        try:
            obj, vertices = _binding(anchor)
            ref = _array(anchor['reference_px'], 2, 2, 'reference_px:' + key)
            _require(all(0 <= x <= size[0] and 0 <= y <= size[1] for x,y in ref), 'reference_bounds:' + key)
            identities = (frozenset(map(tuple, ref)), (obj, frozenset(vertices)))
            counts.update(identities)
            prepared[key] = obj, vertices, ref, identities
        except _BAD_INPUT as exc:
            reject(key, str(exc))
    for key, (obj, vertices, ref, identities) in prepared.items():
        if key in rejected:
            continue
        try:
            _require(all(counts[i] == 1 for i in identities), 'duplicate_line:' + key)
            _require(key in segments, 'segments_mismatch:' + key)
            segment = segments[key]
            _require('capture_error' not in segment, f"capture:{key}:{segment.get('capture_error')}")
            _require(_binding(segment) == (obj, vertices), 'binding:' + key)
            anchor = anchors[key]
            family, role, confidence = anchor['family'], anchor['role'], anchor['confidence']
            _require(_text(family) and role in ('fit','holdout') and type(anchor['directed']) is bool
                     and _number(confidence) and 0 <= confidence <= 1, 'anchor_metadata:' + key)
            world = _array(segment['world'], 2, 3, 'world:' + key)
            projected = [_project(matrix, p, *size, key) for p in world]
            visibility = _visibility(anchor, key)
            m = _measure(ref, projected, anchor['directed'], key, size, visibility[0])
            m.update(id=key, object=obj, family=family, role=role, confidence=confidence)
            _assess(m, anchor, angle_limit, px_limit, errors, warnings, visibility)
            measurements.append(m)
            if role == 'holdout' and m['status'] != 'REVIEW_REQUIRED':
                families.add(family)
        except _BAD_INPUT as exc:
            reject(key, str(exc))
    if len(families) < 2:
        warnings.append('insufficient_holdout_families')


def review(data: dict) -> dict:
    """Recompute projection from the frozen capture, never from caller-provided scores."""
    errors, warnings, measurements, unmeasured = [], [], [], []
    try:
        _compare(data, errors, warnings, measurements, unmeasured)
    except _BAD_INPUT as exc:
        errors.append('invalid_orientation:' + str(exc))
        diagnosis = 'inspect_input'
    else:
        failed = [m for m in measurements if m['status'] == 'FAIL' and m['role'] == 'holdout']
        diagnosis = 'inspect_evidence' if warnings or errors else 'within_tolerance'
        if len({m['family'] for m in failed}) >= 2 and len({m['object'] for m in failed}) >= 2:
            diagnosis = 'inspect_camera_or_layout'
        elif failed and not warnings and not unmeasured and len({m['object'] for m in failed}) == 1:
            diagnosis = 'inspect_object'
    return {'status': 'FAIL' if errors else 'REVIEW_REQUIRED' if warnings else 'PASS',
            'errors': sorted(errors), 'warnings': sorted(warnings), 'diagnosis': diagnosis,
            'measurements': measurements, 'unmeasured': unmeasured}


def capture(spec: dict) -> dict:
    """Return a new review input from the active Blender view layer. No scene writes."""
    import bpy

    context = bpy.context
    graph = context.evaluated_depsgraph_get()
    scene = context.scene
    render = scene.render
    _require(scene.camera is not None and scene.camera.type == 'CAMERA', 'active_camera')
    camera = scene.camera.evaluated_get(graph)
    _require(camera.data.type in ('PERSP', 'ORTHO') and not render.use_border
             and not render.use_multiview and render.pixel_aspect_x == render.pixel_aspect_y,
             'unsupported_projection')
    size = [x * render.resolution_percentage // 100 for x in (render.resolution_x, render.resolution_y)]
    _require(size == spec['size'] and min(size) > 0, 'size_mismatch')
    projection = camera.calc_matrix_camera(graph, x=size[0], y=size[1])
    world_to_clip = projection @ camera.matrix_world.normalized().inverted()
    segments = []
    cache = {}
    # review() checks invalid and duplicate IDs against the unchanged source list.
    anchors = _index(spec['anchors'], 'anchors', lambda *_: None)
    for key, anchor in anchors.items():
        try:
            name, pair = _binding(anchor)
            if name not in cache:
                obj = context.view_layer.objects.get(name)
                _require(obj is not None and obj.type == 'MESH' and obj.mode == 'OBJECT'
                         and not obj.hide_render and obj.visible_get(), 'unavailable_mesh:' + name)
                evaluated = obj.evaluated_get(graph)
                cache[name] = evaluated, {tuple(sorted(edge.vertices)) for edge in evaluated.data.edges}
            obj, edges = cache[name]
            _require(tuple(sorted(pair)) in edges, 'missing_evaluated_edge:' + key)
            world = [list(obj.matrix_world @ obj.data.vertices[i].co) for i in pair]
            segments.append({'id': key, 'object': name, 'vertices': list(pair), 'world': world})
        except _BAD_INPUT + (IndexError, ReferenceError, RuntimeError, AttributeError) as exc:
            segments.append({'id': key, 'capture_error': str(exc)})
    result = deepcopy(spec)
    result['capture'] = {'camera': camera.name, 'size': size, 'frame': scene.frame_current,
                         'world_to_clip': [list(row) for row in world_to_clip], 'segments': segments}
    return result
