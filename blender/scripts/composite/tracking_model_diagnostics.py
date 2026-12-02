"""Compare image-motion models on fixed held-out feature identities.

Input --observations: {size:[W,H], frame_range:[first,last], tracks:[
 {name:unique_id, observations:[[source_frame,x_top,y_top],...]}]}.
--plan: {reference_frame:int, regions:[{id:str,roi:[x0,y0,x1,y1]}]}.
All models are image-layer diagnostics, never calibrated physical cameras.
"""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np
from tracking_contract import sha256, write_json, heldout_feature as test_identity

MODELS = ('identity', 'similarity', 'affine', 'homography')
DEFAULT_GATE = {'min_train': 12, 'min_test': 8, 'min_spread': .08,
                'median_px': 2., 'p95_px': 5.}


def transform(points, matrix):
    points = np.asarray(points, float)
    h = np.c_[points, np.ones(len(points))] @ np.asarray(matrix, float).T
    if not np.isfinite(h).all() or np.any(abs(h[:, 2]) < 1e-10):
        raise ValueError('nonfinite or infinite projection')
    return h[:, :2] / h[:, 2:]


def fit_model(model, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if model not in MODELS or a.shape != b.shape or a.ndim != 2 or a.shape[1] != 2:
        raise ValueError('unknown model or invalid correspondence shape')
    if len(a) < 4 or not np.isfinite([a, b]).all():
        raise ValueError('need >=4 finite training pairs')
    if np.linalg.matrix_rank(a - a.mean(axis=0)) < 2:
        raise ValueError('collinear training support')
    cv2.setRNGSeed(0)
    if model == 'identity':
        matrix, mask = np.eye(3), np.ones((len(a), 1), np.uint8)
    elif model == 'similarity':
        matrix, mask = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC,
                    ransacReprojThreshold=3., maxIters=3000, confidence=.995, refineIters=10)
    elif model == 'affine':
        matrix, mask = cv2.estimateAffine2D(a, b, method=cv2.RANSAC,
                    ransacReprojThreshold=3., maxIters=3000, confidence=.995, refineIters=10)
    else:
        matrix, mask = cv2.findHomography(a, b, cv2.RANSAC, 3., maxIters=3000, confidence=.995)
    if matrix is None or mask is None or not np.isfinite(matrix).all():
        raise ValueError('training fit failed')
    if matrix.shape == (2, 3):
        matrix = np.vstack([matrix, [0., 0., 1.]])
    if abs(np.linalg.det(matrix)) < 1e-12:
        raise ValueError('singular image transform')
    return matrix, mask.ravel().astype(bool)


def score_model(model, a, b, is_test, roi, gate=None):
    """Fit ONLY training points; score every raw held-out correspondence."""
    gate = dict(DEFAULT_GATE if gate is None else gate)
    a, b, is_test = np.asarray(a, float), np.asarray(b, float), np.asarray(is_test, bool)
    if a.shape != b.shape or a.shape != (len(is_test), 2) or not np.isfinite([a, b]).all():
        raise ValueError('finite pairs and matching fixed partitions required')
    if sum(~is_test) < gate['min_train'] or sum(is_test) < gate['min_test']:
        raise ValueError('insufficient train/test support')
    matrix, kept = fit_model(model, a[~is_test], b[~is_test])
    error = np.linalg.norm(transform(a[is_test], matrix) - b[is_test], axis=1)
    area = (roi[2]-roi[0])*(roi[3]-roi[1])
    spread = float(cv2.contourArea(cv2.convexHull(a[is_test].astype(np.float32)))/area)
    median, p95 = float(np.median(error)), float(np.percentile(error, 95))
    passed = bool(sum(kept) >= gate['min_train'] and spread >= gate['min_spread']
                  and median <= gate['median_px'] and p95 <= gate['p95_px'])
    return {'matrix': matrix.tolist(), 'train_n': int(sum(~is_test)),
            'train_inliers': int(sum(kept)), 'test_n': int(sum(is_test)),
            'test_spread_fraction': spread, 'test_median_px': median,
            'test_p95_px': p95, 'test_errors_px': error.tolist(), 'passed': passed}


def validate_observations(data):
    W, H = data['size']; first, last = data['frame_range']
    if W <= 0 or H <= 0 or not 1 <= first <= last:
        raise ValueError('positive size and 1-based inclusive frame range required')
    seen = set(); tracks = []
    for track in data['tracks']:
        name = track['name']
        if not isinstance(name, str) or not name or name in seen:
            raise ValueError('unique nonempty track names required')
        seen.add(name); observations = {}
        for row in track['observations']:
            frame, x, y = row
            if int(frame) != frame or not first <= frame <= last or frame in observations:
                raise ValueError('duplicate or out-of-range source frame')
            if not np.isfinite([x, y]).all():
                raise ValueError('nonfinite observation')
            observations[int(frame)] = [float(x), float(y)]
        tracks.append({'name': name, 'xy': observations, 'is_test': test_identity(name)})
    return tracks


def diagnose(data, plan):
    tracks = validate_observations(data); W, H = data['size']; first, last = data['frame_range']
    reference = plan['reference_frame']
    if not first <= reference <= last:
        raise ValueError('reference frame outside observations')
    ids = [r['id'] for r in plan['regions']]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError('nonempty unique region IDs required')
    overrides=plan.get('gate', {})
    if set(overrides)-set(DEFAULT_GATE):raise ValueError('unknown gate field')
    gate = dict(DEFAULT_GATE, **overrides); results = []
    if (not all(np.isfinite(v) for v in gate.values())
            or any(gate[k]<4 or int(gate[k])!=gate[k] for k in ('min_train','min_test'))
            or not 0<gate['min_spread']<=1 or not 0<gate['median_px']<=gate['p95_px']):
        raise ValueError('invalid diagnostic gate')
    for region in plan['regions']:
        roi = region['roi']; x0,y0,x1,y1 = roi
        if not 0 <= x0 < x1 <= W or not 0 <= y0 < y1 <= H:
            raise ValueError('invalid reference ROI')
        selected = [t for t in tracks if reference in t['xy'] and
                    x0 <= t['xy'][reference][0] <= x1 and y0 <= t['xy'][reference][1] <= y1]
        rows = []
        for frame in range(first, last+1):
            if frame == reference:
                rows.append({'frame':frame,'role':'reference_gauge','independent':False});continue
            paired = [t for t in selected if frame in t['xy']]
            a = np.array([t['xy'][reference] for t in paired]).reshape(-1,2)
            b = np.array([t['xy'][frame] for t in paired]).reshape(-1,2)
            test = np.array([t['is_test'] for t in paired], bool)
            row = {'frame':frame, 'role':'check', 'matches':[
                {'id':t['name'],'a':t['xy'][reference],'b':t['xy'][frame],'is_test':t['is_test']} for t in paired], 'models':{}}
            for model in MODELS:
                try:row['models'][model] = score_model(model,a,b,test,roi,gate)
                except ValueError as exc:row['models'][model] = {'passed':False,'error':str(exc)}
            rows.append(row)
        summaries = {}
        for model in MODELS:
            checks = [r for r in rows if r['role']=='check']
            passed = [r['frame'] for r in checks if r['models'][model]['passed']]
            scored = [r['models'][model] for r in checks if 'test_p95_px' in r['models'][model]]
            summaries[model] = {'checked_frames':len(checks),'scored_frames':len(scored),
                'passed_frames':passed,'failed_frames':[r['frame'] for r in checks if r['frame'] not in passed],
                'pass_pct':100*len(passed)/max(1,len(checks)), 'all_check_frames_passed':len(passed)==len(checks),
                'frame_median_error_p95_px':float(np.percentile([r['test_median_px'] for r in scored],95)) if scored else None,
                'frame_p95_error_p95_px':float(np.percentile([r['test_p95_px'] for r in scored],95)) if scored else None}
        results.append({'region':region,'reference_tracks':len(selected),'summary':summaries,'rows':rows})
    return {'schema':'tracking-image-model-diagnostics-v1','size':data['size'],'frame_range':[first,last],
            'reference_frame':reference,'gate':gate,'results':results,'production_ready':False,
            'partition':'SHA256(track identity) mod 4; assigned before fitting, stable across all frames/regions',
            'limits':'Input correspondence identities are not physical truth. ROIs need semantic review; tests never filtered by a fitted model. Same developed clips are not blind validation. No 3D, metric scale, product height or occlusion approval.'}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('observations','plan','outdir'):ap.add_argument('--'+name,required=True)
    a=ap.parse_args(); out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError('empty diagnostic output required')
    hashes={str(Path(p).resolve()):sha256(p) for p in (a.observations,a.plan)}
    data=json.loads(Path(a.observations).read_text(encoding='utf-8'))
    plan=json.loads(Path(a.plan).read_text(encoding='utf-8'))
    result=diagnose(data,plan)
    for p,h in hashes.items():
        if sha256(p)!=h:raise ValueError('input changed')
    out.mkdir(parents=True,exist_ok=True)
    result.update(input_sha256=hashes,script_sha256=sha256(__file__))
    write_json(out/'diagnostics.json',result)
    print(out/'diagnostics.json',flush=True)

if __name__=='__main__':main()
