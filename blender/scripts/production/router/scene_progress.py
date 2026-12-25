"""Read-only reconciliation; a separate, explicit Router visual approval operation."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import router_state
import validate_public_artifacts as public
if str(HERE.parent/'reference-reconstruction') not in sys.path:
    sys.path.insert(0, str(HERE.parent/'reference-reconstruction'))
import scene_baseline

# source modeling stage -> (visual pause, reference requirement, validator stage,
#                          next modeling stage, next coarse stage, next visual gate)
EDGES = {
    'blockout': ('blockout', 'R1', 'blockout', 'topology_construction', 'primary_surface', 'primary_surface'),
    'transition_forms': ('primary_surface', 'R2', 'primary_surface', 'functional_parts', 'secondary', 'none'),
    'systems': ('systems', 'R2', 'primary_surface', 'surfacing', 'secondary', 'none'),
    'final': ('final', 'R4', 'final', 'final', 'final', 'final'),
}
STATE = 'stage_state.json'
ERRORS = (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, subprocess.SubprocessError)
ADOPTION_FIELDS = {'task', 'adopted', 'adopted_blend', 'current', 'current_blend', '任务', '采用',
                   '采用版', '采用工程', '当前采用', '当前采用版', '当前采用工程', '当前工程', '主工程'}


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs), 'duplicate_key')
    return result


def _read(path):
    value = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=_unique)
    _require(isinstance(value, dict), 'expected_object:' + str(path))
    return value


def _hash(path):
    h = hashlib.sha256()
    _require(path.is_file() and path.stat().st_size > 0, 'missing_or_empty:' + str(path))
    with path.open('rb') as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _failure(error):
    return dict(status='FAIL', errors=[str(error)], warnings=[])


def _adoption_matches(text, anchor, blend, stage):
    """Locate the original field, not a filename substring supplied as the excerpt."""
    if text.count(anchor) != 1 or blend.name not in anchor:
        return False
    line = next((line for line in text.splitlines() if anchor in line), '')
    if len(re.findall(r'\.blend(?![a-z_])', line, flags=re.IGNORECASE)) != 1:
        return False
    # Don't discard arbitrary labels or neighbouring cells: these may mark an old version.
    field = line.strip()
    if '|' in field:
        cells = [s.strip() for s in field.removeprefix('|').removesuffix('|').split('|')]
        if len(cells) == 3 and cells[-1] == stage:
            cells.pop()
        if len(cells) != 2 or cells[0].casefold() not in ADOPTION_FIELDS:
            return False
        field = cells[1]
    else:
        named = re.match(r'^(?:[-*+]\s+)?([^:：=/\\]+)[:：=]\s*(.+)$', field)
        if named and named[1].strip().casefold() in ADOPTION_FIELDS:
            field = named[2]
    field = field.removesuffix(f'({stage})').removesuffix(f'（{stage}）').rstrip()
    if len(field) >= 2 and field[0] in ('`', '"', "'") and field[-1] == field[0]:
        field = field[1:-1]
    if field == blend.name:
        return True
    # Only compare the in-text path lexically; don't open or follow it.
    return field.endswith(blend.name) and Path(os.path.normpath(Path.cwd() / field)) == blend


def review(data: dict) -> dict:
    """Compare the caller's explicit, adopted baseline with disk. Never advance."""
    try:
        root = Path(data['artifact_dir']).resolve(strict=True)
        state = _read(root / STATE)
        router_state.assert_router_owned(state)
        gate = _read(root / 'reference_gate.json')
        obs = _read(root / 'reference_observation.json')
        _require(gate['state_authority'] == STATE, 'not_router_owned')
        _require(all(x['schema_version'] == '1.0' for x in (state, gate, obs)), 'unsupported_schema')
        source = scene_baseline.primary_source(obs)
        stage = state['modeling_stage']
        expected = data['modeling_stage']
        _require(expected in public.MODELING_STAGES, 'unknown_expected_stage')
        blend = Path(data['adopted_blend']).resolve(strict=True)
        ref = Path(data['reference']).resolve(strict=True)
        _require(blend.suffix.lower() == '.blend', 'not_blend')
        text = Path(data['pipeline_state']).read_text(encoding='utf-8-sig')
        anchor = data['pipeline_anchor']
        _require(isinstance(anchor, str) and anchor.strip(), 'empty_pipeline_anchor')
        warnings = []
        errors = public.validate_artifact(STATE, state)
        if not _adoption_matches(text, anchor, blend, expected):
            warnings.append('pipeline_adoption_unverified')
        if _hash(blend) != data['blend_sha256']:
            warnings.append('adopted_blend_changed')
        if stage != expected:
            warnings.append('router_stage_mismatch')
        if (Path(source['path']).resolve() != ref or _hash(ref) != data['reference_sha256']
                or source.get('sha256') != data['reference_sha256']):
            warnings.append('reference_revision_outdated')
        allowed = {'analysis': ('R0',), 'blockout': ('R0', 'R1'), 'topology_construction': ('R1', 'R2'),
                   'structural_forms': ('R1', 'R2'), 'transition_forms': ('R1', 'R2'),
                   'functional_parts': ('R2',), 'surface_details': ('R2',), 'systems': ('R2',),
                   'surfacing': ('R2', 'R3'), 'lighting': ('R2', 'R3'), 'final': ('R3', 'R4')}
        if (gate['current_gate'] not in allowed.get(stage, ())
                or gate['gate_status'] not in {'open','provisional','waiting_for_user','passed','failed'}
                or (gate['gate_status'] == 'waiting_for_user' and state['gate_status'] != 'waiting_for_user')
                or (stage in EDGES and state['gate_status'] in {'waiting_for_user','passed'}
                    and (gate['current_gate'] != EDGES[stage][1] or gate['gate_status'] != 'passed'))):
            warnings.append('reference_gate_mismatch')
        if (gate['unresolved_blockers'] or gate['gate_status'] == 'failed' or state['gate_status'] == 'failed'
                or state['rollback']['required'] or state['project_disposition']['status'] != 'active'
                or (state['mutations_blocked'] and stage != 'analysis')):
            errors.append('production_blocked')
        if (root / '.scene-progress.pending').exists():
            warnings.append('interrupted_or_concurrent_advance')
        return dict(status='FAIL' if errors else 'REVIEW_REQUIRED' if warnings else 'PASS',
                    errors=errors, warnings=warnings, modeling_stage=stage, expected_stage=expected,
                    gate=gate['current_gate'], gate_status=gate['gate_status'], router_status=state['gate_status'],
                    adopted_blend=str(blend), reference=str(ref))
    except ERRORS as exc:
        return _failure(exc)


def _validate(script, root, *args):
    command = [sys.executable, '-B', '-X', 'utf8', str(script), '--artifact-dir', str(root), *args]
    run = subprocess.run(command, capture_output=True, encoding='utf-8', timeout=60)
    _require(run.stdout.strip(), run.stderr[-500:] or 'validator_unavailable')
    report = json.loads(run.stdout)
    _require(run.returncode == 0 and report['status'] == 'PASS',
             f"{script.name}:{report.get('errors', [])[:4]}:{report.get('warnings', [])[:4]}")


def _binding(paths):
    content = {str(p): _hash(p) for p in paths}
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def _candidate(data):
    summary = review(data)
    _require(summary['status'] == 'PASS', str(summary['errors'] + summary['warnings']))
    root = Path(data['artifact_dir']).resolve(strict=True)
    names = set(public.REQUIRED) | set(public.REFERENCE_REQUIRED)
    paths = {root / name for name in names}
    _require(not any(p.is_symlink() for p in paths), 'linked_artifact')
    paths.update(Path(data[key]).resolve() for key in ('pipeline_state', 'adopted_blend', 'reference'))
    initial = _binding(paths)
    payload = {name: _read(root / name) for name in names}
    state, gate = payload[STATE], payload['reference_gate.json']
    if scene_baseline.active(payload['reference_observation.json']) or 'scene_review' in gate:
        candidate = gate.get('scene_review', {}).get('candidate', {})
        _require(candidate.get('sha256') == data['blend_sha256'] and
                 Path(candidate['path']).resolve() == Path(data['adopted_blend']).resolve(),
                 'scene_review_candidate_mismatch')
    stage = state['modeling_stage']
    _require(stage in EDGES, 'not_visual_boundary')
    visual, required, check_stage, target, coarse, next_visual = EDGES[stage]
    _require('reference_locked_reconstruction' in payload['task_route.json']['classes'], 'not_reference_locked')
    _require(state['visual_gate'] == visual and state['gate_status'] == 'waiting_for_user'
             and state['mutations_blocked'] is False and state['analysis_gate_status'] == 'passed', 'not_awaiting_visual_approval')
    _require(gate['current_gate'] == required and gate['gate_status'] == 'passed'
             and gate['project_disposition']['status'] == 'active', 'reference_not_passed')
    _require(not state['topology_rollback_strikes'] and not state['local_repair_requests']
             and 'failed' not in state['form_gates'].values() and state['topology_gate_status'] != 'failed', 'pending_repair')
    _require(not payload['lighting_plan.json']['unresolved_blockers'], 'lighting_blocked')
    _require(payload['production_analysis.json']['protected_scope']['status'] == 'passed', 'protected_scope_unverified')
    _require(any(p['role'] == 'primary_form' for p in payload['construction_graph.json']['parts']), 'primary_form_missing')
    _require(not any(p['critical'] and p['part_id'] in state['part_progress']['paused']
                     for p in payload['part_review_scores.json']['parts']), 'critical_part_paused')
    if stage == 'systems':
        _require(data.get('visible_systems') is True, 'visible_systems_required')
    score = gate['blockout_scoring']
    decision = gate['router_decision']
    attempt = score['history'][-1]
    _require(decision['applied'] is True and decision['owner'] == router_state.ROUTER_OWNER
             and decision['attempt_id'] == attempt['attempt_id'] and not attempt['critical_directional_failure']
             and score['current_score'] == attempt['score'] and any(
                 r.get('type') == 'blockout_score' and r.get('attempt_id') == attempt['attempt_id']
                 and r.get('action') == 'continue_r1_checks' and r.get('score') == attempt['score']
                 for r in state['router_decisions']), 'unapplied_score')
    report = payload['validation_report.json']
    _require(report['generator'] == 'blender-geometry-validation/scripts/validate_scene.py'
             and report['manual_status_override_allowed'] is False and report['overall_status'] == 'PASS'
             and report['modeling_stage'] == stage and report['rollback']['required'] is False
             and all(report[key] == [] for key in ('not_evaluated','failures','warnings','topology_rollback_strikes')), 'technical_blocker')
    checks = report['checks']
    _require(any(c['id'] == 'production_stage' and c['evidence']['modeling_stage'] == stage for c in checks)
             and any(c['id'].startswith('mesh_') for c in checks)
             and all(c['status'] == 'PASS' and c['evidence'] for c in checks), 'technical_checks_missing')
    if stage == 'systems':
        _require(any(c['id'].startswith(('simulation_part_', 'procedural_part_')) for c in checks), 'system_check_missing')
    for records in (checks, gate['checks']):
        _require(len({c['id'] for c in records}) == len(records), 'duplicate_check')
    generated = dt.datetime.fromisoformat(report['generated_at'])
    _require(generated.tzinfo and generated <= dt.datetime.now(dt.timezone.utc)
             and generated.timestamp() >= max(Path(data[key]).stat().st_mtime for key in ('reference','adopted_blend')), 'stale_technical_report')
    evidence = list(gate['evidence_paths']) + attempt['evidence']
    for c in gate['checks']:
        if c['status'] == 'passed':
            _require(isinstance(c['evidence'], list) and c['evidence'], 'evidence_paths_required')
            evidence.extend(c['evidence'])
    evidence.extend(v['path'] for v in payload['spatial_hypothesis.json']['blockout_views'])
    evidence.extend(v for v in state['review_evidence'].values() if v)
    evidence.extend(x['path'] for x in payload['reference_observation.json']['reference_files'])
    evidence.extend(p['topology_evidence']['wireframe'] for p in payload['construction_graph.json']['parts'] if p.get('topology_status') == 'passed')
    _require(_binding(paths) == initial, 'inputs_changed')
    paths.update(Path(x).resolve(strict=True) for x in evidence)
    binding = _binding(paths)
    _validate(HERE/'validate_public_artifacts.py', root)
    _validate(HERE.parent/'reference-reconstruction/validate_reference_artifacts.py', root, '--stage', check_stage,
              '--construction-graph', str(root/'construction_graph.json'))
    state.update(current_stage=coarse, modeling_stage=target, visual_gate=next_visual,
                 gate_status='passed' if stage == 'final' else 'open',
                 allowed_operations=[] if stage == 'final' else [f'task-owned {target} only; preserve paused parts'])
    # Validate the hypothetical next state without publishing a partial transition.
    with tempfile.TemporaryDirectory(prefix='router-candidate-') as tmp:
        for name, content in payload.items():
            (Path(tmp)/name).write_text(json.dumps(content, allow_nan=False), encoding='utf-8')
        _validate(HERE/'validate_public_artifacts.py', Path(tmp))
    _require(_binding(paths) == binding, 'stale_review')
    challenge = f'APPROVE {stage} -> {target if stage != "final" else "final:passed"} {binding}'
    return state, paths, dict(status='PASS', errors=[], warnings=[], challenge=challenge, binding=binding, target=target)


def prepare(data):
    try:
        return _candidate(data)[2]
    except ERRORS as exc:
        return _failure(exc)


def advance(data, approval, *, confirm=False):
    try:
        _require(confirm is True and approval.get('role') == 'user' and isinstance(approval.get('message_id'), str)
                 and approval['message_id'].strip(), 'explicit_user_approval_required')
        state, paths, report = _candidate(data)
        _require(approval['content'] == report['challenge'], 'wrong_or_stale_approval')
        _require(not any(r.get('message_id') == approval['message_id'] for r in state['router_decisions']), 'approval_replayed')
        state['router_decisions'].append(dict(type='visual_approval', message_id=approval['message_id'],
              content=approval['content'], adopted_blend=str(Path(data['adopted_blend']).resolve()),
              blend_sha256=data['blend_sha256'], reference_sha256=data['reference_sha256'],
              applied_at=dt.datetime.now(dt.timezone.utc).isoformat()))
        root = Path(data['artifact_dir']).resolve(strict=True)
        pending = root / '.scene-progress.pending'
        # Exclusive create is both a writer guard and a fail-closed crash marker.
        with pending.open('x', encoding='utf-8') as stream:
            json.dump(state, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        _require(_binding(paths) == report['binding'], 'stale_precommit')
        os.replace(pending, root / STATE)
        return dict(status='PASS', errors=[], warnings=[], applied=True, modeling_stage=report['target'])
    except ERRORS as exc:
        return _failure(exc)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['review', 'prepare', 'advance'])
    parser.add_argument('request', type=Path)
    parser.add_argument('--approval', type=Path)
    parser.add_argument('--confirm-user-approval', action='store_true')
    args = parser.parse_args()
    try:
        data = _read(args.request)
        if args.action == 'advance':
            _require(args.approval and args.confirm_user_approval, 'explicit_user_approval_required')
            result = advance(data, _read(args.approval), confirm=True)
        else:
            result = (review if args.action == 'review' else prepare)(data)
    except ERRORS as exc:
        result = _failure(exc)
    print(json.dumps(result, ensure_ascii=True))
    return int(result['status'] != 'PASS')


if __name__ == '__main__':
    raise SystemExit(main())
