"""Reference identity and delta checks. No image-generation or decision authority."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re

SCENE_ROLES = {'FULL_SCENE', 'BACKGROUND_LAYER', 'FOREGROUND_LAYER'}
ROLES = SCENE_ROLES | {'OBJECT_REFERENCE', 'MATERIAL_REFERENCE', 'LIGHTING_REFERENCE',
                       'ANNOTATION', 'ALTERNATE_VIEW'}


def file_digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def digest(obs):
    # Do not hash a receipt into its own identity or require recursive history.
    content = {k: v for k, v in obs.items() if k not in {'previous', 'delta_review', 'generated_at'}}
    return hashlib.sha256(json.dumps(content, sort_keys=True, allow_nan=False,
                                     separators=(',', ':')).encode()).hexdigest()


def bbox_valid(b):
    return (isinstance(b, list) and len(b) == 4
            and all(type(v) in (int, float) and 0 <= v <= 1 and math.isfinite(v) for v in b)
            and b[2] > 0 and b[3] > 0 and b[0] + b[2] <= 1 and b[1] + b[3] <= 1)


def active(obs):
    return 'primary_id' in obs or 'reference_revision' in obs


def primary_source(obs):
    sources = obs.get('reference_files')
    if not isinstance(sources, list) or not sources or not all(isinstance(s, dict) for s in sources):
        raise ValueError('reference_files_empty')
    if not active(obs):
        return sources[0]  # Existing 1.0 records only.
    indexed = index(sources, 'source')
    if obs.get('primary_id') not in indexed:
        raise ValueError('primary_id_required')
    return indexed[obs['primary_id']]


def source_hints(path, image):
    hints = []
    if re.search(r'layer|background|foreground|mask|分层|背景|前景|遮罩', path.stem, re.I):
        hints.append('name')
    if 'A' in image.getbands() or 'transparency' in image.info:
        hints.append('alpha')
    return hints


def text(value):
    return isinstance(value, str) and bool(value.strip())


def index(rows, label):
    indexed = {}
    if not isinstance(rows, list):
        raise ValueError(f'{label}_list_required')
    for row in rows:
        if not isinstance(row, dict) or not text(row.get('id')) or row['id'] in indexed:
            raise ValueError(f'invalid_or_duplicate_{label}_id')
        indexed[row['id']] = row
    return indexed


def _delta(obs, entities, result):
    old = obs.get('previous')
    if old is None:
        if obs['reference_revision'] != 1 or 'delta_review' in obs:
            result['errors'].append('previous_baseline_required')
        return
    if not isinstance(old, dict) or not active(old) or type(old.get('reference_revision')) is not int:
        raise ValueError('invalid_previous_baseline')
    if obs['reference_revision'] != old['reference_revision'] + 1:
        result['errors'].append('revision_not_advanced')
    before = index(old['observations'], 'previous_observation')
    if not before:
        raise ValueError('empty_previous_observations')
    common = before.keys() & entities.keys()
    changed = {k for k in common if entities[k] != before[k]}
    added = entities.keys() - before.keys()
    unseen = before.keys() - entities.keys()
    previous = digest(old)
    target_changed = primary_source(old) != primary_source(obs)
    result.update(previous_digest=previous, primary_changed=target_changed, added=sorted(added),
                  changed=sorted(changed), not_observed=sorted(unseen))
    domains = set()
    for k in added | changed | unseen:
        for row in [entities.get(k), before.get(k)]:
            if row:
                domains.add(row.get('production_domain') or 'geometry')
    if 'geometry' in domains:
        domains.update(['lighting', 'occlusion', 'depth_of_field'])
    result['affected_domains'] = sorted(domains)
    receipt = obs.get('delta_review', {})
    if not isinstance(receipt, dict):
        raise ValueError('invalid_delta_review')
    preserve = receipt.get('preserve', [])
    affected = receipt.get('affected_domains', [])
    if not isinstance(preserve, list) or set(preserve) - (common - changed):
        result['errors'].append('preserve_conflict')
    if (not text(receipt.get('evidence')) or receipt.get('previous_digest') != previous
            or receipt.get('confirmed_digest') != result['baseline_sha256']
            or not isinstance(affected, list) or not affected or not all(map(text, affected))
            or not domains.issubset(affected)):
        result['warnings'].append('delta_review_required')


def review(data):
    result = {'errors': [], 'warnings': []}
    errors = result['errors']
    try:
        if not isinstance(data, dict) or not active(data):
            raise ValueError('explicit_baseline_required')
        primary = primary_source(data)
        if primary.get('role') not in SCENE_ROLES:
            errors.append('primary_role_conflict')
        if type(data.get('reference_revision')) is not int or data['reference_revision'] < 1:
            raise ValueError('invalid_reference_revision')
        result['baseline_sha256'] = digest(data)
        result['primary_id'] = data['primary_id']
        for item in data.get('uncertainty_register', []):
            if not isinstance(item, dict) or (item.get('impact') == 'blocking'
                    and item.get('status') not in {'resolved','accepted_variant'}):
                errors.append('unresolved_blocking_uncertainty')
                break
        if data.get('bbox_format') != 'xywh_normalized_top_left':
            errors.append('bbox_format_required')
        for source in data['reference_files']:
            key = source['id']
            if source.get('role') not in ROLES or not text(source.get('confirmation_evidence')):
                errors.append('reference_role_unconfirmed:' + key)
            path = Path(source['path'])
            if not path.is_file() or file_digest(path) != source.get('sha256'):
                errors.append('source_changed:' + key)
                continue
            hints = source.get('hints')
            try:
                from PIL import Image
            except ImportError:
                # Blender's bundled Python may not include Pillow; the file hash still binds the capture.
                if not isinstance(hints, list):
                    errors.append('source_hints_required:' + key)
            else:
                with Image.open(path) as im:
                    if im.size != (source.get('width'), source.get('height')):
                        errors.append('source_size_mismatch:' + key)
                    hints = source_hints(path, im)
            if hints and source.get('role') == 'FULL_SCENE' and not text(source.get('completeness_evidence')):
                result['warnings'].append('confirm_completeness:' + key)
        entities = index(data.get('observations'), 'observation')
        if not any(o.get('priority') == 'P0' for o in entities.values()):
            errors.append('p0_observations_empty')
        for key, row in entities.items():
            if (row.get('priority') == 'P0' or 'bbox_normalized' in row) and not bbox_valid(row.get('bbox_normalized')):
                errors.append('invalid_bbox:' + key)
            if row.get('priority') == 'P0' and not row.get('evidence'):
                errors.append('p0_evidence:' + key)
        _delta(data, entities, result)
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as exc:
        errors.append(str(exc))
    result['status'] = 'FAIL' if errors else 'REVIEW_REQUIRED' if result['warnings'] else 'PASS'
    return result
