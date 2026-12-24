"""Explicit Object-mode mesh inventory. No bpy import, scene scan, edits or automatic merging."""
from collections import Counter, defaultdict
from hashlib import sha256
from math import isfinite


def _identity(item):
    # Multiple RNA wrappers may refer to one Blender datablock. Never group by label.
    return item.as_pointer() if hasattr(item, 'as_pointer') else id(item)


def _name(item):
    return getattr(item, 'name_full', item.name)


def _socket(item):
    return getattr(item, 'identifier', '') or item.name


def _base(node, incoming):
    """A partial control match is a review prompt, not equivalent physical response."""
    controls = {'Base Color', 'Roughness', 'Metallic', 'IOR'}
    sockets = {_socket(s): s for s in node.inputs if _socket(s) in controls}
    if not {'Base Color', 'Roughness'} <= sockets.keys():
        return None
    if any(_socket(edge.to_socket) in controls for edge in incoming):
        return None
    entries = []
    for key, socket in sorted(sockets.items()):
        values = tuple(socket.default_value) if key == 'Base Color' else (socket.default_value,)
        if not all(isfinite(v) for v in values):
            return None
        entries.append((key, values))
    return tuple(entries)


def _surface(material, mid, groups, issues):
    tree = material.node_tree
    outputs = [node for node in tree.nodes if node.type == 'OUTPUT_MATERIAL' and node.is_active_output] if tree else []
    if len(outputs) != 1:
        return None, None
    incoming = defaultdict(list)
    for edge in tree.links:
        if getattr(edge, 'is_valid', True) and not getattr(edge, 'is_muted', False):
            incoming[_identity(edge.to_node)].append(edge)
    links = [edge for edge in incoming[_identity(outputs[0])] if _socket(edge.to_socket) == 'Surface']
    if len(links) != 1:
        return None, None

    visited, bases = {}, []

    def visit(node, depth):
        key = _identity(node)
        if depth > 128 or getattr(node, 'mute', False):
            raise ValueError('unresolved route')
        if key in visited:
            if visited[key] is None:
                raise ValueError('cycle')
            return visited[key]
        visited[key] = None
        edges = incoming[key]
        attrs = [node.type, getattr(node, 'bl_idname', '')]
        for prop in ('operation', 'blend_type', 'data_type', 'distribution'):
            attrs.append(getattr(node, prop, None))
        if node.type == 'GROUP':
            group = node.node_tree
            if group is None:
                raise ValueError('missing group')
            record = groups.setdefault(_identity(group), dict(id=f'G{len(groups)+1}', name=_name(group),
                                                              users=group.users, used_by=[]))
            if mid not in record['used_by']:
                record['used_by'].append(mid)
            attrs.append(record['id'])
        elif node.type == 'BSDF_PRINCIPLED':
            bases.append(_base(node, edges))
            for edge in edges:
                if _socket(edge.to_socket) == 'Alpha':
                    issues.append(dict(code='surface_alpha_link', material=mid, node=node.name,
                                       source=edge.from_node.name, output=_socket(edge.from_socket)))
        elif node.type == 'BSDF_TRANSPARENT':
            issues.append(dict(code='transparent_branch', material=mid, node=node.name))
        inputs = sorted((_socket(e.to_socket), _socket(e.from_socket), visit(e.from_node, depth+1))
                        for e in edges)
        visited[key] = sha256(repr((attrs, inputs)).encode()).hexdigest()
        return visited[key]

    try:
        edge = links[0]
        root = (getattr(outputs[0], 'target', 'ALL'), _socket(edge.from_socket), visit(edge.from_node, 0))
    except ValueError:
        return None, None
    # Reused subgraphs and duplicated subgraphs may produce the same root digest.
    return (root, len(visited)), bases[0] if len(bases) == 1 else None


def inventory(objects):
    """Return JSON-safe evidence for the supplied base meshes only. Never an acceptance verdict."""
    materials, groups, sources = {}, {}, {}
    rows, issues, seen = [], [], set()
    for obj in objects:
        if obj.type != 'MESH' or obj.mode != 'OBJECT':
            raise ValueError('expected explicit Object-mode meshes')
        name = _name(obj)
        if name in seen:
            raise ValueError('ambiguous or duplicate object')
        seen.add(name)
        mesh = obj.data
        counts = Counter(face.material_index for face in mesh.polygons)
        slots, first = [], {}
        rows.append(dict(object=name, mesh=_name(mesh), mesh_users=mesh.users,
                         faces=sum(counts.values()), slots=slots))
        if mesh.users > 1:
            issues.append(dict(code='shared_mesh', object=name))
        if not counts:
            issues.append(dict(code='no_faces', object=name))
        for index, slot in enumerate(obj.material_slots):
            count = counts.get(index, 0)
            row = dict(index=index, link=slot.link, faces=count, material=None)
            slots.append(row)
            if not count:
                issues.append(dict(code='unused_slot', object=name, slot=index))
            mat = slot.material
            if mat is None:
                issues.append(dict(code='empty_slot', object=name, slot=index))
                continue
            key = _identity(mat)
            if key not in materials:
                sources[key] = mat
                materials[key] = dict(id=f'M{len(materials)+1}', name=_name(mat), users=mat.users,
                                      faces=0, bound_to=[], used_by=[])
            item = materials[key]
            row['material'] = item['id']
            if key in first:
                issues.append(dict(code='duplicate_slot', object=name, slot=index, first=first[key]))
            else:
                first[key] = index
                item['bound_to'].append(name)
            if count:
                item['faces'] += count
                if name not in item['used_by']:
                    item['used_by'].append(name)
        for index, count in counts.items():
            if not 0 <= index < len(slots) or slots[index]['material'] is None:
                issues.append(dict(code='unbound_faces', object=name, slot=index, faces=count))
    if not rows:
        raise ValueError('no objects supplied')
    structures, bases = defaultdict(list), defaultdict(list)
    for key, item in materials.items():
        mid = item['id']
        if item['users'] > 1 or len(item['bound_to']) > 1:
            issues.append(dict(code='shared_material', material=mid))
        if not item['faces']:
            continue
        graph, base = _surface(sources[key], mid, groups, issues)
        if graph is None:
            issues.append(dict(code='surface_unknown', material=mid))
            continue
        structures[graph].append(mid)
        if base is not None:
            bases[base].append(mid)
    for group in groups.values():
        if group['users'] > 1 or len(group['used_by']) > 1:
            issues.append(dict(code='shared_group', group=group['id']))
    return dict(scope='explicit_base_meshes_and_outer_surface_graphs', production_action='none',
                objects=rows, materials=list(materials.values()), groups=list(groups.values()), issues=issues,
                structure_candidates=[ids for ids in structures.values() if len(ids) > 1],
                base_candidates=[ids for ids in bases.values() if len(ids) > 1])
