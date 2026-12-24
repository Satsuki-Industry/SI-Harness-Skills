"""Compare capture declarations; only --regions reads explicitly named PNGs. No bpy."""
import colorsys
import json
import math
from pathlib import Path
import sys


VARIABLES = ('camera', 'geometry', 'material', 'light', 'world', 'color', 'exposure', 'render')
FIELDS = (*VARIABLES, 'frame', 'image')


def compare(data):
    if not isinstance(data, dict) or set(data) != {'variable', 'a', 'b'}:
        raise ValueError('expected variable, a, b')
    target = data['variable']
    if target not in VARIABLES:
        raise ValueError('unknown variable')
    a, b = data['a'], data['b']
    for name, row in [('a', a), ('b', b)]:
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            raise ValueError(f'{name}: expected {FIELDS}')
        for field, value in row.items():
            if field == 'frame':
                valid = type(value) is int
            elif field == 'exposure':
                valid = type(value) in (int, float) and math.isfinite(value)
            else:
                valid = isinstance(value, str) and value == value.strip() and bool(value)
            if not valid:
                raise ValueError(f'{name}: invalid {field}')
    changed = [key for key in (*VARIABLES, 'frame') if a[key] != b[key]]
    issues = []
    if target not in changed:
        issues.append('no_target_change')
    issues.extend('confound:' + k for k in changed if k != target)
    if a['image'] == b['image']:
        issues.append('reused_capture_id')
    return {'comparable': not issues, 'changed': changed, 'issues': issues, 'scope': 'declarations_only'}


def measure(a, b, boxes):
    """Display-code medians, not a calibrated measurement or a quality gate."""
    from PIL import Image, ImageStat

    if not isinstance(boxes, dict) or not 1 <= len(boxes) <= 64:
        raise ValueError('expected 1..64 named patches')
    for file in (a, b):
        with Path(file).open('rb') as stream:
            header = stream.read(26)
        if (not header.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR') or len(header) != 26
                or header[24] != 8 or header[25] not in (2, 6)):
            raise ValueError('expected 8-bit RGB or RGBA PNG')
    with Image.open(a) as left, Image.open(b) as right:
        if left.size != right.size or left.mode != right.mode:
            raise ValueError('capture dimensions or modes differ')
        for im in (left, right):
            if im.format != 'PNG' or im.mode not in ('RGB', 'RGBA') or im.is_animated or 'transparency' in im.info:
                raise ValueError('expected static RGB or RGBA PNG')
        for key in ('icc_profile', 'gamma', 'srgb', 'chromaticity'):
            if left.info.get(key) != right.info.get(key):
                raise ValueError('color metadata mismatch: ' + key)
        out = {}
        for name, box in boxes.items():
            if (not name.strip() or not isinstance(box, list) or len(box) != 4
                    or not all(type(i) is int for i in box)
                    or not 0 <= box[0] < box[2] <= left.width
                    or not 0 <= box[1] < box[3] <= left.height):
                raise ValueError('invalid patch: ' + name)
            row = {'box': box}
            for label, im in [('a', left), ('b', right)]:
                tile = im.crop(box)
                if im.mode == 'RGBA' and tile.getchannel('A').getextrema() != (255, 255):
                    raise ValueError('transparent patch: ' + name)
                rgb = ImageStat.Stat(tile).median[:3]
                _, sat, val = colorsys.rgb_to_hsv(*(v / 255 for v in rgb))
                row[label] = dict(rgb=rgb, s=sat * 100, v=val * 100)
            for channel in ('s', 'v'):
                row['delta_' + channel + '_pp'] = round(row['b'][channel] - row['a'][channel], 4)
            out[name] = row
    return out


def main():
    try:
        if len(sys.argv) not in (2, 6) or (len(sys.argv) == 6 and sys.argv[2] != '--regions'):
            raise ValueError('usage: lookdev.py PAIR.json [--regions BOXES.json A.png B.png]')
        path = sys.argv[1]
        raw = sys.stdin.buffer.read() if path == '-' else Path(path).read_bytes()
        data = json.loads(raw.decode('utf-8-sig'))
        report = compare(data)
        if len(sys.argv) == 6 and report['comparable']:
            if [data[key]['image'] for key in ('a', 'b')] != sys.argv[4:]:
                raise ValueError('capture paths must match explicit arguments in order')
            boxes = json.loads(Path(sys.argv[3]).read_text(encoding='utf-8-sig'))
            a, b = map(Path, sys.argv[4:])
            if not a.is_file() or not b.is_file() or a.samefile(b):
                raise ValueError('expected two distinct capture files')
            report['regions'] = measure(a, b, boxes)
            report['scope'] = 'declarations_and_png_patches_only'
    except (ValueError, OSError, OverflowError, ImportError) as exc:
        print(json.dumps({'comparable': False, 'error': str(exc)}))
        return 2
    print(json.dumps(report))
    return 0 if report['comparable'] else 1


if __name__ == '__main__':
    sys.exit(main())
