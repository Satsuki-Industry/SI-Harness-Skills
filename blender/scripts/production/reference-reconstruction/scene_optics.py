"""Read-only thin-lens prediction, capture comparison and scene reuse evidence checks."""
import importlib.util
import json
import math
from pathlib import Path


def _workshop(name):
    path = Path(__file__).resolve().parents[1] / 'workshop' / (name + '.py')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


handoff = _workshop('handoff')
lookdev = _workshop('lookdev')


def require(ok, issue):
    if not ok:
        raise ValueError(issue)


def number(x, label, low=0, high=math.inf):
    require(type(x) in (int, float) and math.isfinite(x) and low <= x <= high, label)
    return x


def focus(plan, errors, warnings):
    f, distance, aperture, width = (number(plan[key], key) for key in
                                    ('lens_mm', 'focus_m', 'f_stop', 'sensor_width_mm'))
    distance *= 1000
    pixels = plan['width_px']
    require(0 < f < distance and aperture and width and type(pixels) is int and pixels > 0, 'lens settings')
    targets = plan['targets']
    require(isinstance(targets, dict) and targets, 'targets')
    result = {}
    intervals = []
    for key, target in targets.items():
        require(handoff.text(key) and isinstance(target, list) and len(target) == 3, 'target')
        depth, low, high = [number(value, key) for value in target]
        z = depth * 1000
        require(z > f and low <= high, key + ': depth/range')
        # Thin lens: absolute blur-circle diameter on the focused sensor plane.
        blur = number(f*f * abs(z-distance) / (aperture*z*(distance-f)) * pixels / width, key)
        result[key] = blur
        for other, other_z, a, b in intervals:
            if z == other_z and (b < low or high < a):
                errors.append(f'{key}/{other}: incompatible blur at same depth')
        intervals.append((key, z, low, high))
        if not low <= blur <= high:
            warnings.append(f'{key}: predicted blur outside target')
    return result


def verified(row, role='capture'):
    path = Path(row['path']).absolute()
    try:
        handoff.evidence(path.parent.resolve(strict=True), dict(path=path.name, sha256=row['sha256']), role)
    except ValueError as exc:
        raise ValueError(f'{role} sha256/file: {exc}') from exc
    return path


def capture(row, disabled):
    require(type(row['frame']) is int and type(row['dof']) is bool, 'frame/dof')
    require(row['disabled'] == disabled, 'disabled')
    for key in ('camera', 'geometry', 'render', 'look'):
        require(handoff.text(row[key]), key)
    return verified(row)


def match(a, b, *extra):
    for key in ('frame', 'camera', 'render', *extra):
        require(a[key] == b[key], key + ' mismatch')


def views(rows, errors, warnings):
    clay, tech, beauty = (rows[k] for k in ('clay', 'technical', 'beauty'))
    require(clay['dof'] is False and tech['dof'] is False and
            (beauty['dof'] is True or handoff.text(beauty.get('no_dof_reason'))), 'dof')
    require(clay['look'] == 'clay' and tech['look'] != 'clay', 'look')
    match(clay, tech, 'geometry')
    match(tech, beauty, 'geometry', 'look')
    paths = [capture(row, []) for row in (clay, tech, beauty)]
    require(not any(a.samefile(b) for i, a in enumerate(paths) for b in paths[:i]), 'reused view')
    require(clay['sha256'] not in (tech['sha256'], beauty['sha256']) and
            (not beauty['dof'] or tech['sha256'] != beauty['sha256']), 'reused view')
    from PIL import Image
    with Image.open(paths[0]) as im:
        width, height = im.size
    for path in paths[1:]:
        lookdev.measure(paths[0], path, {'frame': [0, 0, width, height]})
    return {'width': width, 'height': height, 'camera': tech['camera'], 'geometry': tech['geometry']}


def compare(pair, a, b, off=None):
    first = capture(a, [])
    second = capture(b, [off] if off else [])
    require(not first.samefile(second), 'reused capture')
    match(a, b, 'dof')
    boxes = {'protected': pair['protected']}
    if off:
        match(a, b, 'geometry', 'look')
        boxes['target'] = pair['target']
    lookdev.measure(first, second, boxes)  # PNG depth, metadata, dimensions, opacity and bounds
    if off:
        x, y, r, d = boxes['target']
        a0, b0, a1, b1 = boxes['protected']
        require(r <= a0 or d <= b0 or a1 <= x or b1 <= y, 'target/protected overlap')
    from PIL import Image, ImageChops, ImageStat
    with Image.open(first) as left, Image.open(second) as right:
        def patch(image, name):
            return image.crop(boxes[name]).convert('RGB')
        diff = ImageChops.difference(patch(left, 'protected'), patch(right, 'protected'))
        result = {'protected_mae': sum(ImageStat.Stat(diff).mean)/3}
        if off:
            def luma(image):
                return ImageStat.Stat(patch(image, 'target').convert('L')).mean[0]
            result['target_drop'] = luma(left) - luma(right)
    return result


def _stats(delta):
    """Pool RGB samples, in 8-bit display codes; use nearest-rank P99."""
    hist = delta.histogram()
    counts = [sum(hist[i::256]) for i in range(256)]
    n = sum(counts)
    target = (99*n + 99)//100
    total = 0
    for p99, count in enumerate(counts):
        total += count
        if total >= target:
            break
    return dict(mae=sum(i*k for i,k in enumerate(counts))/n, p99=p99,
                max=max(i for i,k in enumerate(counts) if k))


def _regions(pair, errors, warnings):
    from PIL import Image, ImageChops
    ratio = number(pair['alert_ratio'], 'alert_ratio')
    require(ratio > 1, 'alert_ratio must exceed 1')
    floor = number(pair['noise_floor'], 'noise_floor', 0, 255)
    rows = pair.get('regions', {})
    require(isinstance(rows, dict) and ('regions' not in pair or rows), 'empty regions')
    rows = dict(rows)
    # compare() has already checked these captures, metadata and the protected box.
    first, second = (Path(pair[k]['path']) for k in ('before','after'))
    with Image.open(first) as left, Image.open(second) as right:
        w,h = left.size
        for im in (left,right):
            if im.mode == 'RGBA':
                require(im.getchannel('A').getextrema() == (255,255), 'transparent frame')
        if 'grid' in pair:
            grid = pair['grid']
            require(isinstance(grid,list) and len(grid)==2 and all(type(k) is int and k>0 for k in grid), 'grid')
            cols, lines = grid
            require(cols<=w and lines<=h and 1<cols*lines<=64, 'grid size')
            for j in range(lines):
                for i in range(cols):
                    name = f'grid:{i}:{j}'
                    require(name not in rows, 'duplicate grid region')
                    rows[name] = dict(box=[i*w//cols,j*h//lines,(i+1)*w//cols,(j+1)*h//lines])
        require(1<=len(rows)<=64, 'expected 1..64 regions')
        delta = ImageChops.difference(left.convert('RGB'), right.convert('RGB'))
    frame = _stats(delta)
    measured, alerts = {}, []
    for name,row in rows.items():
        require(handoff.text(name) and isinstance(row,dict) and not set(row)-{'box','max_mae','max_p99'}, 'invalid region')
        box = row['box']
        require(isinstance(box,list) and len(box)==4 and all(type(v) is int for v in box)
                and 0<=box[0]<box[2]<=w and 0<=box[1]<box[3]<=h, 'invalid patch: '+name)
        item = measured[name] = dict(_stats(delta.crop(box)), box=box)
        item['ratio'] = item['mae']/frame['mae'] if frame['mae'] else None
        if item['mae']>floor and item['ratio'] is not None and item['ratio']>=ratio:
            alerts.append(name)
        for key in ('mae','p99'):
            limit = 'max_'+key
            if limit in row and item[key]>number(row[limit],limit,0,255):
                errors.append('region_limit:'+name+':'+limit)
    alerts.sort(key=lambda k:(-measured[k]['mae'],k))
    warnings.extend('regional_outlier:'+name for name in alerts)
    return dict(frame=frame, regions=measured, alerts=alerts)


def regression(pair, errors, warnings):
    result = compare(pair, pair['before'], pair['after'])
    if result['protected_mae'] > number(pair['max_mae'], 'max_mae', 0, 255):
        errors.append('regression: protected pixels changed')
    if {'grid','regions','alert_ratio','noise_floor'}.intersection(pair):
        result.update(_regions(pair, errors, warnings))
    return result


def lights(data, errors, warnings):
    baseline = data['views']['technical']
    rows = data['lights']
    require(isinstance(rows, list) and rows, 'lights missing')
    results = {}
    used = [Path(v['path']) for v in data['views'].values()]
    for row in rows:
        group = row['group']
        require(handoff.text(group) and group not in results, 'invalid/duplicate group')
        require(handoff.text(row['source']) and handoff.text(row['loss']), group + ': source/loss')
        result = compare(row, baseline, row['off'], group)
        path = Path(row['off']['path'])
        require(not any(path.samefile(old) for old in used), 'reused lamp evidence')
        used.append(path)
        threshold = number(row['min_drop'], 'min_drop', 0, 255)
        if result['target_drop'] <= 0 or result['target_drop'] < threshold:
            warnings.append(group + ': contribution weak or reversed')
        if result['protected_mae'] > number(row['max_mae'], 'max_mae', 0, 255):
            errors.append(group + ': protected spill')
        results[group] = result
    return results


def reuse(plan, errors, warnings):
    source = verified(plan['source'], 'source')
    report = verified(plan['report'], 'report')
    evidence = json.loads(report.read_text(encoding='utf-8-sig'), object_pairs_hook=handoff.unique)
    digest = plan['source']['sha256']
    require(digest == evidence['source_sha256'] == evidence['loaded']['sha256'], 'source revision')
    loaded = verified(evidence['loaded'], 'source')
    require(evidence['new_process'] is True and not source.samefile(loaded)
            and source.parent.resolve() != loaded.parent.resolve(), 'independent reopen')
    require(evidence['missing'] == [], 'missing dependencies')
    result = {'source_sha256': digest}
    if 'required' in plan:
        required = plan['required']
        require(isinstance(required, dict) and required and evidence['empty_start'] is True, 'empty_start')
        actual = evidence['appended']
        for asset, parts in required.items():
            require(handoff.text(asset) and handoff.names(parts), 'required parts')
            seen = actual.get(asset, [])
            require(seen == [] or handoff.names(seen), 'appended parts')
            for part in sorted(set(parts) - set(seen)):
                errors.append(f'{asset}: missing {part}')
        result['assets_checked'] = len(required)
    if 'edit' in plan or 'protect' in plan:
        edit, protect = plan['edit'], plan['protect']
        require(handoff.names(edit) and handoff.names(protect) and set(edit).isdisjoint(protect), 'edit scope')
        for key in edit + protect:
            a, b = evidence['before'][key], evidence['after'][key]
            require(handoff.text(a) and handoff.text(b), key + ': material signature')
            if key in edit and a == b:
                errors.append(key + ': edit not observed')
            if key in protect and a != b:
                errors.append(key + ': protected change')
        result['controls_checked'] = len(edit) + len(protect)
    return result


def review(data: dict) -> dict:
    errors, warnings = [], []
    checks = {'focus': focus, 'views': views, 'lights': lights, 'regression': regression, 'reuse': reuse}
    report = dict(errors=errors, warnings=warnings, scope='requested checks only; no DCC or visual approval')
    if not isinstance(data, dict) or not data or set(data) - checks.keys():
        errors.append('expected nonempty optics object with known checks')
    else:
        for key, fn in checks.items():
            if key not in data:
                continue
            try:
                if key == 'lights':
                    require('views' in report, 'technical views required')
                report[key] = fn(data if key == 'lights' else data[key], errors, warnings)
            except (ValueError, OSError, KeyError, TypeError, AttributeError, ArithmeticError,
                    ImportError, SyntaxError, RuntimeError, IndexError) as exc:
                errors.append(f'{key}: {exc}')
    report['status'] = 'FAIL' if errors else 'REVIEW_REQUIRED' if warnings else 'PASS'
    return report
