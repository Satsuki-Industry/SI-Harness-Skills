"""Offline dependency evidence review. No filesystem, URL or network resolution."""
from collections import Counter


RUNTIME = {'library', 'image', 'font', 'movie', 'sound', 'volume', 'cache'}
KINDS = RUNTIME | {'weak', 'unknown'}
STATES = {'present', 'missing', 'packed', 'unverified'}
LIMIT = 50000
DETAILS = 64


def _check(ok, label):
    if not ok:
        raise ValueError(label)


def _text(value):
    return isinstance(value, str) and 0 < len(value) <= 4096 and value.strip() and '\x00' not in value


def _strings(values):
    _check(isinstance(values, list) and len(values) <= LIMIT and all(map(_text, values)), 'invalid_list')
    return values


def _legacy(info, reuse, result):
    """Counts across captures are observations, not a one-to-one path-to-owner map."""
    raw = Counter(_strings(info['external']))
    other = Counter(_strings(reuse['external']))
    missing = Counter(_strings(info['missing']))
    links = set(_strings(info['libraries']))
    weak = reuse['weak']
    _check(isinstance(weak, dict) and len(weak) <= LIMIT, 'invalid_weak_map')
    result['legacy'] = dict(raw_occurrences=sum(raw.values()), raw_missing=sum(missing.values()),
                            linked_names=len(_strings(reuse['linked'])),
                            unpacked_names=len(_strings(reuse['unpacked'])))
    # Neither old capture established that all resources and sequence members were checked.
    result['warnings'].append('legacy_incomplete_coverage')
    if raw != other:
        result['warnings'].append('legacy_path_disagreement')
    for path in sorted(links):
        yield 'library', path, 'missing' if path in missing else 'unverified'
    for path, names in weak.items():
        _check(_text(path), 'invalid_weak_source')
        for _ in _strings(names):
            yield 'weak', path, 'unverified'
    # An unattributed path is not proven weak or live. Keep multiplicity, not duplicate runs.
    for path, count in (raw | other | missing).items():
        for _ in range(count):
            yield 'unknown', path, 'missing' if path in missing else 'unverified'


def _rows(data, result):
    _check(isinstance(data, dict), 'expected_object')
    if set(data) == {'legacy_info', 'legacy_reuse'}:
        yield from _legacy(data['legacy_info'], data['legacy_reuse'], result)
        return
    _check(set(data) == {'complete', 'references'} and type(data['complete']) is bool,
           'expected_complete_and_references')
    if not data['complete']:
        result['warnings'].append('partial_inventory')
    rows = data['references']
    _check(isinstance(rows, list) and len(rows) <= LIMIT, 'invalid_reference_count')
    seen = set()
    for row in rows:
        _check(isinstance(row, dict) and set(row) == {'owner', 'path', 'kind', 'state'}, 'invalid_reference')
        kind, owner, path, state = (row[k] for k in ('kind', 'owner', 'path', 'state'))
        _check(kind in KINDS and state in STATES and _text(owner), 'invalid_kind_state_or_owner')
        _check(state != 'packed' or kind in RUNTIME, 'invalid_pack_claim')
        _check(_text(path) or (path == '' and state in ('unverified', 'packed')), 'invalid_path')
        key = kind, owner, path
        _check(key not in seen, 'duplicate_reference')
        seen.add(key)
        yield kind, path, state


def review(data):
    """Check only the recorded snapshot. A missing weak origin is not a broken link."""
    counts = dict.fromkeys(sorted(KINDS | STATES), 0)
    result = dict(errors=[], warnings=[], counts=counts, details=[], reference_count=0)
    paths = {}
    buckets = ([], [], [])
    try:
        for i, (kind, path, state) in enumerate(_rows(data, result)):
            _check(i < LIMIT, 'too_many_references')
            counts[kind] += 1
            if kind in RUNTIME:
                counts[state] += 1
            path_id = paths.setdefault(path, len(paths) + 1) if path else None
            priority = 0 if kind in RUNTIME and state == 'missing' else (
                1 if kind == 'unknown' or (kind in RUNTIME and state == 'unverified') else 2)
            if len(buckets[priority]) < DETAILS:
                buckets[priority].append(dict(index=i, path_id=path_id, kind=kind, state=state))
            result['reference_count'] += 1
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        result['errors'].append(str(exc) if isinstance(exc, ValueError) else 'invalid_evidence')
    result['details'] = [row for bucket in buckets for row in bucket][:DETAILS]
    result.update(unique_paths=len(paths), omitted=result['reference_count'] - len(result['details']))
    if counts['missing']:
        result['errors'].append('missing_runtime_reference')
    if counts['unknown']:
        result['warnings'].append('unattributed_reference')
    if counts['unverified']:
        result['warnings'].append('unverified_runtime_reference')
    result['status'] = 'FAIL' if result['errors'] else 'REVIEW_REQUIRED' if result['warnings'] else 'PASS'
    return result


def capture():
    """Read current Blender ID metadata; never follow a path or open any referenced file."""
    import bpy
    rows, seen = [], set()
    result = dict(complete=True, references=rows)
    types = {'images': 'image', 'fonts': 'font', 'movieclips': 'movie', 'sounds': 'sound',
             'volumes': 'volume', 'cache_files': 'cache', 'libraries': 'library'}
    known = Counter()

    def add(kind, owner, path, state='unverified'):
        _check(len(rows) < LIMIT, 'too_many_references')
        rows.append(dict(kind=kind, owner=owner, path=path, state=state))
        if path and kind in RUNTIME and state != 'packed':
            known[path] += 1

    linked = set()
    budget = LIMIT * 4
    for prop in bpy.data.bl_rna.properties:
        if prop.type != 'COLLECTION' or prop.identifier == 'libraries':
            continue
        group = prop.identifier
        for obj in getattr(bpy.data, group):
            budget -= 1
            _check(budget >= 0, 'too_many_data_blocks')
            if not isinstance(obj, bpy.types.ID) or obj.as_pointer() in seen:
                continue
            seen.add(obj.as_pointer())
            owner = group + ':' + obj.name_full
            if obj.library:
                linked.add(obj.library.as_pointer())
                if getattr(obj, 'is_missing', False):
                    # A missing data-block need not mean that its whole library is absent.
                    add('unknown', 'missing_id:' + owner, obj.library.filepath)
            weak = getattr(obj, 'library_weak_reference', None)
            if weak:
                add('weak', owner, weak.filepath)
            if group not in types:
                continue
            path = obj.filepath
            source = getattr(obj, 'source', '')
            if (group == 'fonts' and path == '<builtin>') or (group == 'images' and source in {'GENERATED', 'VIEWER'}):
                continue
            sequence = source in {'TILED', 'SEQUENCE'} or getattr(obj, 'is_sequence', False)
            packed = bool(getattr(obj, 'packed_file', None)) and not sequence
            add(types[group], owner, path, 'packed' if packed else 'unverified')
    for lib in bpy.data.libraries:
        if lib.as_pointer() not in linked and not lib.users:
            add('unknown', 'orphan_library:' + lib.name_full, lib.filepath)
            continue
        state = 'packed' if getattr(lib, 'packed_file', None) else (
            'missing' if getattr(lib, 'is_missing', False) else 'unverified')
        add('library', 'libraries:' + lib.name_full, lib.filepath, state)
    # Catch uncovered Blender file entries (e.g. sequence/editor or modifier paths).
    # Do not normalize // relative paths, resolve symlinks, or access external locations.
    for i, path in enumerate(bpy.utils.blend_paths(absolute=False, packed=False)):
        _check(i < LIMIT, 'too_many_blend_paths')
        if known[path] > 0:
            known[path] -= 1
        else:
            add('unknown', 'blend_paths:' + str(i), path)
    return result
