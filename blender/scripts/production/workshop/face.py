"""Check isolated facial displacements and signed gaps in combined poses, offline."""

import argparse
import json
import math
from pathlib import Path
import sys


def number(value, field):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f'{field}: expected a finite number')
    return value


def named(values, field, *, allow_empty=False):
    if not isinstance(values, dict) or (not values and not allow_empty):
        raise ValueError(f'{field}: expected a named map')
    if any(not key.strip() for key in values):
        raise ValueError(f'{field}: blank name')
    return values


def check(data):
    named(data, 'input')
    targets = data['targets']
    if (not isinstance(targets, list) or not targets or
            any(not isinstance(t, str) or not t.strip() for t in targets) or
            len(set(targets)) != len(targets)):
        raise ValueError('targets: expected unique, nonempty names')
    eps = number(data['epsilon_mm'], 'epsilon_mm')
    if eps < 0:
        raise ValueError('epsilon_mm cannot be negative')
    deltas = named(data['deltas_mm'], 'deltas_mm', allow_empty=True)
    poses = named(data['poses'], 'poses')
    gaps = named(data['gaps_mm'], 'gaps_mm', allow_empty=True)
    issues = []
    count = 0
    for target in targets:
        if target not in deltas:
            issues.append({'code': 'missing_target', 'target': target})
            continue
        delta = number(deltas[target], f'deltas_mm.{target}')
        if delta < 0:
            raise ValueError(f'{target}: maximum displacement cannot be negative')
        if delta <= eps:
            issues.append({'code': 'empty_target', 'target': target, 'delta_mm': delta})

    for label, pose in poses.items():
        named(pose, label)
        weights = named(pose['weights'], f'{label}.weights')
        if len(weights) < 2 or not set(weights).issubset(targets):
            raise ValueError(f'{label}: combine two or more declared targets')
        for key, value in weights.items():
            if not 0 < number(value, f'{label}.{key}') <= 1:
                raise ValueError(f'{label}.{key}: weight must be in (0, 1]')
        observed = named(gaps.get(label, {}), label, allow_empty=True)
        for probe, bounds in named(pose['limits_mm'], f'{label}.limits_mm').items():
            count += 1
            if not isinstance(bounds, list) or len(bounds) != 2:
                raise ValueError(f'{label}.{probe}: expected [min, max]')
            lo, hi = (number(x, probe) for x in bounds)
            if lo > hi:
                raise ValueError(f'{label}.{probe}: reversed interval')
            if probe not in observed:
                issues.append({'code': 'missing_probe', 'pose': label, 'probe': probe})
                continue
            gap = number(observed[probe], f'{label}.{probe}')
            if not lo <= gap <= hi:
                issues.append({'code': 'gap_outside', 'pose': label, 'probe': probe,
                               'gap_mm': gap, 'limits_mm': bounds})
    return {'ok': not issues, 'issues': issues, 'target_count': len(targets),
            'pose_count': len(poses), 'required_probes': count}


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
