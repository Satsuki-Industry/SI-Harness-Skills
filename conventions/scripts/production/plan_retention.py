"""Read-only Agent process-file retention review. No deletion, moving, compression or DCC execution."""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path
import re


def _scope():
    spec=importlib.util.spec_from_file_location('retention_workspace_scope',Path(__file__).with_name('workspace_scope.py'))
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module


def _process_path(relative: Path) -> bool:
    return any(part.endswith('_IP') or part in ('_work','_raw') for part in relative.parts[:-1]) or bool(re.search(r'\.blend[1-9][0-9]*$',relative.name,re.I))


def plan_retention(project_root: Path, *, declared_complete=False, keep=(), references=(), max_files=10000, max_reference_bytes=1024*1024):
    """Classify only owned files; unknown binary dependencies always require separate review."""
    if type(max_files) is not int or max_files<1 or type(max_reference_bytes) is not int or max_reference_bytes<1:
        raise ValueError('Positive file/reference bounds required')
    scope=_scope(); layout=scope.layout_roots(project_root); root=layout['agent']; protected={}; warnings=[]
    def protect(value,reason):
        target=Path(value)
        if not target.is_absolute(): target=root/target
        # Normalize .. only after checking resolved ownership; never read rejected external paths.
        resolved=target.resolve()
        if not scope.is_owned(root,resolved) or not resolved.is_file():
            raise ValueError('Keep/dependency entry is not an ordinary existing Agent-owned file: '+str(value))
        protected.setdefault(resolved,[]).append(reason)
    for value in keep: protect(value,'explicit keep/current/dependency')
    reference_text=[]
    def read_reference(path):
        if not path.is_file() or path.stat().st_size>max_reference_bytes:
            warnings.append('Reference unreadable or over bound: '+str(path)); return
        try: reference_text.append(path.read_text(encoding='utf-8-sig'))
        except (OSError,UnicodeError): warnings.append('Reference not readable UTF-8: '+str(path))
    reference_seen=0
    for folder in ('00_SPEC','03_QC'):
        for path in scope.walk_files(root,root/folder):
            if path.suffix.lower() not in ('.md','.json','.txt','.yaml','.yml'): continue
            if reference_seen>=max_files:
                warnings.append('Agent reference scan truncated'); break
            reference_seen+=1; read_reference(path)
    for value in references:
        path=Path(value)
        if not path.is_absolute(): path=root/path
        resolved=path.resolve()
        if not (scope.is_owned(root,resolved) or scope.is_shared_reference(root,resolved)):
            raise ValueError('Selected reference escapes Agent/shared scope: '+str(value))
        read_reference(resolved)
    text='\n'.join(reference_text); files=[]; truncated=False; seen=0
    for path in scope.walk_files(root):
        if seen>=max_files: truncated=True; break
        seen+=1; relative=path.relative_to(root); reasons=list(protected.get(path.resolve(),[]))
        if layout['kind']=='legacy-single': reasons.append('unsplit legacy ownership is unknown; retain by default')
        if relative.parts[0] in ('00_SPEC','03_QC'): reasons.append('state/provenance/QC evidence')
        if not _process_path(relative): reasons.append('non-process/current/unknown ownership role; retain by default')
        # Conservative text evidence only. Binary and external dependency truth is never inferred.
        if relative.as_posix() in text or path.name in text: reasons.append('mentioned in selected state/evidence/reference text')
        status='protected' if reasons else 'retain_active' if not declared_complete else 'requires_dependency_review'
        info=path.stat(); files.append({'path':relative.as_posix(),'status':status,'reasons':reasons,'logical_bytes':info.st_size,'mtime_ns':info.st_mtime_ns,'delete_authorized':False})
    review=[row for row in files if row['status']=='requires_dependency_review']
    retain=[row for row in files if row['status']=='retain_active']
    return {'kind':'retention-review-plan','project_root':str(layout['container']),'agent_root':str(root),
            'completion_basis':'explicit declaration, not inferred from pending gates' if declared_complete else 'active/unspecified; rollback retained',
            'production_action':'none','destructive_action':False,'delete_authorized':False,'binary_dependencies_verified':False,
            'protected_external_roots':[str(layout['human'])] + [str(path) for path in layout.get('shared_roots',{}).values()],
            'files':files,'review_required_count':len(review),'retain_active_count':len(retain),
            'review_required_logical_bytes':sum(row['logical_bytes'] for row in review),
            'guaranteed_reclaimed_bytes':None,'truncated':truncated,'warnings':warnings,
            'limits':['Not a deletion permit or executor','Size is logical, not deduplicated/sparse/compression/reclaimed storage',
                      'Current editable project and actual adopted/binary dependencies must be explicitly kept and DCC-verified before any future cleanup',
                      'Shared/human content is not recursively audited; select shared references explicitly',
                      'Later user changes and exact file hashes must be checked under separate cleanup authorization']}


def _report_path(container: Path, requested: Path) -> Path:
    path = requested.expanduser().absolute()
    if any(part.is_symlink() or part.is_junction() for part in (path, *path.parents)):
        raise ValueError('Report path must not traverse a link')
    output = path.resolve()
    if output.is_relative_to(container) or container.is_relative_to(output):
        raise ValueError('Report must be outside the project and not its ancestor')
    if output.exists():
        raise ValueError('Refuse to overwrite an existing report')
    return output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project_root',type=Path)
    parser.add_argument('--declared-complete',action='store_true',help='Only classify review candidates; never authorizes deletion')
    parser.add_argument('--keep',action='append',default=[],help='Agent-relative current/milestone/adopted dependency path to protect')
    parser.add_argument('--reference',action='append',default=[],help='Explicit Agent-relative or shared document path to read for protective references')
    parser.add_argument('--max-files',type=int,default=10000)
    parser.add_argument('--out',type=Path,help='Optional report outside the entire project; stdout by default')
    args=parser.parse_args()
    try:
        scope=_scope(); layout=scope.layout_roots(args.project_root)
        if args.out is not None:
            output = _report_path(layout['container'], args.out)
        result=plan_retention(args.project_root,declared_complete=args.declared_complete,keep=args.keep,references=args.reference,max_files=args.max_files)
        content=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
        if args.out is not None:
            if scope.layout_roots(args.project_root) != layout or _report_path(layout['container'], args.out) != output:
                raise ValueError('Workspace or report destination changed during the scan')
            output.parent.mkdir(parents=True, exist_ok=True)
            output = _report_path(layout['container'], output)
            with output.open('x', encoding='utf-8') as stream:
                stream.write(content)
        else: print(content,end='')
        return 0
    except (OSError,ValueError,RuntimeError) as error:
        print(json.dumps({'kind':'retention-review-plan','error':str(error),'destructive_action':False},ensure_ascii=False)); return 2

if __name__=='__main__': raise SystemExit(main())
