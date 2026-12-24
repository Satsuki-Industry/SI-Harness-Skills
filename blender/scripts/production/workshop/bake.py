"""Read a measured projection manifest. Emit an isolated bake plan, never a bake."""
import argparse
import json
from math import isfinite
from pathlib import Path
import sys


MAPS = ('normal', 'basecolor', 'ao', 'roughness', 'metallic', 'orm')


def _name(value):
    return isinstance(value, str) and bool(value.strip()) and value.strip() == value


def _distance(value):
    return type(value) is int and value >= 0 or type(value) is float and isfinite(value) and value >= 0


def _maps(names, target_y):
    result = {}
    for name in names:
        item = {'interpretation': 'color' if name == 'basecolor' else 'data'}
        if name == 'normal':
            item.update(space='tangent', source_y='+Y', invert_green_once=target_y == '-Y')
        if name == 'orm':
            item['channels'] = ['ao', 'roughness', 'metallic']
        result[name] = item
    return result


def plan(data):
    errors = []
    report = {'ok': False, 'scope': 'projection_plan_only', 'errors': errors, 'jobs': []}
    if not isinstance(data, dict):
        errors.append('expected JSON object')
        return report
    size, mip = data.get('size'), data.get('mip')
    maps, pairs = data.get('maps'), data.get('pairs')
    if type(size) is not int or size <= 0 or type(mip) is not int or not 0 <= mip < size.bit_length():
        errors.append('size/mip: require a square map with room for dilation')
    if not isinstance(maps, list) or not maps or any(m not in MAPS for m in maps) or len(set(maps)) != len(maps):
        errors.append('maps: expected unique supported outputs')
    elif 'normal' in maps and data.get('target_y') not in ('+Y', '-Y'):
        errors.append('target_y: +Y or -Y required for normal')
    if not isinstance(pairs, list) or not pairs:
        errors.append('pairs: expected nonempty list')
    if errors:
        return report

    margin = report['margin_px'] = 1 << mip
    if 2 * margin >= size:
        errors.append('size: no interior pixels at requested margin')
    jobs, assigned = [], set()
    for index, row in enumerate(pairs):
        def fail(message):
            errors.append(f'pairs[{index}]: {message}')

        if not isinstance(row, dict):
            fail('expected object')
            continue
        high, low = row.get('high'), row.get('low')
        if not isinstance(high, list) or not high:
            fail('high: supply at least one source')
            continue
        parts = [low, *high] + ([row['cage']] if 'cage' in row else [])
        if not all(map(_name, parts)) or len(parts) != len(set(parts)) or assigned.intersection(parts):
            fail('low/high/cage: missing, duplicate or reused part; isolate pairs')
            continue
        assigned.update(parts)
        if not _name(row.get('uv')) or row.get('aligned') is not True:
            fail('identify UV and verify evaluated alignment')
        if 'normal' in maps and row.get('triangles_match') is not True:
            fail('normal: confirm target triangulation and tangent basis')
        for key in ('overlap_faces', 'invalid_faces'):
            if type(row.get(key)) is not int or row[key] != 0:
                fail(f'{key}: provide measured integer zero')
        for key, minimum in [('gap_px', 2 * margin), ('edge_px', margin)]:
            if not _distance(row.get(key)) or not minimum <= row[key] <= size:
                fail(f'{key}: require {minimum}..{size} px')
        if 'cage' in row:
            if ('extrusion_mm' in row or 'offset_mm' in row or row.get('same_order') is not True
                    or row.get('encloses') is not True):
                fail('cage: verify correspondence and enclosure instead of uniform extrusion')
            origin = {'cage': row['cage']}
        else:
            extrusion, offset = row.get('extrusion_mm'), row.get('offset_mm')
            if not (_distance(offset) and _distance(extrusion) and offset < extrusion):
                fail('extrusion_mm must exceed outward offset_mm')
            origin = {'extrusion_mm': extrusion}
        far, reach, unwanted = (row.get(k) for k in ('far_mm', 'reach_mm', 'unwanted_mm'))
        if not all(map(_distance, (far, reach, unwanted))) or not 0 < far <= reach < unwanted:
            fail('need 0 < far_mm <= reach_mm < unwanted_mm from actual ray origins; isolate or revise cage')
        jobs.append({'active': low, 'sources': high, 'uv': row.get('uv'), 'size': size,
                     'margin_px': margin, 'origin': origin, 'reach_mm': reach,
                     'maps': _maps(maps, data.get('target_y'))})
    if not errors:
        report.update(ok=True, jobs=jobs)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', help='UTF-8 JSON file or - for stdin')
    args = parser.parse_args()
    try:
        text = sys.stdin.buffer.read() if args.manifest == '-' else Path(args.manifest).read_bytes()
        result = plan(json.loads(text.decode('utf-8-sig')))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['ok'] else 1)
