"""Group compatible world-space changes along stable parent links. Never edit a scene."""
from collections import defaultdict, deque
from math import isfinite


# Absolute comparison of the affine delta coefficients, not a threshold on motion.
EPSILON = 1e-6


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _inverse_basis(matrix, label):
    """Invert only the linear part; reject ill-conditioned bases, not tiny uniform scales."""
    _require(isinstance(matrix, list) and len(matrix) == 16 and
             all(type(x) in (int, float) and isfinite(x) for x in matrix)
             and matrix[12:] == [0, 0, 0, 1], 'invalid_affine:' + label)
    basis = [matrix[i:i+3] for i in (0, 4, 8)]
    scale = max(abs(x) for row in basis for x in row)
    _require(scale > 0, 'singular:' + label)
    rows = [[x/scale for x in row] + [int(i == j) for j in range(3)]
            for i, row in enumerate(basis)]
    for i in range(3):
        pivot = max(range(i, 3), key=lambda j: abs(rows[j][i]))
        rows[i], rows[pivot] = rows[pivot], rows[i]
        factor = rows[i][i]
        _require(abs(factor) > 1e-10, 'singular:' + label)
        rows[i] = [x/factor for x in rows[i]]
        for j in range(3):
            if j != i:
                rows[j] = [x - rows[j][i]*y for x, y in zip(rows[j], rows[i])]
    inverse = [[x/scale for x in row[3:]] for row in rows]
    _require(all(isfinite(x) for row in inverse for x in row), 'invalid_inverse:' + label)
    return inverse


def _delta(a, b, inverse):
    # D = world_after @ world_before^-1; D.translation = t_after - D.linear @ t_before.
    result = []
    for start in (0, 4, 8):
        linear = [sum(b[start+j]*inverse[j][col] for j in range(3)) for col in range(3)]
        result.extend(linear)
        result.append(b[start+3] - sum(linear[j]*a[4*j+3] for j in range(3)))
    _require(all(map(isfinite, result)), 'invalid_delta')
    return result + [0, 0, 0, 1]


def _snapshot(data, side):
    rows = data[side]
    _require(isinstance(rows, list) and rows, 'empty_snapshot:' + side)
    items, inverse, children = {}, {}, defaultdict(list)
    for row in rows:
        _require(isinstance(row, dict), 'invalid_record:' + side)
        key = row['id']
        _require(isinstance(key, str) and key.strip() and key not in items, 'invalid_or_duplicate_id:' + side)
        parent = row['parent']
        label = side + ':' + key
        _require(parent is None or (isinstance(parent, str) and parent.strip()), 'invalid_parent:' + label)
        _require(not row.get('unresolved'), 'unresolved:' + label)
        items[key] = row
        inverse[key] = _inverse_basis(row['transform'], label)
    for key in sorted(items):
        parent = items[key]['parent']
        _require(parent is None or parent in items, 'missing_parent:' + side + ':' + key)
        children[parent].append(key)
    queue, order = deque(children[None]), []
    while queue:
        key = queue.popleft()
        order.append(key)
        queue.extend(children.get(key, ()))
    _require(len(order) == len(items), 'parent_cycle:' + side)
    return items, inverse, order


def _difference(left, right):
    return max(abs(a-b) for a, b in zip(left, right))


def _residual(delta, before, after):
    # Small basis differences can move a distant child significantly. Also compare the
    # actual transform predicted by applying a candidate's delta to the child's old pose.
    predicted = [sum(delta[i+k]*before[4*k+j] for k in range(4))
                 for i in (0, 4, 8) for j in range(4)]
    _require(all(map(isfinite, predicted)), 'invalid_prediction')
    return _difference(predicted, after[:12])


def _review(data):
    before, inverses, _ = _snapshot(data, 'before')
    after, _, order = _snapshot(data, 'after')
    added, removed = sorted(after.keys() - before.keys()), sorted(before.keys() - after.keys())
    groups, details, motions = {}, {}, {}
    reparented, compensated, other = [], [], []
    for key in order:
        if key not in before:
            continue
        a, b = before[key], after[key]
        parent = b['parent']
        moved = a['transform'] != b['transform']
        new_link = a['parent'] != parent
        if new_link:
            reparented.append(key)
        fields = sorted(f for f in (a.keys() | b.keys()) - {'id', 'parent', 'transform'}
                        if f not in a or f not in b or a[f] != b[f])
        if fields:
            other.append(key)
        if not moved and not new_link and parent in motions:
            compensated.append(key)  # unchanged world pose despite parent motion
        elif not (moved or new_link or fields):
            continue
        detail = details[key] = dict(parent_before=a['parent'], parent_after=parent,
                                     world_changed=moved, other_fields=fields)
        if not moved:
            continue
        delta = motions[key] = _delta(a['transform'], b['transform'], inverses[key])
        root = key
        reason = 'reparented' if new_link else 'motion_start'
        if not new_link and parent in motions:
            candidate = details[parent]['root']
            # Require agreement with both the direct parent and the original root, not just neighbors.
            if all(_difference(delta, motions[k]) <= EPSILON and
                   _residual(motions[k], a['transform'], b['transform']) <= EPSILON
                   for k in (parent, candidate)):
                root = candidate
            else:
                reason = 'distinct_delta'
        detail.update(root=root, delta=delta, root_error=_difference(delta, motions[root]),
                      pose_error=_residual(motions[root], a['transform'], b['transform']))
        _require(detail['pose_error'] <= EPSILON, 'unstable_motion:' + key)
        if root == key:
            groups[root] = dict(root=key, reason=reason, delta=delta, members=[], count=0)
        groups[root]['members'].append(key)
        groups[root]['count'] += 1
    warnings = [name for name, ids in [('world_motion', motions), ('membership_changed', added or removed),
                                       ('reparented', reparented), ('compensated', compensated),
                                       ('other_fields_changed', other)] if ids]
    return dict(status='REVIEW_REQUIRED' if warnings else 'PASS', errors=[], warnings=warnings,
                groups=list(groups.values()), group_count=len(groups), changed_objects=sorted(motions),
                changed_count=len(motions), details=details, other_changes=sorted(other),
                added=added, removed=removed, reparented=sorted(reparented), compensated=sorted(compensated))


def review(data: dict) -> dict:
    """Summarize two complete inventories. Matching deltas do not establish causal ownership."""
    try:
        return _review(data)
    except (KeyError, ArithmeticError, TypeError, ValueError) as exc:
        return dict(status='FAIL', errors=['invalid_motion_roots:' + str(exc)], warnings=[],
                    groups=[], group_count=0, changed_objects=[], changed_count=0, details={},
                    other_changes=[], added=[], removed=[], reparented=[], compensated=[])
