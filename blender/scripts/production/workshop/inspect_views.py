"""Evaluate explicit mesh objects; return read-only material discrepancy reports and SVG views."""
import hashlib
from html import escape
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np


_parts = runpy.run_path(str(Path(__file__).with_name('parts.py')))
AXES = ('+Z', '-Z', '+X', '-X', '+Y', '-Y')
PALETTE = {
    'BACKGROUND': (246, 248, 250), 'CONTEXT': (177, 189, 202), 'MATCH': (41, 153, 134),
    'MISSING': (217, 49, 73), 'SPILL': (244, 144, 18), 'WRONG': (161, 69, 190),
    'UNBOUND': (255, 218, 43), 'UNPLANNED': (45, 96, 194),
}


class Evaluated(dict):
    """Like parts.capture's scene but bound to a depsgraph context, not a base index map."""

    @property
    def geometry_sha256(self):
        data = ['evaluated-v1', self.context, _parts['_signature'](self)]
        return hashlib.sha256(json.dumps(data, allow_nan=False).encode()).hexdigest()


def capture(objects, depsgraph):
    """Call on Blender's main thread after updating the configured depsgraph. No selection lookup."""
    sc = depsgraph.scene_eval
    result = Evaluated()
    result.context = (sc.name_full, depsgraph.view_layer.name, depsgraph.mode,
                      sc.frame_current, sc.frame_subframe)
    total = 0
    for obj in objects:
        if obj.type != 'MESH' or obj.mode != 'OBJECT' or getattr(obj, 'is_evaluated', False):
            raise ValueError('explicit original Object-mode mesh required')
        name = obj.name_full
        if name in result or len(result) >= 256:
            raise ValueError('duplicate mesh or object budget exceeded')
        evaluated = obj.evaluated_get(depsgraph)
        if not evaluated.is_evaluated:
            raise ValueError('object missing from dependency graph')
        mesh = evaluated.to_mesh()
        try:
            if mesh is None:
                raise ValueError('evaluation did not produce a mesh')
            total += len(mesh.vertices) + len(mesh.loop_triangles)
            if total > 10_000_000:
                raise ValueError('split evaluated review into smaller scopes')
            snapshot = SimpleNamespace(name_full=name, type='MESH', mode='OBJECT', data=mesh,
                                       material_slots=evaluated.material_slots,
                                       matrix_world=evaluated.matrix_world)
            result.update(_parts['capture']([snapshot]))
        finally:
            evaluated.to_mesh_clear()
    if not result:
        raise ValueError('empty review scope')
    ordered = Evaluated(sorted(result.items()))
    ordered.context = result.context
    return ordered


def _summary(mask):
    ids = np.flatnonzero(mask)
    return dict(count=int(ids.size), sample=ids[:32].tolist())


def _classify(mesh, expected, ids, target):
    slots = mesh['slots']
    table = np.array([ids.get(m, 0) for m in mesh['materials']] + [0], dtype=np.int32)
    actual = table[np.where((slots >= 0) & (slots < len(table) - 1), slots, -1)]
    wanted = np.zeros(len(slots), dtype=np.int32)
    if not isinstance(expected, dict) or not expected:
        raise ValueError('each object needs an independent face plan')
    for material, faces in expected.items():
        if (not isinstance(faces, list) or not faces or len(faces) > len(slots)
                or any(type(f) is not int or not 0 <= f < len(slots) for f in faces)):
            raise ValueError('expected valid nonempty evaluated face list')
        if len(set(faces)) != len(faces) or wanted[faces].any():
            raise ValueError('duplicate or conflicting approval')
        wanted[faces] = ids[material]
    unplanned, unbound = wanted == 0, actual == 0
    wrong = (wanted != actual) & ~unplanned & ~unbound
    scope = wanted == ids[target] if target else ~unplanned
    own = actual == ids[target] if target else ~unbound
    missing = scope & (actual != wanted)
    spill = own & (actual != wanted) & ~unplanned
    # Legend is mutually exclusive. Counts retain overlapping facts, e.g. a missing empty slot.
    labels = np.select([unbound, unplanned, missing & spill, missing, spill, wrong, scope],
                       [6, 7, 5, 3, 4, 5, 2], default=1).astype(np.uint8)
    masks = dict(unbound=unbound, unplanned=unplanned, wrong=wrong, missing=missing, spill=spill)
    return labels, {key: _summary(value) for key, value in masks.items()}


def _board(view, owner, labels, signature, target):
    values = labels[owner]
    totals = np.bincount(values.ravel(), minlength=len(PALETTE))
    counts = dict(zip(PALETTE, totals.tolist()))
    pixels = np.asarray(list(PALETTE.values()), dtype=np.uint8)[values]
    png = _parts['_png'](pixels)
    side = max(len(owner), 280)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{side+310}" height="{side+58}" font-family="sans-serif">',
           '<rect width="100%" height="100%" fill="white"/>',
           f'<text x="12" y="24">EVALUATED {view} / {signature[:16]}</text>',
           f'<image x="12" y="40" width="{side}" height="{side}" href="data:image/png;base64,{png}"/>']
    for i, (label, color) in enumerate(PALETTE.items()):
        top = 42 + i * 28
        hue = '#%02x%02x%02x' % color
        svg.extend([f'<rect x="{side+32}" y="{top}" width="17" height="17" fill="{hue}"/>',
                    f'<text x="{side+57}" y="{top+14}" font-size="14">{label} ({counts[label]} px)</text>'])
    focus = target if target is not None else 'ALL'
    svg.append(f'<text x="{side+32}" y="286" font-size="12"><title>{escape(focus)}</title>'
               f'Target: {escape(focus[:22])}{"…" if len(focus) > 22 else ""}</text>')
    return counts, ''.join(svg) + '</svg>\n'


def review(scene, approved, geometry_sha256, views=AXES, size=512, *, target=None):
    """Compare full assignments; target affects highlighting only. No approval or write action."""
    if not isinstance(scene, Evaluated) or not scene or scene.geometry_sha256 != geometry_sha256:
        raise ValueError('evaluated geometry or context changed: rebuild and independently re-approve')
    if (not isinstance(views, (tuple, list)) or not 1 <= len(views) <= 6
            or any(v not in AXES for v in views) or len(set(views)) != len(views)):
        raise ValueError('use distinct signed orthographic axes')
    if not isinstance(approved, dict) or approved.keys() != scene.keys():
        raise ValueError('expected approved entries for exactly the selected meshes')
    expected = {_parts['_name'](key) for row in approved.values() if isinstance(row, dict) for key in row}
    if target is not None and _parts['_name'](target) not in expected:
        raise ValueError('target must be a planned material name')
    actual = {m for mesh in scene.values() for m in mesh['materials'] if m}
    ids = {name: index for index, name in enumerate(sorted(expected | actual), 1)}
    report = dict(ok=True, production_action='none', scope='evaluated_assignment_only', context=scene.context,
                  geometry_sha256=geometry_sha256, size=size, target=target, objects={}, views={})
    layers = [np.zeros(1, dtype=np.uint8)]
    for name, mesh in scene.items():
        labels, issues = _classify(mesh, approved[name], ids, target)
        layers.append(labels)
        report['objects'][name] = issues
        if any(row['count'] for row in issues.values()):
            report['ok'] = False
    labels = np.concatenate(layers)
    seen = np.zeros(len(labels), dtype=bool)
    boards = {}
    for view in views:
        owner = _parts['_projection'](scene, view, size)
        seen[owner] = True
        counts, boards[view] = _board(view, owner, labels, geometry_sha256, target)
        report['views'][view] = counts
    report['coverage_complete'] = bool(seen[1:].all())
    offset = 1
    for name, mesh in scene.items():
        stop = offset + len(mesh['slots'])
        blind = ~seen[offset:stop]
        report['objects'][name]['blind'] = _summary(blind)
        report['objects'][name]['blind_errors'] = _summary(blind & (labels[offset:stop] > 2))
        offset = stop
    return report, boards
