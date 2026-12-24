"""Read-only Blender base-material graph, with no bpy startup, expression or path evaluation."""
from collections import defaultdict, deque
from hashlib import sha256


def _key(item):
    return item.as_pointer() if hasattr(item, 'as_pointer') else id(item)


def _name(item):
    return getattr(item, 'name_full', None) or item.name


def _port(socket):
    return getattr(socket, 'identifier', '') or socket.name


def _digest(value):
    return sha256(repr(value).encode('utf8')).hexdigest()


def _drivers(blocks, ids, unknown):
    rows, destinations, sources = [], defaultdict(list), defaultdict(list)
    for owner, block in blocks.items():
        animation = getattr(block, 'animation_data', None)
        for curve in getattr(animation, 'drivers', ()):
            if len(rows) >= 4096:
                raise ValueError('driver budget exceeded; split the explicit scope')
            drv = curve.driver
            row = dict(id=len(rows), owner=owner, path=curve.data_path, index=curve.array_index,
                       type=drv.type, targets=[], upstream=[])
            rows.append(row)
            index = row['id']
            destinations[owner, curve.data_path].append(index)
            if curve.data_path:
                destinations[owner, f'{curve.data_path}[{curve.array_index}]'].append(index)
            if drv.type == 'SCRIPTED':
                unknown.append(dict(code='scripted_driver', driver=index))
            if (not curve.data_path or getattr(curve, 'mute', False) or not getattr(curve, 'is_valid', True)
                    or not getattr(drv, 'is_valid', True) or not drv.variables):
                unknown.append(dict(code='inactive_or_unverified_driver', driver=index))
            for var in drv.variables:
                if var.type != 'SINGLE_PROP' or not var.targets:
                    unknown.append(dict(code='unresolved_variable', driver=index, variable=var.name))
                for target in var.targets:
                    ref = getattr(target, 'id', None)
                    path = getattr(target, 'data_path', '')
                    rid = None if ref is None else ids.get(_key(ref))
                    row['targets'].append(dict(variable=var.name, type=var.type, resource=rid,
                                               name=None if ref is None else _name(ref), path=path))
                    if rid is None:
                        unknown.append(dict(code='missing_target' if ref is None else 'outside_scope',
                                            driver=index, variable=var.name))
                        continue
                    if var.type == 'SINGLE_PROP':
                        if not path:
                            unknown.append(dict(code='missing_path', driver=index, variable=var.name))
                        else:
                            sources[index].append((rid, path))
    for row in rows:
        for source in sources[row['id']]:
            upstream = destinations.get(source, ())
            if len(upstream) > 1:
                unknown.append(dict(code='ambiguous_component', driver=row['id']))
            row['upstream'].extend(upstream)
        row['upstream'] = sorted(set(row['upstream']))
    # Detect property cycles, not an ID appearing twice (different paths may be independent).
    done = set()
    for start in range(len(rows)):
        stack, active = [(start, False)], set()
        while stack:
            i, exit_node = stack.pop()
            if exit_node:
                active.remove(i)
                done.add(i)
            elif i in active:
                unknown.append(dict(code='driver_cycle', driver=i))
            elif i not in done:
                active.add(i)
                stack.append((i, True))
                stack.extend((j, False) for j in rows[i]['upstream'])
    return rows


def _impact(roots, edges, drivers):
    """A target ID is not blanket permission to follow its unrelated datablock links."""
    owners, affected, influences = defaultdict(list), defaultdict(set), defaultdict(set)
    for drv in drivers:
        owners[drv['owner']].append(drv['id'])
    for name, root in roots.items():
        stack, pending = [root], []
        while stack:
            rid = stack.pop()
            if name not in affected[rid]:
                affected[rid].add(name)
                stack.extend(edges[rid])
                pending.extend(owners[rid])
        while pending:
            index = pending.pop()
            if name not in influences[index]:
                influences[index].add(name)
                drv = drivers[index]
                pending.extend(drv['upstream'])
                for target in drv['targets']:
                    if target['resource'] is not None:
                        affected[target['resource']].add(name)
    for drv in drivers:
        drv['objects'] = sorted(influences[drv['id']])
    return affected


def _surfaces(blocks, ids, resources, issues, unknown):
    """Expand actual group socket paths per instance, not every socket in the group."""
    incoming, outputs = defaultdict(list), defaultdict(list)
    for rid, row in resources.items():
        if row['kind'] not in ('TREE', 'GROUP'):
            continue
        tree = blocks[rid]
        for node in tree.nodes:
            if node.type in ('GROUP_OUTPUT', 'OUTPUT_MATERIAL') and node.is_active_output:
                outputs[rid].append(node)
        for link in tree.links:
            if not getattr(link, 'is_muted', False) and getattr(link, 'is_valid', True):
                incoming[rid, _key(link.to_node)].append(link)

    candidates = defaultdict(set)
    remaining = 100000
    for mid, material in resources.items():
        if material['kind'] != 'MATERIAL':
            continue
        root = blocks[mid].node_tree
        if root is None:
            unknown.append(dict(code='no_node_tree', material=mid))
            continue
        visited, pending = {}, set()

        def walk(tree, node, port, stack, depth):
            nonlocal remaining
            rid = ids[_key(tree)]
            path = [n.name for _, n in stack] + [node.name]
            token = (rid, _key(node), port, tuple(_key(n) for _, n in stack))
            if token in visited:
                return visited[token]
            remaining -= 1
            if remaining < 0:
                raise ValueError('surface expansion budget exceeded; narrow the scope')
            if token in pending or depth > 128 or getattr(node, 'mute', False):
                unknown.append(dict(code='cycle_depth_or_muted', material=mid, path=path))
                return None
            pending.add(token)
            inputs = incoming[rid, _key(node)]
            if node.type == 'GROUP':
                child = node.node_tree
                if child is None:
                    unknown.append(dict(code='missing_group', material=mid, path=path))
                    return None
                if _key(child) in {_key(t) for t, _ in stack} | {_key(tree)}:
                    unknown.append(dict(code='group_cycle', material=mid, path=path))
                    return None
                sub = ids[_key(child)]
                if len(outputs[sub]) != 1:
                    unknown.append(dict(code='ambiguous_output', resource=sub, path=path))
                    return None
                instance, node = node, outputs[sub][0]
                inputs = [l for l in incoming[sub, _key(node)] if _port(l.to_socket) == port]
                tree, stack = child, stack + [(tree, instance)]
                if not inputs:
                    unknown.append(dict(code='unlinked_group_output', resource=sub, path=path))
                    return None
            elif node.type == 'GROUP_INPUT':
                if not stack:
                    unknown.append(dict(code='orphan_interface', material=mid, path=path))
                    return None
                (tree, instance), stack = stack[-1], stack[:-1]
                inputs = [l for l in incoming[ids[_key(tree)], _key(instance)] if _port(l.to_socket) == port]
                if not inputs and not any(_port(s) == port for s in instance.inputs):
                    unknown.append(dict(code='unknown_interface', material=mid, path=path))
                    return None
            elif node.type == 'BSDF_PRINCIPLED':
                for link in inputs:
                    if _port(link.to_socket) == 'Alpha':
                        issues.append(dict(code='surface_alpha_link', material=mid, path=path,
                                           source=link.from_node.name, output=_port(link.from_socket)))
                for socket in node.inputs:
                    if _port(socket) == 'Alpha' and not getattr(socket, 'is_linked', False) and socket.default_value < 1:
                        issues.append(dict(code='surface_alpha_reduced', material=mid, path=path))
            elif node.type == 'BSDF_TRANSPARENT':
                issues.append(dict(code='transparent_branch', material=mid, path=path))
            elif node.type == 'TEX_IMAGE' and node.image is None:
                unknown.append(dict(code='missing_image', material=mid, path=path))
                return None
            attrs = [node.type, port, *(getattr(node, k, None) for k in ('bl_idname', 'operation', 'blend_type', 'data_type'))]
            partial, unresolved = [], False
            for link in inputs:
                value = follow(tree, link, stack, depth+1)
                if value is None:
                    unresolved = True
                else:
                    partial.append((_port(link.to_socket), value))
            pending.remove(token)
            if unresolved:
                visited[token] = None
                return None
            sig = _digest((attrs, sorted(partial)))
            visited[token] = sig
            if node.type == 'GROUP_OUTPUT':
                candidates['GROUP', sig].add(ids[_key(tree)])
            return sig

        def follow(tree, link, stack, depth):
            node, port = link.from_node, _port(link.from_socket)
            return walk(tree, node, port, stack, depth)

        rid = ids[_key(root)]
        if len(outputs[rid]) != 1:
            unknown.append(dict(code='ambiguous_output', resource=rid))
            continue
        surface = [l for l in incoming[rid, _key(outputs[rid][0])] if _port(l.to_socket) == 'Surface']
        if len(surface) != 1:
            unknown.append(dict(code='unresolved_surface', material=mid))
            continue
        sig = follow(root, surface[0], [], 0)
        if sig:
            candidates['MATERIAL', sig].add(mid)
    return [dict(kind=kind, ids=sorted(matches)) for (kind, _), matches in candidates.items() if len(matches) > 1]


def audit(objects):
    """Inspect only supplied Object-mode meshes and their shader resources; never resolve external IDs."""
    ids, blocks, resources, roots = {}, {}, {}, {}
    edges, issues, unknown = defaultdict(set), [], []

    def add(item, kind, parent=None):
        ptr = _key(item)
        if ptr not in ids:
            if len(ids) >= 8192:
                raise ValueError('resource budget exceeded')
            rid = ids[ptr] = f'R{len(ids)+1}'
            blocks[rid] = item
            resources[rid] = dict(id=rid, name=_name(item), kind=kind, users=item.users)
            queue.append(rid)
        if parent:
            edges[parent].add(ids[ptr])
        return ids[ptr]

    queue = deque()
    for obj in objects:
        if (obj.type != 'MESH' or obj.mode != 'OBJECT' or _name(obj) in roots or _key(obj) in ids
                or len(roots) >= 256):
            raise ValueError('expected 1..256 distinct Object-mode meshes')
        rid = roots[_name(obj)] = add(obj, 'OBJECT')
        add(obj.data, 'MESH', rid)
        if not obj.material_slots:
            unknown.append(dict(code='no_material', resource=rid))
        for i, slot in enumerate(obj.material_slots):
            if slot.material is not None:
                add(slot.material, 'MATERIAL', rid)
            else:
                unknown.append(dict(code='empty_slot', resource=rid, slot=i))
    if not roots:
        raise ValueError('no objects')
    count = 0
    while queue:
        rid = queue.popleft()
        kind, item = resources[rid]['kind'], blocks[rid]
        if kind == 'MATERIAL' and item.node_tree is not None:
            add(item.node_tree, 'TREE', rid)
        if kind in ('TREE', 'GROUP'):
            count += len(item.nodes) + len(item.links)
            if count > 100000:
                raise ValueError('graph budget exceeded; split the explicit scope')
            for node in item.nodes:
                if node.type == 'GROUP' and node.node_tree is not None:
                    add(node.node_tree, 'GROUP', rid)
                if node.type in ('TEX_IMAGE', 'TEX_ENVIRONMENT') and node.image is not None:
                    add(node.image, 'IMAGE', rid)
    copies = _surfaces(blocks, ids, resources, issues, unknown)
    drivers = _drivers(blocks, ids, unknown)
    affected = _impact(roots, edges, drivers)
    for rid, row in resources.items():
        row.update(objects=sorted(affected[rid]), depends_on=sorted(edges[rid]))
        if len(affected[rid]) > 1 or row['users'] > 1:
            issues.append(dict(code='shared_dependency', resource=rid))
    return dict(production_action='none', accepted=None, scope='explicit_objects_and_possible_dependencies',
                driver_resolution='declared_paths_only_not_evaluated',
                resources=list(resources.values()), drivers=drivers, issues=issues, unresolved=unknown,
                copy_candidates=copies)
