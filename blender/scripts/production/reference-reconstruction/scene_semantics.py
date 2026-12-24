"""Check optical hypotheses and registered substitutes against an object inventory."""
from array import array
import hashlib

from scene_baseline import index, text


def _names(row, key):
    values = row.get(key)
    if not isinstance(values, list) or not values or not all(map(text, values)) or len(set(values)) != len(values):
        raise ValueError('invalid_' + key)
    return values


def _check(data, result):
    errors, warnings = result['errors'], result['warnings']
    if data['stage'] not in {'R1', 'R2', 'R3', 'R4'}:
        raise ValueError('invalid_semantic_stage')
    formal = data['stage'] != 'R1'
    regions = index(data['regions'], 'region')
    objects = index(data['objects'], 'object')
    actual = index(data['inventory'], 'inventory')
    if not regions or not objects or not actual:
        raise ValueError('empty_identity_audit')
    technical = data.get('technical', {})
    if formal and (technical.get('dof') is not False or not text(technical.get('evidence'))):
        errors.append('technical_view_required')
    families = {row.get('family') for row in objects.values() if text(row.get('family'))}
    sources = {actual[k]['source_id'] for k in objects.keys() & actual.keys() if text(actual[k].get('source_id'))}
    proxy_shapes = {row['geometry'] for row in actual.values() if row.get('proxy') and text(row.get('geometry'))}
    for k, item in actual.items():
        if type(item.get('render')) is not bool or type(item.get('proxy', False)) is not bool:
            raise ValueError('invalid_inventory_flags:' + k)
        if item.get('proxy') and not objects.get(k, {}).get('proxy'):
            errors.append('unregistered_proxy:' + k)
        if k not in objects and item['render'] and (item.get('family') in families
                or item.get('source_id') in sources or item.get('geometry') in proxy_shapes):
            result['unclassified'].append(k)
        if item.get('unresolved'):
            warnings.append('inventory_scope:' + k)
    if result['unclassified']:
        warnings.append('unclassified_family_members')
    for k, item in objects.items():
        if k not in actual:
            errors.append('missing_object:' + k)
            continue
        if actual[k].get('family') and actual[k]['family'] != item.get('family'):
            errors.append('family_mismatch:' + k)
        if type(item.get('proxy', False)) is not bool:
            raise ValueError('invalid_proxy_state:' + k)
        if not item.get('proxy'):
            if not text(item.get('identity')):
                warnings.append('unknown_identity:' + k)
            continue
        if not text(item.get('plan')) or not text(item.get('family')) or item.get('exit') != 'R2':
            errors.append('proxy_exit_plan:' + k)
        if formal or 'replaced_by' in item:
            if actual[k]['render']:
                errors.append('visible_proxy:' + k)
            for replacement in _names(item, 'replaced_by'):
                if (replacement not in objects or objects[replacement].get('proxy')
                        or not actual.get(replacement, {}).get('render')):
                    errors.append('invalid_replacement:' + k)
    for k, row in regions.items():
        confidence = row.get('confidence')
        if type(confidence) not in (float, int) or not 0 <= confidence <= 1:
            raise ValueError('invalid_confidence:' + k)
        if not text(row.get('observed')) or not text(row.get('counterevidence')):
            warnings.append('inspect_alternatives:' + k)
        _names(row, 'optical_causes')
        candidates = _names(row, 'candidates')
        if confidence < .7 and len(candidates) < 2:
            warnings.append('missing_alternative:' + k)
        if row.get('selected') not in candidates:
            errors.append('unresolved_identity:' + k)
        if formal and not text(row.get('identity_evidence')):
            warnings.append('identity_evidence:' + k)
        for name in _names(row, 'objects'):
            item = objects.get(name)
            if not item or not actual.get(name, {}).get('render'):
                errors.append('missing_region_geometry:' + k)
            elif (formal or not item.get('proxy')) and (item.get('proxy') or item.get('identity') != row.get('selected')):
                errors.append('identity_mismatch:' + k + ':' + name)
    result.update(regions=len(regions), inventory_count=len(actual),
                  proxy_count=sum(bool(obj.get('proxy')) for obj in objects.values()))


def review(data):
    result = dict(errors=[], warnings=[], unclassified=[])
    try:
        _check(data, result)
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        result['errors'].append('invalid_semantics:' + str(exc))
    result['status'] = 'FAIL' if result['errors'] else 'REVIEW_REQUIRED' if result['warnings'] else 'PASS'
    return result


def changes(before, after):
    """Feed observed mesh/visibility/transform changes to scene_impact; never infer renames."""
    a, b = index(before, 'before'), index(after, 'after')
    if not a or a.keys() != b.keys():
        raise ValueError('reconcile_inventory_membership')
    events = []
    for key in sorted(a):
        x, y = a[key], b[key]
        if any(not text(row.get('geometry')) or not row.get('transform') or type(row.get('render')) is not bool
               or row.get('unresolved') for row in (x, y)):
            raise ValueError('snapshot_incomplete:' + key)
        if x['geometry'] != y['geometry'] or x['render'] != y['render']:
            events.append(dict(target=key, kind='geometry'))
        elif x['transform'] != y['transform']:
            events.append(dict(target=key, kind='transform'))
    return events


def _mesh_digest(mesh):
    h = hashlib.sha256()
    for rows, field, width, dtype in ((mesh.vertices, 'co', 3, 'f'), (mesh.edges, 'vertices', 2, 'i'),
                                      (mesh.loops, 'vertex_index', 1, 'i'), (mesh.polygons, 'loop_start', 1, 'i')):
        buf = array(dtype, [0]) * (len(rows) * width)
        rows.foreach_get(field, buf)
        h.update(len(buf).to_bytes(8, 'little'))
        h.update(buf)
    return h.hexdigest()


def capture():
    """Read active scene incl. linked instance collections. Candidate visibility, not camera coverage."""
    import bpy
    ctx = bpy.context
    graph = ctx.evaluated_depsgraph_get()
    todo = [(ctx.scene.collection, True)]
    seen, rows = set(), {}
    while todo:
        collection, enabled = todo.pop()
        enabled = enabled and not collection.hide_render
        if (collection, enabled) in seen:
            continue
        seen.add((collection, enabled))
        todo.extend((child, enabled) for child in collection.children)
        for obj in collection.objects:
            visible = enabled and not obj.hide_render
            if obj.instance_collection and obj.instance_type == 'COLLECTION':
                todo.append((obj.instance_collection, visible))
            key = obj.name_full
            if key in rows:
                rows[key]['render'] |= visible
                continue
            proxy = 'sr_layout_signature' in obj or bool(obj.get('sr_proxy'))
            evaluated = obj.evaluated_get(graph)
            source = obj.get('sr_object_id') or ('mesh:' + obj.data.name_full if obj.type == 'MESH' else None)
            row = dict(id=key, render=visible, proxy=proxy, source_id=source,
                       family=obj.get('sr_family', 'layout_box' if proxy else None),
                       kind=obj.type, parent=obj.parent.name_full if obj.parent else None,
                       collections=sorted(c.name_full for c in obj.users_collection),
                       modifiers=[m.type for m in obj.modifiers],
                       transform=[v for r in evaluated.matrix_world for v in r])
            if obj.type == 'MESH':
                row['counts'] = [len(obj.data.vertices),len(obj.data.edges),len(obj.data.polygons)]
                row['geometry'] = _mesh_digest(evaluated.data)
            if obj.mode != 'OBJECT':
                row['unresolved'] = 'edit_mode'
            rows[key] = row
    return list(rows.values())
