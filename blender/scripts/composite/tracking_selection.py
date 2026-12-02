"""Select a candidate using a pinned spatial contract and recomputed evidence.

--comparison comparison.json --contract contract.json --outdir <empty directory>
Selection is a diagnostic recommendation; no blend or production state is saved.
"""
import argparse,math,shutil
from pathlib import Path
from tracking_contract import sha256,write_json,frame_gate
from surface_workflow import read,load_pack,HERE
from surface_geometry import intrinsics,camera_projection_check
from tracking_reference import load_scoped_observations,safe_ids,scoped_verdict,measure_plane


def validate_contract(contract,comparison,obs):
    if contract.get('schema')!='tracking-selection-contract-v1':raise ValueError('unsupported selection contract')
    if contract.get('mode')!='common_inner_plane':raise ValueError('selection requires common plane training for every candidate')
    interval=contract.get('source_range')
    if not isinstance(interval,list) or len(interval)!=2 or any(type(f)!=int for f in interval) or interval[0]!=1 or interval[1]<1:
        raise ValueError('selection requires a full-clip positive integer source range')
    if contract.get('source_range')!=comparison.get('source_range'):raise ValueError('selection source range mismatch')
    if contract.get('video_sha256')!=obs['video_sha256']:raise ValueError('selection media mismatch')
    required=contract.get('required_scopes',[]);frames=contract.get('check_frames',[])
    scoped_verdict([],required,frames)
    if set(frames)!=set(obs['frames']):raise ValueError('cannot drop or add check frames at selection time')
    if not set(obs['required_scopes'])<=set(required):raise ValueError('cannot narrow required observation scopes')
    if not set(required)<={r['scope'] for r in obs['rows']}:raise ValueError('unknown required scope')
    if comparison.get('observations_sha256')!=contract.get('observations_sha256'):
        raise ValueError('selection observation identity mismatch')


def numerical_verdict(row):
    """Cached passed flags never substitute for the numeric scope gate."""
    if row.get('error'):return False
    values=[row.get(k) for k in ('spread_fraction','median_px','p95_px')]
    if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in values):return False
    n=row.get('n');spread,median,p95=values
    return type(n)==int and n>=12 and .1<=spread<=1 and median<=p95 and median<=3 and p95<=8


def rank_candidates(candidates,required,frames):
    safe_ids([c['candidate'] for c in candidates]);ranked=[];rejected=[]
    for candidate in candidates:
        rows=[dict(r,passed=numerical_verdict(r)) for r in candidate.get('rows',[])]
        verdict=scoped_verdict(rows,required,frames);gate=candidate.get('gate',{});reasons=[]
        if gate.get('verdict') not in ('PASS','REVIEW'):reasons.append('temporal_gate_failed')
        if gate.get('coverage_pct')!=100 or gate.get('missing_frames'):reasons.append('incomplete_camera_coverage')
        if candidate.get('coordinate_check',{}).get('passed') is not True:reasons.append('projection_convention_failed')
        if not verdict['required_scopes_passed']:reasons.append('required_spatial_scope_failed')
        item={'candidate':candidate['candidate'],'scope_result':verdict,'gate':gate,
              'rows':[{k:v for k,v in r.items() if k!='predictions'} for r in rows],
              'eligible':not reasons,'rejection_reasons':reasons,'evaluation_error':candidate.get('error'),'production_ready':False}
        if reasons:rejected.append(item);continue
        observed=[r for r in rows if r['scope'] in required]
        item['score']={'worst_p95_px':max(r['p95_px'] for r in observed),
                       'worst_median_px':max(r['median_px'] for r in observed)}
        ranked.append(item)
    ranked.sort(key=lambda r:(r['score']['worst_p95_px'],r['score']['worst_median_px'],r['candidate']))
    return {'status':'scoped_candidate_selected' if ranked else 'no_eligible_candidate',
            'selected':ranked[0]['candidate'] if ranked else None,'ranked':ranked,'rejected':rejected,
            'ranking_policy':'all required frames/scopes must pass; minimize worst required p95, then worst median, then stable candidate ID',
            'production_ready':False,'height_validation':'needs_external_reference'}


def verify_inputs(comparison):
    if comparison.get('schema')!='tracking-reference-comparison-v1':raise ValueError('unsupported comparison schema')
    for path,digest in comparison['input_sha256'].items():
        if sha256(path)!=digest:raise ValueError('comparison input changed: '+path)
    for name in ('tracking_reference.py','surface_geometry.py','surface_observations.py','tracking_contract.py'):
        if comparison['script_sha256'].get(name)!=sha256(HERE/name):
            raise ValueError('comparison implementation changed; regenerate comparison')


def candidate_camera(entry,obs):
    source=entry['candidate_input']
    if source.get('id')!=entry['candidate']:raise ValueError('candidate source identity mismatch')
    if 'reference' in source:
        ref=read(source['reference'])
        if ref['status']!='captured' or ref['video_sha256']!=obs['video_sha256']:
            raise ValueError('reference media mismatch')
        if sha256(ref['source_blend'])!=ref['source_sha256']:raise ValueError('reference source changed')
        for key in ('cameras','scene'):
            if sha256(ref[key])!=ref[key+'_sha256']:raise ValueError('reference capture changed')
        path=Path(ref['cameras'])
    else:
        pack,root=load_pack(source['pack'])
        if pack['hashes']['video']!=obs['video_sha256'] or pack['space']!=obs['space'] or pack['source_offset']!=0:
            raise ValueError('candidate media/space/frame mapping mismatch')
        path=root/pack['cameras']
    if path.resolve()!=Path(entry['camera_file']).resolve() or sha256(path)!=entry['camera_sha256']:
        raise ValueError('candidate camera binding mismatch')
    return read(path)


def evaluate(comparison_path,contract_path):
    before={str(Path(p).resolve()):sha256(p) for p in (comparison_path,contract_path)}
    comparison=read(comparison_path);contract=read(contract_path)
    if contract.get('comparison_sha256')!=before[str(Path(comparison_path).resolve())]:
        raise ValueError('selection comparison identity mismatch')
    if sha256(comparison['observations'])!=comparison['observations_sha256']:raise ValueError('comparison observations changed')
    verify_inputs(comparison)
    obs,bundle,root,pack,packroot=load_scoped_observations(comparison['observations'])
    validate_contract(contract,comparison,obs)
    baseline=read(packroot/pack['cameras']);identities=[(r['candidate'],r['mode']) for r in comparison['results']]
    if len(set(identities))!=len(identities):raise ValueError('duplicate candidate/mode results')
    ids=comparison['candidate_ids'];safe_ids(ids)
    if any(name not in ids for name,mode in identities):raise ValueError('undeclared candidate')
    candidates=[];sources={}
    for name in ids:
        matches=[r for r in comparison['results'] if r['candidate']==name and r['mode']==contract['mode']]
        if not matches or 'surface' not in matches[0]:
            candidates.append({'candidate':name,'rows':[],'error':'common plane unavailable'});continue
        entry=matches[0];data=candidate_camera(entry,obs)
        if data['size']!=pack['size'] or data['frame_start']!=1 or data['frame_count']!=baseline['frame_count']:
            raise ValueError('candidate camera size/frame mapping mismatch')
        K,dist=intrinsics(data['camera'],data['size'])
        if any(abs(k)>1e-10 for k in dist):raise ValueError('selection requires common zero-distortion pixels')
        gate=frame_gate([(int(f),r['error_px']) for f,r in data['frames'].items()],*contract['source_range'])
        coordinate=camera_projection_check(data,K,dist);rows=[]
        for observation in obs['rows']:
            try:
                if observation.get('error'):raise ValueError(observation['error'])
                row=measure_plane(entry['surface'],data,K,observation)
            except ValueError as error:
                row={'scope':observation['scope'],'frame':observation['frame'],'error':str(error),'passed':False}
            rows.append(row)
        candidates.append({'candidate':name,'gate':gate,'coordinate_check':coordinate,'rows':rows})
        sources[name]={'input':entry['candidate_input'],'camera_file':entry['camera_file'],
                       'camera_sha256':entry['camera_sha256'],'surface':entry['surface']}
    result=rank_candidates(candidates,contract['required_scopes'],contract['check_frames'])
    selected=result['selected'];result.update(schema='tracking-spatial-selection-v1',
        comparison=str(Path(comparison_path).resolve()),comparison_sha256=sha256(comparison_path),
        contract=str(Path(contract_path).resolve()),contract_sha256=sha256(contract_path),
        mode=contract['mode'],required_scopes=contract['required_scopes'],check_frames=contract['check_frames'],
        source_range=contract['source_range'],selected_source=sources.get(selected),
        historical_gate_replaced=False,
        limits='Sampled planar scope evidence; not continuous surface, actual product footprint, real height, lighting or occlusion acceptance')
    verify_inputs(comparison)
    for path,digest in before.items():
        if sha256(path)!=digest:raise ValueError('selection input changed during evaluation')
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('comparison','contract','outdir'):ap.add_argument('--'+name,required=True)
    a=ap.parse_args();out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError('empty selection output directory required')
    result=evaluate(a.comparison,a.contract);out.mkdir(parents=True,exist_ok=True)
    shutil.copy2(a.contract,out/'contract.json')
    names=('tracking_selection.py','tracking_reference.py','surface_geometry.py','surface_observations.py','tracking_contract.py')
    for name in names:shutil.copy2(HERE/name,out/name)
    result['script_sha256']={n:sha256(HERE/n) for n in names}
    write_json(out/'selection.json',result)
    print({'status':result['status'],'selected':result['selected'],'evidence':str(out/'selection.json')})


if __name__=='__main__':main()
