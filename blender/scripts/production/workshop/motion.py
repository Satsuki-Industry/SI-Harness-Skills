"""Measure planted contact error and translation-loop seams from offline samples."""

import argparse
import json
import math
from pathlib import Path
import sys


def number(value, field, *, nonnegative=False):
    if type(value) not in (int, float) or not math.isfinite(value) or (nonnegative and value < 0):
        raise ValueError(f'{field}: expected a finite {"nonnegative " if nonnegative else ""}number')
    return value


def vector(value, field):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f'{field}: expected [x, y, z]')
    return tuple(number(x, field) for x in value)


def samples(track, field, size):
    rows = track[field]
    if not isinstance(rows, list) or len(rows) != size:
        raise ValueError(f'{track["name"]}.{field}: expected {size} consecutive samples')
    return [vector(v, field) for v in rows]


def displacement(a, b):
    return tuple(y - x for x, y in zip(a, b))


def check(data):
    if not isinstance(data, dict) or not set(data).issubset({'contacts', 'loops'}):
        raise ValueError('input must contain contacts or loops')
    issues, measurements = [], []
    for kind in ('contacts', 'loops'):
        tracks = data.get(kind, [])
        if not isinstance(tracks, list):
            raise ValueError(f'{kind}: expected list')
        for track in tracks:
            if not isinstance(track, dict):
                raise ValueError(f'{kind}: expected track object')
            name, frames = track['name'], track['frames']
            if not isinstance(name, str) or not name.strip():
                raise ValueError('track requires a name')
            if (not isinstance(frames, list) or len(frames) != 2 or
                    any(type(f) is not int for f in frames)):
                raise ValueError(f'{name}: frames must be [first, last]')
            first, last = frames
            size = last - first + 1
            if size < (2 if kind == 'contacts' else 3):
                raise ValueError(f'{name}: too few frames or reversed range')
            points = samples(track, 'points_mm', size)
            tolerance = number(track['tolerance_mm'], 'tolerance_mm', nonnegative=True)
            result = {'kind': kind, 'name': name, 'frames': frames}
            if kind == 'contacts':
                anchors = samples(track, 'anchors_mm', size)
                errors = [math.dist(p, a) for p, a in zip(points, anchors)]
                worst = max(range(size), key=errors.__getitem__)
                peak = number(errors[worst], 'contact error')
                result.update(frame=first + worst, peak_mm=peak)
                if peak > tolerance:
                    issues.append(dict(result, code='contact_drift', tolerance_mm=tolerance))
            else:
                travel = vector(track['travel_mm'], 'travel_mm')
                speed_tol = number(track['velocity_tol_mm_per_frame'], 'velocity_tol_mm_per_frame',
                                   nonnegative=True)
                position = math.dist(displacement(points[0], points[-1]), travel)
                velocity = math.dist(displacement(points[0], points[1]),
                                     displacement(points[-2], points[-1]))
                result.update(position_error_mm=number(position, 'loop position error'),
                              velocity_error_mm_per_frame=number(velocity, 'loop velocity error'))
                if position > tolerance:
                    issues.append(dict(result, code='loop_position', tolerance_mm=tolerance))
                if velocity > speed_tol:
                    issues.append(dict(result, code='loop_velocity', velocity_tol_mm_per_frame=speed_tol))
            measurements.append(result)
    if not measurements:
        raise ValueError('at least one contact or loop is required')
    return {'ok': not issues, 'issues': issues, 'measurements': measurements}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', help='UTF-8 JSON file or - for stdin')
    path = parser.parse_args().input
    try:
        raw = sys.stdin.buffer.read() if path == '-' else Path(path).read_bytes()
        report = check(json.loads(raw.decode('utf-8-sig')))
    except (ValueError, KeyError, OSError, OverflowError) as exc:
        print(json.dumps({'ok': False, 'issues': [{'code': 'invalid_input', 'detail': str(exc)}]}))
        return 2
    print(json.dumps(report, allow_nan=False))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
