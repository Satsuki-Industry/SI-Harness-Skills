"""Re-evaluate frozen, declarative cases. Only read explicitly listed local evidence."""
from itertools import permutations
import json
import math
from pathlib import Path, PureWindowsPath
import stat

from scene_baseline import file_digest, text


# A $file supplies exactly a path/digest record. Only count it where the action reads one.
FILE_INPUTS = {
    'optics': (('regression','before'), ('regression','after'), ('reuse','source'), ('reuse','report')),
    'status': (('pipeline_state',), ('adopted_blend',), ('reference',), ('stage_file',)),
}
# A frozen JSON selection may supply a measurement or its enclosing record/array,
# including the entire input. int denotes an array index, str a named target.
EVIDENCE = {
    'orientation': (('anchors',int,'reference_px'), ('capture','segments',int,'world'),
                    ('capture','world_to_clip')),
    'impact': tuple((field,int) for field in ('objects','relationships','changes','feedback','evidence','before','after')),
    'selection': (('capture','hits',int), ('region','polygon_px',int)),
    'motion_roots': (('before',int,'transform'), ('after',int,'transform')),
    'dependencies': (('references',int), ('legacy_info',), ('legacy_reuse',)),
    'semantics': (('inventory',int), ('objects',int), ('regions',int,'objects')),
    'baseline': (('reference_files',int), ('observations',int,'bbox_normalized'), ('previous',)),
    'optics': (('focus','targets',str), *FILE_INPUTS['optics']),
    'status': FILE_INPUTS['status'],
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def select(obj, path):
    require(isinstance(path, list), 'selector must be a list')
    for key in path:
        if isinstance(obj, dict) and isinstance(key, str):
            obj = obj[key]
        elif isinstance(obj, list) and type(key) is int and key >= 0:
            obj = obj[key]
        else:
            raise ValueError('bad selector')
    return obj


def _assets(root, files):
    require(isinstance(files, dict) and files, 'files required')
    result = {}
    for name, row in files.items():
        require(text(name) and isinstance(row,dict) and set(row)=={'path','sha256'}, 'file record')
        raw = row['path']
        require(text(raw) and not PureWindowsPath(raw).anchor and '\\' not in raw and ':' not in raw,
                'use local relative paths with /')
        path = root
        for part in raw.split('/'):
            require(part not in ('','..','.') and not part.endswith((' ','.'))
                    and not PureWindowsPath(part).is_reserved(), 'invalid path component')
            path = path / part
            meta = path.lstat()
            require(not stat.S_ISLNK(meta.st_mode) and not getattr(meta,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                    'link or junction')
        require(stat.S_ISREG(meta.st_mode) and meta.st_size and path.resolve(strict=True).is_relative_to(root), 'regular file required')
        require(file_digest(path)==row['sha256'], 'digest mismatch:'+name)
        result[name] = dict(path=str(path),sha256=row['sha256'])
    return result


def _binds(action, location):
    return any(len(location) <= len(field) and all(part == step or part is type(step)
               for part, step in zip(field, location)) for field in EVIDENCE[action])


def _expand(value, assets, cache, load, used, action, location=()):
    if isinstance(value, list):
        return [_expand(x, assets, cache, load, used, action, location + (i,)) for i,x in enumerate(value)]
    if not isinstance(value, dict):
        return value
    if '$json' in value:
        require(set(value)<= {'$json','select'}, 'invalid json reference')
        key = value['$json']
        if _binds(action, location):
            used.add(key)
        if key not in cache:
            path = Path(assets[key]['path'])
            require(path.suffix.lower()=='.json', 'only json records may be selected')
            cache[key] = load(path)
        # Frozen content is data, never another template.
        return select(cache[key], value.get('select', []))
    if '$file' in value:
        require(len(value)==1, 'invalid file reference')
        if location in FILE_INPUTS.get(action, ()):
            used.add(value['$file'])
        return dict(assets[value['$file']])
    require(not any(k.startswith('$') for k in value), 'unknown reference')
    return {k:_expand(v, assets, cache, load, used, action, location + (k,)) for k,v in value.items()}


def _confine(action, data, assets, load):
    """File-consuming actions have a closed input surface. Never dispatch bound/advance."""
    records = {row['path']:row['sha256'] for row in assets.values()}
    def check(row):
        require(isinstance(row, dict) and row.get('path') in records and
                records[row['path']]==row.get('sha256'), 'undeclared file or digest')
    if action == 'baseline':
        for item in data['reference_files']:
            check(item)
    if action == 'optics':
        require(data and set(data)<= {'regression','focus','reuse'}, 'unsupported optics replay')
        if 'regression' in data:
            for key in ('before','after'):
                check(data['regression'][key])
        if 'reuse' in data:
            check(data['reuse']['source'])
            report = data['reuse']['report']
            check(report)
            check(load(Path(report['path']))['loaded'])
    if action == 'status':
        data = dict(data)
        for key in ('pipeline_state','adopted_blend','reference'):
            check(data[key])
            data[key] = data[key]['path']
        stage = data.pop('stage_file')
        check(stage)
        directory = Path(stage['path']).parent
        require(Path(stage['path']).name=='stage_state.json' and
                all(str(directory/k) in records for k in ('reference_gate.json','reference_observation.json')),
                'undeclared status files')
        for source in load(directory/'reference_observation.json')['reference_files']:
            require(source.get('path') in records, 'undeclared reference path')
        data['artifact_dir'] = str(directory)
    return data


def _number(value):
    return type(value) in (int,float) and math.isfinite(value)


def _test(report, rule):
    path = rule['path']
    require(path and path!=['status'], 'assert specific evidence, not just status')
    value = select(report, path)
    keys = set(rule)-{'path'}
    if keys=={'equals'}:
        ok = json.dumps(value,sort_keys=True,allow_nan=False)==json.dumps(rule['equals'],sort_keys=True,allow_nan=False)
    elif keys=={'length'}:
        ok = isinstance(value,(list,dict)) and type(rule['length']) is int and len(value)==rule['length']
    elif keys=={'contains'}:
        ok = isinstance(value,list) and text(rule['contains']) and rule['contains'] in value
    elif keys=={'near','tolerance'}:
        ok = (all(map(_number,[value,rule['near'],rule['tolerance']])) and rule['tolerance']>=0
              and abs(value-rule['near'])<=rule['tolerance'])
    else:
        raise ValueError('unknown or ambiguous assertion')
    require(ok, 'assertion mismatch:'+str(path))


def _signature(report):
    # Compare per-anchor outcomes by ID, not their traversal order.
    measurements = sorted(json.dumps(x,sort_keys=True) for x in report.get('measurements',[]))
    unmeasured = sorted(json.dumps(x,sort_keys=True) for x in report.get('unmeasured',[]))
    return (report['status'], report.get('diagnosis'), sorted(report['errors']), sorted(report['warnings']),
            measurements, unmeasured)


def review(manifest, root, run, load):
    root = Path(root).resolve(strict=True)
    require(isinstance(manifest,dict) and set(manifest)=={'schema','files','cases'} and
            manifest['schema']=='scene-replay-v1', 'invalid scene-replay-v1 manifest')
    cases = manifest['cases']
    require(isinstance(cases,list) and 1<=len(cases)<=128, 'expected 1..128 cases')
    assets = _assets(root, manifest['files'])
    cache, results, errors = {}, {}, []
    runs = 0
    for case in cases:
        name = case['id']
        require(text(name) and name not in results, 'missing or duplicate case id')
        row = results[name] = {'matched':False, 'runs':0}
        try:
            action = case['action']
            require(action in EVIDENCE and set(case)<={'id','action','input','expect','permutations'}, 'unsupported action or case field')
            expected = case['expect']
            require(set(expected)=={'status','checks'} and expected['status'] in ('PASS','FAIL','REVIEW_REQUIRED')
                    and isinstance(expected['checks'],list) and expected['checks'], 'expect status and checks')
            if expected['status']!='PASS':
                key = 'errors' if expected['status']=='FAIL' else 'warnings'
                require(any(r.get('path')==[key] and (text(r.get('contains')) or r.get('equals'))
                            for r in expected['checks']), 'assert non-pass reason')
            used = set()
            data = _expand(case['input'], assets, cache, load, used, action)
            require(used, 'unbound replay input')
            row['inputs'] = sorted(used)
            require(isinstance(data,dict), 'expected object')
            data = _confine(action,data,assets,load)
            shuffle = case.get('permutations',False)
            require(type(shuffle) is bool,'invalid permutations')
            variants = [data]
            if shuffle:
                require(action=='orientation' and 2<=len(data['anchors'])<=5, 'permutations need 2..5 anchors')
                variants = (dict(data,anchors=list(order)) for order in permutations(data['anchors']))
            for variant in variants:
                report = run(action,variant)
                runs += 1
                row['runs'] += 1
                if 'actual' not in row:
                    row['actual'] = report
                elif _signature(row['actual']) != _signature(report):
                    raise ValueError('order-dependent results')
                require(report['status']==expected['status'],'unexpected status:'+report['status'])
                for rule in expected['checks']:
                    _test(report,rule)
            row['matched'] = True
        except (OSError,KeyError,TypeError,ValueError,IndexError,AttributeError,ImportError,ArithmeticError) as exc:
            errors.append(name+':'+str(exc))
    require(_assets(root,manifest['files'])==assets, 'inputs changed during replay')
    observed = {k:sum(row.get('actual',{}).get('status')==k for row in results.values())
                for k in ('PASS','FAIL','REVIEW_REQUIRED')}
    return dict(status='FAIL' if errors else 'PASS', production_ready=False, case_count=len(cases), observed_cases=observed,
                runs=runs, cases=results, errors=errors, warnings=[])
