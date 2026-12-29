"""Read-only scene review. No DCC launch, state mutations, or visual approvals."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import scene_baseline as baseline


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('duplicate_json_key')
    return obj


def _load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=_unique)


def _status(errors, warnings):
    return 'FAIL' if errors else 'REVIEW_REQUIRED' if warnings else 'PASS'


def run(action, data):
    if action == 'status':
        sys.path.insert(0, str(HERE.parent/'router'))
        import scene_progress as module
    elif action == 'baseline':
        module = baseline
    elif action == 'semantics':
        import scene_semantics as module
    elif action == 'orientation':
        import scene_orientation as module
    elif action == 'selection':
        from scene_families import region_targets
        targets = region_targets(data['capture'],data['region'])
        return dict(status='REVIEW_REQUIRED',errors=[],warnings=['confirm_sampled_ids'],
                    proposed_targets=targets, selected_count=len(targets))
    elif action == 'impact':
        import scene_impact as module
        if 'before' in data or 'after' in data:
            from scene_semantics import changes
            data = dict(data, changes=[*data.get('changes', []), *changes(data['before'], data['after'])])
    elif action == 'optics':
        import scene_optics as module
    elif action == 'dependencies':
        import scene_dependencies as module
    elif action == 'motion_roots':
        import scene_motion_roots as module
    else:
        raise ValueError('unknown_action')
    return module.review(data)


def _file(record, suffix=None):
    path = Path(record['path'])
    return (path.is_file() and (not suffix or path.suffix.lower() == suffix)
            and path.stat().st_size > 0 and baseline.file_digest(path) == record['sha256'])


def _frame_png(record, size, *, distinct_from=None):
    """Check PNG integrity and decoding. Pixel differences do not prove annotation quality."""
    from PIL import Image, ImageChops
    try:
        with Path(record['path']).open('rb') as stream:
            # Pillow's verify() stops at IEND without checking its trailing CRC.
            stream.seek(-12, 2)
            if stream.read(12) != bytes.fromhex('00000000 49454e44 ae426082'):
                return False
            stream.seek(0)
            with Image.open(stream, formats=['PNG']) as image:
                if list(image.size) != size or image.is_animated:
                    return False
                image.verify()
            # verify() checks chunk integrity, not whether the pixel data decompresses.
            stream.seek(0)
            with Image.open(stream, formats=['PNG']) as image:
                image.load()
                if distinct_from is None:
                    return True
                with Image.open(distinct_from['path']) as original:
                    diff = ImageChops.difference(image.convert('RGBA'), original.convert('RGBA'))
                    return any(high for _, high in diff.getextrema())
    except (OSError, ValueError, SyntaxError, EOFError, Image.DecompressionBombError):
        return False


def bound_review(observation, camera, gate):
    """Recompute current evidence; never trust the status of an earlier run."""
    errors, warnings, details = [], [], {}
    try:
        base = details['baseline'] = baseline.review(observation)
        errors.extend(base['errors'])
        warnings.extend(base['warnings'])
        pack = gate.get('scene_review')
        if not isinstance(pack, dict):
            raise ValueError('missing:scene_review')
        if set(pack) - {'baseline_sha256', 'camera_revision', 'candidate', 'orientation', 'no_stable_lines',
                        'semantics', 'impact', 'optics', 'dependencies'}:
            errors.append('unknown_scene_check')
        stage = gate['current_gate']
        if stage not in ('R1', 'R2', 'R3', 'R4'):
            raise ValueError('expected_R1_to_R4')
        if pack.get('baseline_sha256') != base['baseline_sha256']:
            errors.append('stale_baseline')
        if type(pack.get('camera_revision')) is not int or pack['camera_revision'] != camera['revision']:
            errors.append('stale_camera')
        if not _file(pack['candidate'], '.blend'):
            errors.append('stale_candidate')
        primary = baseline.primary_source(observation)
        size = [primary['width'], primary['height']]
        if size != camera['reference_size']:
            errors.append('camera_reference_size_mismatch')
        orientation = pack.get('orientation')
        if orientation is None:
            # Unstructured scenery need not invent lines. Require alternate measured evidence.
            alt = pack.get('no_stable_lines', {})
            evidence = alt.get('evidence', {'path': ''})
            if not baseline.text(alt.get('reason')) or not _file(evidence, '.png'):
                errors.append('missing:orientation')
            elif not _frame_png(evidence, size, distinct_from=primary):
                errors.append('invalid_orientation_annotation')
        elif orientation.get('reference_id') != primary['id'] or orientation.get('size') != size:
            errors.append('orientation_reference_mismatch')
        sem = pack.get('semantics', {})
        if sem.get('stage') != stage:
            errors.append('semantic_stage_mismatch')
        required = {o['id'] for o in observation['observations'] if o.get('production_domain') == 'geometry'
                    and (o.get('priority') == 'P0' or o.get('optical_causes'))}
        regions = baseline.index(sem.get('regions', []), 'region')
        if not required.issubset(regions):
            errors.append('semantic_scope_mismatch')
        optics = pack.get('optics', {})
        if stage != 'R1':
            if 'impact' not in pack:
                errors.append('missing:impact')
            else:
                visible = {k for r in regions.values() for k in r['objects']}
                measured = {edge[end] for edge in pack['impact'].get('relationships', [])
                            if edge['type'] in {'ATTACHED_TO','SUPPORTED_BY','RESTING_ON','CLEARANCE_FROM'}
                            for end in ('subject','target')}
                if not visible.intersection(measured):
                    errors.append('impact_scope_mismatch')
            if stage == 'R2':
                image = sem.get('technical', {}).get('image', {'path': ''})
                if not _file(image, '.png'):
                    errors.append('missing:technical_image')
                elif not _frame_png(image, size):
                    errors.append('technical_image_mismatch')
        if stage in ('R3', 'R4'):
            if 'views' not in optics:
                errors.append('missing:views')
            else:
                technical = optics['views']['technical']
                if technical['sha256'] != sem['technical']['image']['sha256'] or not Path(
                        technical['path']).samefile(sem['technical']['image']['path']):
                    errors.append('technical_image_mismatch')
                if orientation and technical['frame'] != orientation['capture']['frame']:
                    errors.append('capture_frame_mismatch')
        if stage == 'R4':
            if 'reuse' not in optics:
                errors.append('missing:reuse')
            elif optics['reuse']['source']['sha256'] != pack['candidate']['sha256']:
                errors.append('reuse_candidate_mismatch')
        for name in ('orientation', 'semantics', 'impact', 'optics', 'dependencies'):
            if name not in pack:
                continue
            report = details[name] = run(name, pack[name])
            errors.extend(name + ':' + e for e in report['errors'])
            warnings.extend(name + ':' + w for w in report['warnings'])
            if name == 'optics' and 'views' in report:
                if [report['views'][k] for k in ('width', 'height')] != size:
                    errors.append('view_size_mismatch')
    except (KeyError, TypeError, ValueError, AttributeError, ImportError, OSError, ArithmeticError, SyntaxError) as exc:
        errors.append('invalid_scene_review:' + str(exc))
    return dict(status=_status(errors, warnings), errors=errors, warnings=warnings, details=details)


def summary(result):
    output = {'status': result['status']}
    for label in ('errors', 'warnings'):
        output[label] = [str(x)[:160] for x in result[label][:5]]
        output[label[:-1] + '_count'] = len(result[label])
    for label in ('baseline_sha256', 'previous_digest', 'diagnosis', 'modeling_stage', 'gate', 'inventory_count',
                  'case_count', 'runs', 'changed_count', 'group_count', 'counts', 'unique_paths', 'production_ready',
                  'selected_count'):
        if label in result:
            output[label] = result[label]
    if 'cases' in result:
        output['matched'] = sum(row['matched'] for row in result['cases'].values())
        output['observed_cases'] = result['observed_cases']
    if 'regression' in result and 'alerts' in result['regression']:
        output['regional_alerts'] = [s[:80] for s in result['regression']['alerts'][:5]]
    if 'family_review' in result:
        for k in ('review_count','candidate_source_count','source_count','candidate_count','selected_count'):
            if k in result['family_review']:
                output[k] = result['family_review'][k]
    for key in ('measurements','unmeasured','removed','reparented','compensated','other_changes'):
        if key in result:
            output[key+'_count'] = len(result[key])
    for label in ('affected_objects', 'similar_objects', 'unclassified', 'stale_evidence', 'added', 'not_observed', 'changed',
                  'pending_relations', 'pending_objects', 'pending_evidence'):
        if label in result:
            output[label + '_count'] = len(result[label])
    if 'details' in result:
        output['checks'] = {k: row['status'] for k, row in result['details'].items()}
    output['scope'] = ('expected diagnostic outcomes only; not production approval' if 'cases' in result
                       else 'requested checks only; --full for details; no stage or visual approval')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['baseline','orientation','semantics','impact','optics','status','bound',
                                           'dependencies','motion_roots','selection','replay'])
    parser.add_argument('input', type=Path, help='JSON file, or the analysis directory for bound')
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    try:
        if args.action == 'replay':
            from scene_replay import review
            result = review(_load(args.input), args.input.resolve(strict=True).parent, run, _load)
        elif args.action == 'bound':
            result = bound_review(*(_load(args.input / (name + '.json')) for name in
                                    ('reference_observation', 'camera_match', 'reference_gate')))
        else:
            result = run(args.action, _load(args.input))
        print(json.dumps(result if args.full else summary(result), allow_nan=False))
    except (OSError, KeyError, ValueError, TypeError, AttributeError, ImportError, ArithmeticError, IndexError, RecursionError) as exc:
        print(json.dumps(summary(dict(status='FAIL', errors=[str(exc)], warnings=[]))))
        return 1
    return {'PASS': 0, 'FAIL': 1, 'REVIEW_REQUIRED': 2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
