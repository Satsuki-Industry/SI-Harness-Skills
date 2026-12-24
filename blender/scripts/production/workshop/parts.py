"""Read explicit base meshes and draw orthographic ID boards; no bpy startup or writes."""
import base64
import colorsys
import hashlib
from html import escape
import struct
import zlib

import numpy as np


def _read(rows, field, width=1, dtype=np.int32):
    values = np.empty(len(rows) * width, dtype=dtype)
    rows.foreach_get(field, values)
    return values if width == 1 else values.reshape(-1, width)


def _name(s):
    if not isinstance(s, str) or not s.strip() or not s.isprintable() or len(s) > 256:
        raise ValueError('need a printable, nonempty, bounded ID')
    return s


def _islands(n, triangles, faces, count):
    # Union through shared vertex IDs only. Never weld by location or infer a physical part.
    parent = np.arange(n, dtype=np.int32)
    for _ in range(64):
        changed = False
        for j in (1, 2):
            a, b = parent[triangles[:, 0]], parent[triangles[:, j]]
            active = a != b
            if active.any():
                changed = True
                u, v = a[active], b[active]
                np.minimum.at(parent, np.maximum(u, v), np.minimum(u, v))
        parent = parent[parent]
        if not changed:
            break
    else:
        raise ValueError('island budget exceeded; inspect smaller logical subsets')
    roots = np.full(count, -1, dtype=np.int32)
    roots[faces] = parent[triangles[:, 0]]
    if roots.min() < 0:
        raise ValueError('polygon without tessellation')
    seed = np.full(n, count, dtype=np.int32)
    np.minimum.at(seed, roots, np.arange(count, dtype=np.int32))
    return seed[roots]


def capture(objects):
    """On Blender's main thread, with explicit Object-mode mesh objects only."""
    result = {}
    total = 0
    for obj in objects:
        name = _name(obj.name_full)
        if obj.type != 'MESH' or obj.mode != 'OBJECT' or name in result or len(result) >= 256:
            raise ValueError('expected 1..256 distinct Object-mode meshes')
        mesh = obj.data
        total += len(mesh.vertices) + len(mesh.loop_triangles)
        if total > 10000000 or not len(mesh.polygons):
            raise ValueError('empty mesh or geometry budget exceeded; split the review')
        raw = _read(mesh.vertices, 'co', 3, np.float32)
        matrix = np.asarray(obj.matrix_world, dtype=np.float64)
        points = raw @ matrix[:3, :3].T + matrix[:3, 3]
        tri = _read(mesh.loop_triangles, 'vertices', 3)
        faces = _read(mesh.loop_triangles, 'polygon_index')
        slots = _read(mesh.polygons, 'material_index')
        if (not np.isfinite(points).all() or not len(tri) or tri.min() < 0 or tri.max() >= len(points)
                or faces.min() < 0 or faces.max() >= len(slots)):
            raise ValueError('invalid coordinates or tessellation')
        materials = [_name(slot.material.name_full) if slot.material else None for slot in obj.material_slots]
        result[name] = dict(points=points, tri=tri, faces=faces, slots=slots, materials=materials,
                            seeds=_islands(len(points), tri, faces, len(slots)))
    if not result:
        raise ValueError('no objects')
    return dict(sorted(result.items()))


def _signature(scene):
    digest = hashlib.sha256()
    for name, mesh in scene.items():
        digest.update(name.encode('utf8') + b'\0')
        for key in ('points', 'tri', 'faces', 'seeds'):
            values = mesh[key]
            digest.update(struct.pack('>Q', values.nbytes))
            digest.update(memoryview(values).cast('B'))
    return digest.hexdigest()


def candidates(scene, limit=32):
    """Largest surface islands, each keyed by its smallest polygon index."""
    if type(limit) is not int or not 1 <= limit <= 256:
        raise ValueError('limit must be 1..256')
    rows = {}
    for name, mesh in scene.items():
        counts = np.bincount(mesh['seeds'])
        ids = np.flatnonzero(counts)
        chosen = ids[np.argsort(-counts[ids], kind='stable')[:limit]]
        samples = [dict(seed=int(i), faces=int(counts[i])) for i in chosen]
        rows[name] = dict(faces=len(mesh['slots']), island_count=len(ids), islands=samples,
                          truncated=len(ids) > limit)
    return dict(geometry_sha256=_signature(scene), objects=rows)


def _selection(spec, seeds):
    if not isinstance(spec, dict) or set(spec) not in ({'faces'}, {'islands'}):
        raise ValueError('select faces or islands')
    key, values = next(iter(spec.items()))
    if (not isinstance(values, list) or not values or len(values) > len(seeds)
            or any(type(i) is not int or not 0 <= i < len(seeds) for i in values)):
        raise ValueError('invalid face index')
    flags = np.zeros(len(seeds), dtype=bool)
    flags[values] = True
    if flags.sum() != len(values):
        raise ValueError('duplicate index')
    if key == 'faces':
        return flags
    if not np.array_equal(seeds[values], values):
        raise ValueError('expected minimum polygon index of each island')
    return flags[seeds]


def _raster(points, mesh, offset, depth, owner, budget):
    # Tiled by candidate pixel count, not a Python loop over millions of CAD triangles.
    size = depth.shape[0]
    for start in range(0, len(mesh['tri']), 65536):
        verts = points[mesh['tri'][start:start + 65536]]
        lo = np.ceil(verts[:, :, :2].min(axis=1)).astype(int)
        hi = np.floor(verts[:, :, :2].max(axis=1)).astype(int)
        dims = np.maximum(0, hi - lo + 1)
        stops = (dims[:, 0] * dims[:, 1]).cumsum(dtype=np.int64)
        budget -= int(stops[-1])
        if budget < 0:
            raise ValueError('projection budget exceeded; reduce size or scope')
        offset_depth = depth.ravel()
        for first in range(0, int(stops[-1]), 131072):
            pos = np.arange(first, min(first + 131072, stops[-1]))
            k = np.searchsorted(stops, pos, side='right')
            width = dims[k, 0]
            local = pos - stops[k] + width * dims[k, 1]
            x = lo[k, 0] + local % width
            y = lo[k, 1] + local // width
            a, b, c = verts[k].transpose(1, 2, 0)
            u, v = b - a, c - a
            det = u[0] * v[1] - u[1] * v[0]
            valid = np.abs(det) > 1e-12
            det[~valid] = 1
            dx, dy = x - a[0], y - a[1]
            s = (dx * v[1] - dy * v[0]) / det
            t = (dy * u[0] - dx * u[1]) / det
            valid &= (s >= -1e-9) & (t >= -1e-9) & (s + t <= 1 + 1e-9)
            pix = (x + y * size)[valid]
            z = (a[2] + s * u[2] + t * v[2])[valid]
            np.maximum.at(offset_depth, pix, z)
            visible = z == offset_depth[pix]
            owner[pix[visible]] = offset + mesh['faces'][start + k[valid][visible]]
    return budget


def _projection(scene, view, size):
    if view not in ('+X', '-X', '+Y', '-Y', '+Z', '-Z') or type(size) is not int or not 32 <= size <= 1536:
        raise ValueError('expected signed axis and size 32..1536')
    normal = np.eye(3)['XYZ'.index(view[1])] * (1 if view[0] == '+' else -1)
    up = np.eye(3)[1 if view[1] == 'Z' else 2]
    basis = np.array([np.cross(up, normal), -up, normal]).T
    low = np.min([m['points'].min(axis=0) for m in scene.values()], axis=0)
    high = np.max([m['points'].max(axis=0) for m in scene.values()], axis=0)
    extent = ((high - low) @ np.abs(basis))[:2].max()
    if extent <= 0:
        raise ValueError('zero projected extent')
    depth = np.full((size, size), -np.inf)
    owner = np.zeros(size * size, dtype=np.int32)
    offset = 1
    budget = 40000000
    for mesh in scene.values():
        points = (mesh['points'] - (low + high) / 2) @ basis
        points[:, :2] = points[:, :2] * ((size - 4) / extent) + (size - 1) / 2
        budget = _raster(points, mesh, offset, depth, owner, budget)
        offset += len(mesh['slots'])
    return owner.reshape(size, size)


def _png(pixels):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    header = struct.pack('>IIBBBBB', pixels.shape[1], pixels.shape[0], 8, 2, 0, 0, 0)
    raw = b''.join(b'\0' + row.tobytes() for row in pixels)
    data = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
    return base64.b64encode(data).decode('ascii')


def _board(title, labels, special, ids, owner, signature):
    names = ['background', *special, *labels]
    palette = [(243, 245, 248), (251, 56, 88), (255, 190, 8)][:1 + len(special)]
    hue = .55 if len(special) == 2 else .34
    palette.extend(tuple(int(255 * c) for c in colorsys.hsv_to_rgb((i * .618 + hue) % 1, .68, .88))
                   for i in range(len(labels)))
    values = np.concatenate([np.array([0]), *ids])[owner]
    pixels = np.bincount(values.ravel(), minlength=len(names))
    png = _png(np.array(palette, dtype=np.uint8)[values])
    side = max(320, len(owner))
    height = max(side + 66, len(names) * 22 + 62)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{side + 490}" height="{height}" font-family="sans-serif">',
           '<rect width="100%" height="100%" fill="white"/>',
           f'<text x="12" y="24">{title} / {signature[:16]}</text>',
           f'<image x="12" y="40" width="{side}" height="{side}" href="data:image/png;base64,{png}"/>']
    mapping = {}
    for i, name in enumerate(names[1:], 1):
        color = '#%02x%02x%02x' % palette[i]
        y = i * 22 + 40
        svg.append(f'<rect x="{side+30}" y="{y-14}" width="15" height="15" fill="{color}"/>')
        short = name if len(name) <= 26 else name[:25] + '…'
        svg.append(f'<text x="{side+54}" y="{y}" font-size="13"><title>{escape(name)}</title>{i}: {escape(short)} ({pixels[i]} px)</text>')
        if i > len(special):
            mapping[name] = dict(id=i, color=color, pixels=int(pixels[i]))
    return mapping, ''.join(svg) + '</svg>'


def review(scene, groups, geometry_sha256, view='+Z', size=512):
    """Return (report, logical-part SVG, actual-material SVG), no filesystem IO."""
    if _signature(scene) != geometry_sha256:
        raise ValueError('geometry changed; rebuild the face map')
    if not isinstance(groups, dict) or len(groups) > 128:
        raise ValueError('expected at most 128 groups; review in batches')
    for label, group in groups.items():
        _name(label)
        if not isinstance(group, dict) or not group or not group.keys() <= scene.keys():
            raise ValueError('missing or unknown mesh')
    labels = sorted(groups)
    materials = sorted({m for mesh in scene.values() for m in mesh['materials'] if m})
    if len(materials) > 128:
        raise ValueError('material legend budget exceeded; review in batches')
    parts, mats = [], []
    report = dict(ok=True, scope='base_mesh_map_only', geometry_sha256=geometry_sha256, view=view, size=size, objects={})
    for name, mesh in scene.items():
        slots = mesh['slots']
        ids = np.ones(len(slots), dtype=np.uint8)
        for index, label in enumerate(labels, 3):
            if name in groups[label]:
                hit = _selection(groups[label][name], mesh['seeds'])
                ids[hit] = np.where(ids[hit] == 1, index, 2)
        parts.append(ids)
        table = np.array([materials.index(v) + 2 if v else 1 for v in mesh['materials']] + [1], dtype=np.uint8)
        bound = table[np.where((slots >= 0) & (slots < len(table)-1), slots, -1)]
        mats.append(bound)
        issues = report['objects'][name] = {}
        for tag, mask in [('unassigned', ids == 1), ('overlap', ids == 2), ('unbound', bound == 1)]:
            faces = np.flatnonzero(mask)
            issues[tag] = dict(count=len(faces), sample=faces[:32].tolist())
            if len(faces):
                report['ok'] = False
    owner = _projection(scene, view, size)
    if not owner.any():
        raise ValueError('no visible samples; change axis, resolution or scope')
    report['parts'], part_svg = _board('PARTS ' + view, labels, ['UNASSIGNED', 'OVERLAP'], parts, owner, geometry_sha256)
    report['materials'], mat_svg = _board('MATERIALS ' + view, materials, ['UNBOUND'], mats, owner, geometry_sha256)
    return report, part_svg, mat_svg
