"""Portable, read-only project direction lookup and change comparison (Python 3.10+)."""
from __future__ import annotations

import argparse
from fnmatch import fnmatchcase
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import subprocess
import sys

LIMIT = 48_000
MAX_DOCUMENT = 2_000_000
MAX_TOTAL = 16_000_000


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'duplicate JSON key')
    return obj


def encode(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)+'\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def normalized(raw, pattern=False):
    require(isinstance(raw, str) and raw and ':' not in raw and not any(ord(c)<32 for c in raw), 'invalid path')
    s = raw.replace('\\','/')
    parts = s.split('/')
    require(all(x not in ('','.','..') and x.casefold() not in {'.git','.ssh','.aws','.gnupg'}
                and not x.endswith((' ','.')) and not x.casefold().startswith('.env')
                and not PureWindowsPath(x).is_reserved() for x in parts), 'unsafe path')
    require(not s.casefold().endswith(('.local.md','.pem','.key','.pfx','.p12')), 'sensitive path')
    require(pattern or not any(x in s for x in '*?[]'), 'use concrete paths')
    return s


def regular(root, name, missing=False):
    p = root
    for part in normalized(name).split('/'):
        p = p/part
        try:
            info = p.lstat()
        except FileNotFoundError:
            if missing:
                return None
            raise
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                'linked path:'+name)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and p.resolve().is_relative_to(root), 'not a single regular file:'+name)
    return p


def matches(parts, pattern):
    """Match * within one component; ** matches zero or more complete components."""
    positions = {0}
    for token in pattern:
        if not positions:
            return False
        if token == '**':
            positions = set(range(min(positions),len(parts)+1))
        else:
            positions = {n+1 for n in positions if n<len(parts) and fnmatchcase(parts[n],token)}
    return len(parts) in positions


class DirectionIndex:
    """Shared graph operations. Project adapters supply authoritative cards, not guessed rules."""
    clean = staticmethod(normalized)
    decisions = None

    def expand(self, keys):
        result = {}
        def visit(key, stack):
            require(key in self.topics, 'unknown topic:'+key)
            require(key not in stack, 'dependency cycle:'+key)
            if key in result:
                return
            for dep in self.topics[key]['requires']:
                visit(dep,stack+[key])
            result[key]=None
        for key in keys:
            visit(key,[])
        return list(result)

    def for_path(self, path):
        parts=path.split('/')
        return [key for key,patterns in self.patterns.items()
                if path in self.direct[key] or any(matches(parts,p) for p in patterns)]

    def select(self, tasks, paths, topics, full):
        paths=sorted({self.clean(x) for x in paths})
        matched={p:self.for_path(p) for p in paths}
        uncovered=[p for p,v in matched.items() if not v]
        def hits(words):
            return [term for term in words if any(term.casefold() in task.casefold() for task in tasks)]
        terms={key:found for key,row in self.topics.items() if (found:=hits(row['terms']))}
        alerts={key:row['reconsider'] for key,row in (self.decisions or {}).items()
                if row['status']=='active' and hits(row.get('avoid',[]))}
        alerted=[key for key,row in self.topics.items() if not alerts.keys().isdisjoint(row['decisions'])]
        selected=self.expand([*self.always,*topics,*terms,*alerted,*(k for ks in matched.values() for k in ks)])
        cards, seen = {}, {}
        for key in selected:
            row=self.topics[key];body=self.cards[key]
            title=body.splitlines()[0].lstrip('# ')[:160] if self.decisions is None else row.get('heading',key)
            card=dict(title=title,source=row['source'],decisions=row['decisions'],
                      requires=row['requires'],sha256=digest(body.encode()))
            if full:
                identity=(normalized(row['source']),card['sha256'])
                if identity in seen:
                    card['same_text_as']=seen[identity]
                else:
                    card['text']=body
                    seen[identity]=key
            cards[key]=card
        def distinct(field):
            return list(dict.fromkeys(t for k in selected for t in self.topics[k][field]))
        warnings=[]
        if uncovered:
            warnings.append('unmapped_paths')
        if not (paths or topics or terms or alerts):
            warnings.append('choose_topic_or_path')
        if alerts:
            warnings.append('reconsider_decision')
        result=dict(topics=selected,cards=cards,terms=terms,paths=matched,unmapped=uncovered,
                    refs=distinct('refs'),tests=distinct('tests'),warnings=warnings,
                    status='REVIEW_REQUIRED' if warnings else 'MAPPED',spec_digest=self.fingerprint,
                    production_ready=False)
        if self.decisions is not None:
            result['decisions']={k:{f:v for f,v in self.decisions[k].items() if full or f!='text'}
                                 for k in distinct('decisions')}
            result['reconsider']=alerts
        return result


def labels(values, name, required=False):
    require(isinstance(values,list) and (not required or values) and
            all(isinstance(v,str) and v.strip()==v and v for v in values) and len(set(values))==len(values),
            'expected unique labels:'+name)
    return values


def section(text, heading):
    """Return only the selected text for callers that do not need source locations."""
    return _section_with_span(text, heading)[0]


def prose_lines(lines, *, report_unclosed=False):
    fence=None
    for i,line in enumerate(lines):
        marker=re.match(r'^ {0,3}(`{3,}|~{3,})',line)
        if fence:
            if marker and marker[1][0]==fence[0] and len(marker[1])>=len(fence) and not line[marker.end():].strip():
                fence=None
        elif marker:
            fence=marker[1]
        else:
            yield i, line
    if fence and report_unclosed:
        yield None, None  # No trustworthy end of the task list.


def _section_with_span(text, heading):
    """Return the selected body and its half-open source line range, ignoring fenced headings."""
    lines=text.splitlines()
    if heading is None:
        return text.strip(), 0, len(lines)
    require(isinstance(heading,str) and heading.strip(), 'invalid heading')
    headings=[]
    for i,line in prose_lines(lines):
        title=re.match(r'^ {0,3}(#{1,6})\s+(.+)$',line)
        if title:
            headings.append((i,len(title[1]),title[2].strip()))
    found=[(i,l) for i,l,t in headings if t==heading]
    require(len(found)==1,'missing or ambiguous heading:'+heading)
    start,level=found[0]
    end=next((i for i,l,_ in headings if i>start and l<=level),len(lines))
    require(any(line.strip() for line in lines[start+1:end]), 'heading has no body:'+heading)
    return '\n'.join(lines[start:end]).strip(), start, end


class ProjectIndex(DirectionIndex):
    def __init__(self,root,index):
        self.root=root
        self.index=normalized(index)
        require(self.index.lower().endswith('.json'),'expected index JSON')
        path=regular(root,self.index)
        require(path.stat().st_size<=MAX_DOCUMENT,'oversized index')
        raw=path.read_bytes()
        data=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique)
        require(isinstance(data,dict) and not set(data)-{'version','topics','always','startup','decisions'}
                and type(data.get('version')) is int and data['version']==1,'invalid project index')
        self.always=labels(data['always'],'always',True)
        self.topics=data['topics'];self.decisions=data.get('decisions',{})
        require(isinstance(self.topics,dict) and 1<=len(self.topics)<=512 and isinstance(self.decisions,dict),'invalid topics/decisions')
        self.cards,self.direct,self.patterns,self.documents={},{},{},{}
        self.selections={}
        self.total=0
        self.startup_paths=labels(data.get('startup',[]),'startup')
        self.startup_docs=[self.document({'source':p}) for p in self.startup_paths]
        for key,row in self.decisions.items():
            labels([key],'decision')
            require(isinstance(row,dict) and not set(row)-{'source','heading','status','avoid','reconsider','replaced_by'},'invalid decision:'+key)
            state=row['status']
            require(state in {'active','superseded','proposed','historical','rejected'},'invalid decision status:'+key)
            if state=='superseded':
                other=self.decisions[row['replaced_by']]
                require(other['status']=='active','replacement must be active:'+key)
            else:
                require('replaced_by' not in row,'unexpected replacement:'+key)
            if 'avoid' in row or 'reconsider' in row:
                labels(row['avoid'],'avoid',True)
                require(state=='active' and isinstance(row['reconsider'],str) and row['reconsider'].strip(),'missing reassessment basis')
            doc=self.document(row)
            row.update(text=doc['text'],sha256=doc['sha256'])
        linked=set()
        for key,row in self.topics.items():
            labels([key],'topic')
            fields={'requires','terms','paths','refs','tests','decisions'}
            require(isinstance(row,dict) and not set(row)-fields-{'source','heading'},'invalid topic:'+key)
            for field in fields:
                labels(row.setdefault(field,[]),field)
            for decision in row['decisions']:
                require(self.decisions[decision]['status']=='active','non-current decision:'+decision)
                linked.add(decision)
            self.cards[key]=self.document(row)['text']
            self.patterns[key]=[normalized(v,True).split('/') for v in row['paths']]
            for name in row['tests']+row['refs']:
                require(regular(root,name).stat().st_size,'empty reference:'+name)
            self.direct[key]={normalized(name) for name in [row['source'],*row['tests'],*row['refs'],
                               *(self.decisions[d]['source'] for d in row['decisions'])]}
            if key in self.always:
                self.direct[key].update(normalized(p) for p in [self.index,*self.startup_paths])
        # A topic, startup document or active decision must neither contain nor
        # be inside a retired section. Quoting the same words elsewhere is fine.
        for spans in self.selections.values():
            ends = {True: 0, False: 0}
            for start, end, current in sorted(spans):
                require(start >= ends[not current], 'non-current decision overlaps current material')
                ends[current] = max(ends[current], end)
        self.expand([*self.always,*self.topics])
        require(linked=={k for k,v in self.decisions.items() if v['status']=='active'},'unlinked active decision')
        self.fingerprint=digest(encode([self.index,digest(raw),{p:digest(b) for p,b in self.documents.items()}]))

    def document(self,row):
        name=normalized(row['source'])
        require(name.casefold().endswith(('.md','.txt','.rst','.mdx')), 'invalid text document:'+name)
        if name not in self.documents:
            path=regular(self.root,name)
            size=path.stat().st_size
            self.total+=size
            require(0<size<=MAX_DOCUMENT and self.total<=MAX_TOTAL,'document budget exceeded')
            self.documents[name]=path.read_bytes()
        raw=self.documents[name]
        body,start,end=_section_with_span(raw.decode('utf-8-sig').replace('\r\n','\n'),row.get('heading'))
        require(body and '\x00' not in body,'empty or binary source:'+name)
        source = (self.root / name).resolve(strict=True)
        self.selections.setdefault(source, []).append((start, end, row.get('status', 'active') == 'active'))
        return dict(path=name,sha256=digest(body.encode()),text=body)

    def startup(self):
        return self.startup_docs


def audit(root,index):
    """Bounded presence checks only. Paths and filename conventions are hints, not decisions."""
    require(normalized(index).lower().endswith('.json'),'expected index JSON')
    path=regular(root,index,missing=True)
    candidates=[]
    for name in ('README.md','README.rst','AGENTS.md','CONTRIBUTING.md','ARCHITECTURE.md',
                 'docs/architecture.md','docs/decisions.md','specs/architecture.md','specs/status.md',
                 'specs/principles.md','specs/decisions.md','pyproject.toml','package.json','Cargo.toml','go.mod'):
        if regular(root,name,missing=True):
            candidates.append(name)
    result=dict(configured=bool(path),index=index,candidates=candidates,status='NEEDS_SETUP',production_ready=False)
    if path:
        cat=ProjectIndex(root,index)
        result.update(status='VALID',topics=list(cat.topics),spec_digest=cat.fingerprint)
    return result


def git(root,*args):
    cmd=['git','--no-optional-locks','-C',str(root),'-c','core.fsmonitor=false',*args]
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_TERMINAL_PROMPT='0',GIT_NO_LAZY_FETCH='1')
    proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=30)
    require(proc.returncode==0,'git unavailable or operation failed: '+args[0])
    return proc.stdout.decode('utf8','strict')


def file_mark(root,name):
    path=regular(root,name,missing=True)
    if not path:
        return None
    require(path.stat().st_size<=32*1024*1024,'large file, review manually:'+name)
    return digest(path.read_bytes())


def snapshot(root,clean=normalized):
    require(Path(git(root,'rev-parse','--show-toplevel').strip()).resolve()==root,'not a Git root')
    head=git(root,'rev-parse','--verify','HEAD').strip()
    rows=git(root,'status','--porcelain=v1','-z','--no-renames','--untracked-files=all').split('\0')
    index={}
    for entry in git(root,'ls-files','--stage','-z').split('\0'):
        if entry:
            value,name=entry.split('\t',1)
            require(value.endswith(' 0'),'unmerged index')
            index[name]=value
    dirty={}
    for row in rows:
        if not row:
            continue
        name=clean(row[3:])
        require(name not in dirty,'ambiguous staged/working path:'+name)
        dirty[name]=digest(encode([row[:2],index.get(name),file_mark(root,name)]))
    require(git(root,'rev-parse','--verify','HEAD').strip()==head,'HEAD changed during read')
    return dict(head=head,dirty=dirty,root=digest(str(root).encode()))


def review(cat,against,base,full,additional=()):
    prior={};topics=[];planned=set();warnings=[];plan={}
    if against:
        require(against.is_file() and against.stat().st_size<=LIMIT*3,'invalid receipt file')
        plan=json.loads(against.read_bytes(),object_pairs_hook=unique)
        mark=plan.pop('receipt')
        require(mark==digest(encode(plan)) and plan['status']=='MAPPED' and plan['action']=='plan','invalid or incomplete plan')
        before=plan['snapshot']
        require(digest(str(cat.root).encode())==before['root'],'different repository')
        topics=plan['topics'];planned=set(plan['paths'])
        if plan['spec_digest']!=cat.fingerprint:
            warnings.append('spec_changed')
        if 'startup' in plan and plan['startup']!=cat.startup():
            warnings.append('startup_changed')
    if against and 'files' in before:
        require(planned and set(before['files'])==planned,'invalid file coverage')
        changed={cat.clean(k) for k in planned if file_mark(cat.root,cat.clean(k))!=before['files'][k]}
        warnings.append('partial_file_scope')
        head=None
    else:
        now=snapshot(cat.root,cat.clean);head=now['head']
        if against:
            base=before['head'];prior=before['dirty']
            if base!=head:
                warnings.append('head_changed')
        changed={k for k in prior.keys()|now['dirty'].keys() if prior.get(k)!=now['dirty'].get(k)}
        if base:
            require(re.fullmatch('(?:[a-f0-9]{40}|[a-f0-9]{64})',base),'use full commit ID')
            require(git(cat.root,'cat-file','-t',base).strip()=='commit','expected commit')
            changed.update(cat.clean(p) for p in git(cat.root,'diff','--no-ext-diff','--no-textconv','--no-renames',
                                                   '--name-only','-z',base,head,'--').split('\0') if p)
    changed.update(cat.clean(k) for k in additional)
    removed=sorted(set(topics)-cat.topics.keys())
    if removed:
        warnings.append('removed_topics')
    result=cat.select([],changed,[k for k in topics if k in cat.topics],full)
    extra=sorted(set(result['topics'])-set(topics)) if against else []
    outside=sorted(changed-planned) if against else []
    overlap=sorted(changed.intersection(prior))
    for flag,items in [('unplanned_paths',outside),('extra_topics',extra),('preexisting_changed',overlap),('no_changes',not changed)]:
        if items:
            warnings.append(flag)
    result.update(changed=sorted(changed),head=head,base=base or head,preexisting=sorted(prior),removed_topics=removed,
                  overlap=overlap,extra_topics=extra,unplanned_paths=outside,comparison='plan' if against else 'inventory')
    result['warnings'].extend(warnings)
    if result['warnings']:
        result['status']='REVIEW_REQUIRED'
    return result


def resume(root, sources, task, bindings):
    """Locate evidence, never authorize execution or search for task lists."""
    sources = labels([normalized(p) for p in sources], 'task sources', True)
    require(len(sources) <= 32, 'too many sources')
    docs, active, seen = {}, [], set()
    incomplete = False
    total = 0
    for name in sources:
        require(name.casefold().endswith(('.md', '.txt')), 'expected an approved task document')
        path = regular(root, name)
        size = path.stat().st_size
        total += size
        require(size <= MAX_DOCUMENT and total <= MAX_TOTAL, 'task document budget exceeded')
        raw = path.read_bytes()
        docs[name] = digest(raw)
        # A clipped export can hide remaining tasks inside an unfinished example.
        for number, line in prose_lines(raw.decode('utf-8-sig').splitlines(), report_unclosed=True):
            # Do not infer current work from arbitrary Markdown, history or examples.
            if line is None:
                incomplete = True
                break
            if '<!--' in line or '-->' in line:
                incomplete = True
            # Notice alternate checkbox styles too, without silently narrowing the list.
            if not re.match(r'^\s*(?:[-*+]|\d+[.)])\s+\[', line):
                continue
            row = re.fullmatch(r'[-*] \[([ xX-])\] ([\w][\w.-]{0,63}) +· +(.+?)\s*', line)
            if not row or not row[3].strip() or row[2].casefold() in seen:
                incomplete = True
                continue
            state, key, title = row.groups()
            seen.add(key.casefold())
            if state == ' ':
                active.append(dict(id=key, title=title, source=name, line=number+1))
    result = dict(status='REVIEW_REQUIRED', selected=None, candidates=active,
                  sources=docs, production_ready=False)
    request = task.strip().rstrip('。！？!?.').strip()
    if incomplete or not active:
        return dict(result, reason='inspect_original')
    if not request:
        return dict(result, reason='no_request')
    # Only a bare continuation can fall back to a binding or a single open item.
    subject = re.sub(r'^(?:请)?继续\s*(?:处理)?(?:昨天的|之前的|上次的)?', '', request).strip()
    if request in ('继续', '请继续'):
        bound = set(bindings)
        if len(bound) > 1:
            return dict(result, reason='conflicting_bindings')
        matches = [r for r in active if not bound or r['id'] in bound]
        reason = 'binding' if bound else 'single_open'
    else:
        matches = [r for r in active if r['id'].casefold() == subject.casefold()]
        reason = 'id'
        # Never recover a closed or unknown ID from a mention in another title.
        if (not matches and request.startswith(('继续', '请继续')) and subject
                and subject.casefold() not in seen
                and not re.fullmatch(r'[a-zA-Z]*[-_.]?\d+[\w.-]*', subject)):
            term = re.sub(r'^(?:开发|修改|优化)(?=.{2})|(?<=..)开发$', '', subject)
            matches = [r for r in active if len(term) >= 2 and term.casefold() in r['title'].casefold()]
            reason = 'title'
    if len(matches) == 1:
        result.update(status='LOCATED', selected=matches[0]['id'], reason=reason)
    else:
        result.update(reason='ambiguous' if matches else 'no_match')
    return result


def dispatch(args):
    root=Path(args.root).resolve(strict=True)
    require(root.is_dir(),'project root required')
    if args.action == 'resume':
        return resume(root, args.source, args.task, args.bound)
    index=normalized(args.index)
    require(index.lower().endswith('.json'),'expected index JSON')
    if args.action=='audit':
        return audit(root,index)
    if args.action=='start' and not regular(root,index,missing=True):
        return audit(root,index)
    cat=ProjectIndex(root,index)
    if args.action=='check':
        return dict(status='VALID',topics=list(cat.topics),decisions=len(cat.decisions),
                    spec_digest=cat.fingerprint,production_ready=False)
    if args.action=='review':
        result=review(cat,args.against,args.base,args.full,args.path)
        result['sync_topics']=result['topics']
        result['review_questions']=['scope_and_authorization','evidence_and_exceptions','update_confirmed_design_or_explain']
        return result
    result=cat.select(args.task,args.path,args.topic,args.full or args.action=='start')
    if args.action=='start':
        result['startup']=cat.startup()
    if args.snapshot=='git':
        result['snapshot']=snapshot(root)
    if args.snapshot=='files':
        require(result['paths'],'explicit file paths required')
        result['snapshot']=dict(root=digest(str(root).encode()),files={k:file_mark(root,k) for k in result['paths']})
    if args.snapshot:
        result['action']='plan'
        result['receipt']=digest(encode(result))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    sub=parser.add_subparsers(dest='action',required=True)
    for action in ('audit','start','plan','review','check'):
        p=sub.add_parser(action,allow_abbrev=False)
        p.add_argument('--root',required=True,help='explicit trusted target project directory')
        p.add_argument('--index',default='continuity.json',help='project-relative configuration path')
        p.add_argument('--max-bytes',type=int,default=LIMIT)
        if action in ('plan','start'):
            for flag in ('task','topic'):
                p.add_argument('--'+flag,action='append',default=[])
            p.add_argument('--snapshot',choices=['git','files'])
        if action in ('plan','review','start'):
            p.add_argument('--path',action='append',default=[])
            p.add_argument('--full',action='store_true')
        if action=='review':
            which=p.add_mutually_exclusive_group()
            which.add_argument('--against',type=Path)
            which.add_argument('--base')
    locate = sub.add_parser('resume', allow_abbrev=False, help='locate a task in approved active lists only')
    locate.add_argument('--root', required=True, help='explicit trusted project root')
    locate.add_argument('--source', required=True, action='append', help='approved project-relative task list')
    locate.add_argument('--task', default='', help='current request or explicit task ID')
    locate.add_argument('--bound', action='append', default=[], help='verified session or workspace task ID')
    locate.add_argument('--max-bytes', type=int, default=LIMIT)
    args=parser.parse_args()
    try:
        result=dispatch(args)
        result.setdefault('action',args.action)
        blob=encode(result)
        require(len(blob)<=min(LIMIT,args.max_bytes),'budget exceeded; narrow scope or read sources in sections')
        sys.stdout.buffer.write(blob)
        return int(result['status'] in ('REVIEW_REQUIRED','NEEDS_SETUP'))
    except (KeyError,IndexError,TypeError,ValueError,AttributeError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
        sys.stdout.buffer.write(encode(dict(status='INVALID',error=str(exc)[:360],production_ready=False)))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
