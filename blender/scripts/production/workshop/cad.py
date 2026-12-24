"""Bounded, read-only boundary correspondences for parts.capture snapshots, not a CAD weld."""
from collections import defaultdict
from itertools import product
import math
from pathlib import Path
import runpy

import numpy as np


_signature = runpy.run_path(str(Path(__file__).with_name('parts.py')))['_signature']
_NEIGHBOURS = tuple(product((-1, 0, 1), repeat=3))
_TRIANGLES = 2_000_000
_EDGES = 200_000
_BUCKET = 64
_PROBES = 500_000
_MATCHES = 60_000
_CONTACTS = 12_000


def _limit(value, limit, label):
    if value > limit:
        raise ValueError(f'{label} budget exceeded; reduce scope or search distance')


def _boundaries(name, mesh, available):
    """Sort undirected edge IDs, preserving face orientation by the original index."""
    points, tri, faces, seeds = (mesh[k] for k in ('points', 'tri', 'faces', 'seeds'))
    n = len(tri)
    if n == 0 or len(faces) != n or not len(seeds) or not np.isfinite(points).all():
        raise ValueError('expected a nonempty finite parts.capture snapshot')
    flags = np.zeros(len(seeds), dtype=bool)
    stats = {'degenerate': 0, 'nonmanifold': 0, 'bad_winding': 0}
    # Validate in batches, including interior faces not used by boundary normals.
    keys = np.empty(3*n, dtype=np.uint64)
    for j in range(3):
        a, b = tri[:, j], tri[:, (j+1) % 3]
        block = keys[j*n:(j+1)*n]
        block[:] = np.minimum(a, b)
        block <<= 32
        block |= np.maximum(a, b).astype(np.uint64)
    for start in range(0, n, 65536):
        sl = slice(start, start+65536)
        a, b, c = points[tri[sl]].transpose(1, 0, 2)
        u, v = b-a, c-a
        magnitude = np.linalg.norm(np.cross(u, v), axis=1)
        bad = magnitude <= np.linalg.norm(u, axis=1)*np.linalg.norm(v, axis=1)*1e-12
        flags[seeds[faces[sl][bad]]] = True
        stats['degenerate'] += int(bad.sum())
    order = keys.argsort(kind='stable').astype(np.int32)
    keys = keys[order]
    starts = np.r_[np.int32(0), np.flatnonzero(keys[1:] != keys[:-1]).astype('i') + 1]
    del keys
    sizes = np.diff(starts, append=np.int32(3*n))
    stats['nonmanifold'] = int((sizes > 2).sum())
    if stats['nonmanifold']:
        involved = order[np.repeat(sizes > 2, sizes)] % n
        flags[seeds[faces[involved]]] = True
    # Two uses in the same direction are not evidence of a smooth interior seam.
    for start in range(0, len(starts), 65536):
        sl = slice(start, start+65536)
        pos = starts[sl][sizes[sl] == 2]
        a, b = order[pos], order[pos+1]
        flip = tri[a % n, a // n] == tri[b % n, b // n]
        flags[seeds[faces[a[flip] % n]]] = True
        stats['bad_winding'] += int(flip.sum())
    _limit(int((sizes == 1).sum()), available, 'boundary edge')
    idx = order[starts[sizes == 1]]
    del starts, sizes, order
    face, j = idx % n, idx // n
    vertices = np.column_stack((tri[face, j], tri[face, (j+1) % 3]))
    endpoints = points[vertices]
    normal = np.cross(endpoints[:, 1]-endpoints[:, 0], points[tri[face, (j+2) % 3]]-endpoints[:, 0])
    lengths = np.linalg.norm(normal, axis=1)
    normal /= np.where(lengths > 0, lengths, 1.)[:, None]
    island = seeds[faces[face]]
    record = dict(object=name, **stats) if any(stats.values()) else None
    return endpoints, normal, vertices, island, flags[island], record


def _pairs(edges, objects, islands, search):
    """Near endpoint pairs must have midpoints in the same or adjacent grid cells."""
    grid = defaultdict(list)
    cells = edges.mean(axis=1) / search
    if not np.isfinite(cells).all() or np.any(np.abs(cells) > 2**48):
        raise ValueError('search distance too small for world coordinates')
    # Two radii per cell leave room for rounding at the inclusive threshold.
    hits = []
    count = 0
    for i, (x, y, z) in enumerate(np.floor(cells*.5).astype(np.int64).tolist()):
        for dx, dy, dz in _NEIGHBOURS:
            near = grid.get((x+dx, y+dy, z+dz))
            if not near:
                continue
            count += len(near)
            _limit(count, _PROBES, 'neighbour probe')
            for k in near:
                if objects[i] != objects[k] or islands[i] != islands[k]:
                    hits.append((k, i))
        bucket = grid[(x, y, z)]
        bucket.append(i)
        _limit(len(bucket), _BUCKET, 'midpoint density')
    if not hits:
        return None
    first, second = np.asarray(hits, dtype=np.int32).T
    del hits, grid
    a, b = edges[first], edges[second]
    direct = np.linalg.norm(a-b, axis=2)
    reverse = np.linalg.norm(a-b[:, ::-1], axis=2)
    reversed_ok = reverse.max(axis=1) < direct.max(axis=1)
    gap = np.where(reversed_ok[:, None], reverse, direct)
    keep = gap.max(axis=1) <= search
    _limit(int(keep.sum()), _MATCHES, 'matched edge')
    return first[keep], second[keep], gap[keep], reversed_ok[keep]


def _contacts(pairs, edges, normals, objects, islands, vertices, invalid, tolerance, normal_deg):
    a, b, gaps, reversed_ok = pairs
    mates = np.bincount(np.concatenate((a, b)), minlength=len(edges))
    dots = np.einsum('ij,ij->i', normals[a], normals[b])
    angles = np.degrees(np.arccos(np.clip(dots, -1., 1.)))
    vectors = edges[:, 1]-edges[:, 0]
    lengths = np.linalg.norm(vectors, axis=1)
    rows = {}
    for i, (j, k) in enumerate(zip(a, b)):
        left = (objects[j], int(islands[j]))
        right = (objects[k], int(islands[k]))
        if right < left:
            left, right, j, k = right, left, k, j
        key = left, right
        if key not in rows:
            _limit(len(rows)+1, _CONTACTS, 'contact report')
            rows[key] = dict(a=list(left), b=list(right), matches=0, length=0., gap_min=math.inf,
                             gap_max=0., normal_max_deg=0., reasons=set(), links=set(), adjacent=False)
        row = rows[key]
        why = row['reasons']
        length = float(min(lengths[j], lengths[k]))
        gap = float(max(gaps[i]))
        angle = float(angles[i])
        row['matches'] += 1
        row['length'] += length
        row['gap_min'] = min(row['gap_min'], float(min(gaps[i])))
        row['gap_max'] = max(row['gap_max'], gap)
        row['normal_max_deg'] = max(row['normal_max_deg'], angle)
        if left[0] != right[0]:
            why.add('cross_object')
        if invalid[j] or invalid[k]:
            why.add('invalid_island')
        if mates[j] > 1 or mates[k] > 1:
            why.add('ambiguous')
        if gap > tolerance:
            why.add('gap')
        if angle > normal_deg:
            why.add('normal_break')
        if length <= 20*tolerance:
            why.add('scale_conflict')
        if not reversed_ok[i]:
            why.add('same_direction')
        for pair in zip(vertices[j], vertices[k, ::-1] if reversed_ok[i] else vertices[k]):
            if pair in row['links']:
                row['adjacent'] = True
            row['links'].add(pair)
    result = []
    for key in sorted(rows):
        row = rows[key]
        if not row.pop('adjacent'):
            row['reasons'].add('short_chain')
        row.pop('links')
        row['reasons'] = sorted(row['reasons'])
        row['status'] = 'review' if row['reasons'] else 'candidate'
        result.append(row)
    return result


def _groups(contacts):
    neighbours = defaultdict(set)
    unresolved = set()
    for row in contacts:
        a, b = tuple(row['a']), tuple(row['b'])
        if row['reasons']:
            unresolved.update((a, b))
        else:
            neighbours[a].add(b)
            neighbours[b].add(a)
    groups, visited = [], set()
    for first in sorted(neighbours):
        if first in visited:
            continue
        work, component = [first], set()
        while work:
            node = work.pop()
            if node not in component:
                component.add(node)
                work.extend(neighbours[node] - component)
        visited.update(component)
        if component.isdisjoint(unresolved):
            groups.append([list(item) for item in sorted(component)])
    return groups


def analyze(scene, *, tolerance, search, normal_deg=12.0):
    """World-unit thresholds. Only a proposal; neither approval, welding nor writes."""
    if (not scene or not all(type(x) in (int, float) and math.isfinite(x)
                             for x in (tolerance, search, normal_deg))
            or not 0 < tolerance <= search or not 0 <= normal_deg < 90):
        raise ValueError('need a snapshot, 0 < tolerance <= search and 0 <= normal_deg < 90')
    _limit(sum(len(mesh['tri']) for mesh in scene.values()), _TRIANGLES, 'triangle')
    blocks, issues, objects = [], [], []
    for name, mesh in scene.items():
        block = _boundaries(name, mesh, _EDGES-len(objects))
        if block[-1]:
            issues.append(block[-1])
        blocks.append(block[:-1])
        objects.extend([name] * len(block[0]))
    edges, normals, vertices, islands, invalid = (np.concatenate(items) for items in zip(*blocks))
    del blocks
    pairs = _pairs(edges, objects, islands, search)
    contacts = [] if pairs is None else _contacts(pairs, edges, normals, objects, islands, vertices,
                                                  invalid, tolerance, normal_deg)
    return dict(geometry_sha256=_signature(scene), scope='open_boundary_hypotheses_only',
                production_action='none', tolerance=tolerance, search=search, normal_deg=normal_deg,
                boundary_edges=len(edges), contacts=contacts, groups=_groups(contacts), issues=issues)
