"""Index independent mesh sources for human review. Never authorize an edit or propagate a guess."""
from collections import Counter, defaultdict
import re


def _label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('invalid_family_label')
    return value


def _labels(values):
    if not isinstance(values, list):
        raise ValueError('expected_family_array')
    return tuple(map(_label, values))


def region_targets(capture, region):
    """Suggest ID samples inside a marked polygon. Used for review before confirming targets."""
    if not isinstance(capture,dict) or not isinstance(region,dict):
        raise ValueError('invalid_selection')
    for key in ('image_sha256','camera','frame','size'):
        if key not in capture or capture[key] != region.get(key):
            raise ValueError('selection_mismatch:' + key)
    size = capture['size']
    if (not isinstance(size,list) or len(size)!=2 or not all(type(v) is int and v>0 for v in size)
            or type(capture['frame']) is not int or type(region['frame']) is not int
            or not re.fullmatch('[0-9a-f]{64}',_label(capture['image_sha256']))):
        raise ValueError('invalid_selection_binding')
    _label(capture['camera'])
    polygon, hits = region.get('polygon_px'), capture.get('hits')
    if (not isinstance(polygon,list) or not 3<=len(polygon)<=512 or not isinstance(hits,list)
            or not hits or len(hits)*len(polygon)>10_000_000):
        raise ValueError('invalid_selection_count')
    for pt in polygon:
        if not isinstance(pt,list) or len(pt)!=2 or not all(type(a) is int and 0<=a<=b for a,b in zip(pt,size)):
            raise ValueError('invalid_polygon')
    edges = list(zip(polygon,polygon[1:]+polygon[:1]))
    if not sum(a*d-b*c for (a,b),(c,d) in edges):
        raise ValueError('empty_polygon')
    seen, selected = {}, set()
    for hit in hits:
        if not isinstance(hit,list) or len(hit)!=3 or not all(type(a) is int and 0<=a<b for a,b in zip(hit[1:],size)):
            raise ValueError('invalid_sample')
        name, x, y = hit
        if seen.setdefault((x,y), _label(name)) != name:
            raise ValueError('conflicting_visible_sample')
        # Even-odd inclusion at pixel centers. Do not use bounding-box membership.
        x, y = x+.5, y+.5
        if sum((b>y)!=(d>y) and x<a+(c-a)*(y-b)/(d-b) for (a,b),(c,d) in edges)%2:
            selected.add(name)
    if not selected:
        raise ValueError('no_visible_samples')
    return sorted(selected)


def selection(events, objects):
    """Unify a region selection and legacy single-target events before expanding sources."""
    selected = set()
    for event in events:
        if not isinstance(event, dict) or ('target' in event) == ('targets' in event):
            raise ValueError('choose_target_or_targets')
        names = _labels(event['targets']) if 'targets' in event else (_label(event['target']),)
        if not names or any(k not in objects for k in names):
            raise ValueError('unknown_feedback_target')
        selected.update(names)
    return selected


def _signature(row):
    """Only comparable captured fields. Missing modifier data is not a known empty stack."""
    counts = row.get('counts')
    if row.get('kind') != 'MESH' or counts is None or not row.get('source_id'):
        return None
    if (not isinstance(counts, list) or len(counts) != 3
            or any(type(n) is not int or n < 0 for n in counts)):
        raise ValueError('invalid_mesh_counts:' + row['id'])
    if min(counts) == 0:
        return None
    mods = _labels(row['modifiers']) if 'modifiers' in row else None
    generator = row.get('generator_id')
    if generator is not None:
        _label(generator)
    return tuple(counts), mods, generator, row.get('family')


def _keys(row, signature, collections, repeats):
    # A generator may span collections. Other signals require a common collection as well.
    counts, mods, generator, _ = signature
    if generator:
        yield signature, 'generator_id', generator, None
    for col in collections:
        if mods:
            yield signature, 'modifier_stack', col, None
        # Generic planes and boxes often coexist in one collection. Repetition alone is weak.
        if counts[0] > 8 and repeats[row['source_id'], signature, col] > 1:
            yield signature, 'repeated_source', col, None
        for field in ('parent', 'spatial_region_id'):
            if row.get(field) is not None:
                yield signature, field, col, _label(row[field])


def discover(objects, selected, direct):
    """Return render-enabled peers; a candidate never becomes the seed for another match."""
    sources = {objects[k]['source_id'] for k in selected if objects[k].get('source_id')}
    unmapped = sorted(k for k in selected if not objects[k].get('source_id'))
    missing, repeats, meshes = [], Counter(), {}
    for name, row in objects.items():
        if 'render' in row and type(row['render']) is not bool:
            raise ValueError('invalid_render_flag:' + name)
        sig = _signature(row)
        if not sig:
            if row.get('kind') == 'MESH' and row.get('render') is not False:
                missing.append(name)
            continue
        cols = set(_labels(row.get('collections', [])))
        meshes[name] = sig, cols
        if not cols and not row.get('generator_id') and row.get('render') is not False:
            missing.append(name)
        if row.get('render') is True:
            repeats.update((row['source_id'], sig, c) for c in cols)

    # Seed visible members of the selected sources as well as the actual selection. An
    # archived sample may no longer share a collection with its surviving instances.
    seeds = {}
    for name, (sig, cols) in meshes.items():
        row = objects[name]
        if name in selected or (row['source_id'] in sources and row.get('render') is True):
            for key in _keys(row, sig, cols, repeats):
                seeds[key] = min(name, seeds.get(key, name))

    unknown = {k for k in direct if 'render' not in objects[k]}
    visible = {k for k in direct if objects[k].get('render') is True}
    groups, reasons, matches = defaultdict(list), defaultdict(set), {}
    for name, (sig, cols) in meshes.items():
        row = objects[name]
        if name in direct or row.get('render') is False:
            continue
        hits = [k for k in _keys(row, sig, cols, repeats) if k in seeds]
        if not hits:
            continue
        if 'render' not in row:
            unknown.add(name)
            continue
        source = row['source_id']
        groups[source].append(name)
        reasons[source].update(k[1] for k in hits)
        matches[name] = min(seeds[k] for k in hits)
    candidates = []
    for source, names in sorted(groups.items()):
        representative = min(names)
        candidates.append(dict(source_id=source, representative=representative,
                               matched_example=matches[representative], reasons=sorted(reasons[source]),
                               objects=sorted(names), count=len(names)))
    review = visible | matches.keys()
    return dict(selected_count=len(selected), source_count=len(sources), selected_sources=sorted(sources),
                unmapped_targets=unmapped, unknown_render=sorted(unknown), incomplete_meshes=sorted(missing),
                candidate_source_count=len(groups), candidate_count=len(matches), candidate_objects=sorted(matches),
                candidates=candidates, review_count=len(review), review_objects=sorted(review))
