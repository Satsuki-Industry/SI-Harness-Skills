"""Compare measured scale and event times after a constant-rate interchange."""
from fractions import Fraction
import json
from pathlib import Path
import sys


def number(value):
    if type(value) not in (int, str, float) or len(str(value)) > 40 or 'e' in str(value).lower():
        raise ValueError('use a plain number or a/b')
    return Fraction(str(value))


def sample(row):
    if not isinstance(row, dict) or set(row) != {'fps', 'origin', 'meters_per_unit', 'span'}:
        raise ValueError('expected fps, origin, meters_per_unit, span')
    fps, unit, span = map(number, (row['fps'], row['meters_per_unit'], row['span']))
    if min(fps, unit, span) <= 0:
        raise ValueError('rate, unit and measured length must be positive')
    return fps, number(row['origin']), unit * span


def compare(data):
    if not isinstance(data, dict) or set(data) != {'source', 'target', 'events', 'tolerance_mm'}:
        raise ValueError('expected source, target, events, tolerance_mm')
    src, first, a = sample(data['source'])
    dst, offset, b = sample(data['target'])
    events, tol = data['events'], number(data['tolerance_mm'])
    if tol < 0 or not isinstance(events, list) or len(events) < 3:
        raise ValueError('need nonnegative tolerance and at least three events')
    delta = (b - a) * 1000
    issues = ['scale'] if abs(delta) > tol else []
    previous = None
    expected = []
    for i, pair in enumerate(events):
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError('expected [source_frame, measured_target_frame]')
        frame, measured = map(number, pair)
        if previous is not None and frame <= previous:
            raise ValueError('source events must increase')
        previous = frame
        value = offset + (frame - first) * dst / src
        expected.append(str(value))
        if measured != value:
            issues.append(f'events[{i}]:drift={measured - value}')
    return {'expected_frames': expected, 'delta_mm': str(delta), 'issues': issues}


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(2)
    try:
        path = sys.argv[1]
        raw = sys.stdin.buffer.read() if path == '-' else Path(path).read_bytes()
        result = compare(json.loads(raw.decode('utf-8-sig'), parse_float=str))
    except (ValueError, ZeroDivisionError, OSError) as exc:
        print(json.dumps({'error': str(exc)}))
        sys.exit(2)
    print(json.dumps(result))
    sys.exit(int(bool(result['issues'])))
