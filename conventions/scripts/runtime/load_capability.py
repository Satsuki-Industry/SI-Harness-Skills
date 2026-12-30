"""Resolve explicit capability IDs into a bounded, read-only context bundle (Python 3.10+)."""
import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import stat
import sys


ROOT = Path(__file__).resolve().parents[3]
MAX_BYTES = 60_000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f'duplicate key: {key}')
        result[key] = value
    return result


def check_path(relative, *, optional=False):
    """Only ordinary files below the registered roots; reject junctions too."""
    path = ROOT
    for part in relative.split('/'):
        require(re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]*', part) and not part.endswith('.')
                and not PureWindowsPath(part).is_reserved(), f'invalid path: {relative}')
        path /= part
        try:
            info = path.lstat()
        except FileNotFoundError:
            if optional:
                return None
            raise
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400,
                f'linked path: {relative}')
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f'not a single regular file: {relative}')
    return path


def read_document(name):
    with check_path(name).open('rb') as f:
        data = f.read(MAX_BYTES + 1)
    require(0 < len(data) <= MAX_BYTES, f'empty or oversized resource: {name}')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ValueError(f'invalid UTF-8: {name}') from exc
    require(text.strip(), f'blank document: {name}')
    return data, text


# Only this trusted release map assigns physical ownership. Candidate manifests
# cannot register new roots, claim a missing package or choose their own role.
try:
    CATALOG = json.loads(read_document('conventions/assets/packages.json')[1], object_pairs_hook=unique)
    PACKAGES = {p: tuple(deps) for p, deps in CATALOG['packages'].items()}
    OWNERS = tuple(PACKAGES)
    NAMESPACES = CATALOG['namespaces']
    RESERVED = {key: p for p, keys in CATALOG['reserved'].items() for key in keys}
    RUNTIME_FILES = ('conventions/scripts/runtime/load_capability.py', 'conventions/assets/packages.json',
                     'media-generation/scripts/load_capability.py')
    GUARD = 'rules.guard'
    GUARD_PATH = 'conventions/modules/01-guard.md'
    BATCH_ERRORS = CATALOG['batch_errors']
    START = '<!-- capabilities:start -->'
    END = '<!-- capabilities:end -->'
    PLATFORM = CATALOG['platform_contract']
    GUIDES = {PLATFORM['default'], *PLATFORM['variants'].values()}
    SOFTWARE_RULES = {name for name, owner in RESERVED.items()
                      if owner == RESERVED['flow.dev'] and name.startswith('rules.')}
    TEMPLATES = frozenset(CATALOG['templates'])
    require('conventions' in PACKAGES and set(OWNERS) == set(CATALOG['reserved'])
            and all(set(deps) <= PACKAGES.keys() for deps in PACKAGES.values())
            and set(NAMESPACES.values()) <= PACKAGES.keys(), 'invalid package providers')
    require(len(RESERVED) == sum(map(len, CATALOG['reserved'].values())), 'duplicate package reservation')
except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
    if __name__ != '__main__':
        raise ValueError(f'invalid package registry: {exc}') from exc
    print(f'invalid package registry: {exc}', file=sys.stderr)
    raise SystemExit(2)


def provider_for(name):
    return RESERVED.get(name, NAMESPACES.get(name.partition('.')[0]))


def policy_id(name):
    return name.startswith('rules.')


def flow_id(name):
    return name.startswith('flow.')


def qualify(owner, item, tool=False):
    head = item.partition('/')[0]
    full = item if head in OWNERS else f'{owner}/{item}'
    parts = full.split('/')
    require(len(parts) >= 3, f'invalid resource: {full}')
    if tool:
        require(parts[1] == 'scripts' and full.endswith('.py'), f'invalid tool: {full}')
    elif full not in TEMPLATES:
        require(parts[1] in ('modules', 'references') and full.endswith(('.md', '.txt'))
                and not full.lower().endswith('.local.md'), f'invalid document: {full}')
    return full


def items(value):
    require(isinstance(value, list) and all(isinstance(v, str) and v for v in value), 'expected string list')
    return value


def flatten(groups):
    resolved = {}

    def expand(values, chain=()):
        result = []
        for value in items(values):
            if not value.startswith('@'):
                result.append(value)
                continue
            name = value[1:]
            require(name in groups and name not in chain, f'unknown group or cycle: {chain} -> {name}')
            if name not in resolved:
                resolved[name] = expand(groups[name], chain + (name,))
            result.extend(resolved[name])
        return list(dict.fromkeys(result))

    for key in groups:
        expand(['@' + key])
    return expand


def registry():
    caps, aliases = {}, {}
    for owner in OWNERS:
        path = check_path(f'{owner}/assets/capabilities.json', optional=owner != 'conventions')
        if path is None:
            continue
        data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)
        require(set(data) == {'version', 'owner', 'groups', 'capabilities', 'aliases'}
                and type(data['version']) is int and data['version'] == 1 and data['owner'] == owner
                and data['capabilities'] and isinstance(data['groups'], dict), f'invalid manifest: {owner}')
        expand = flatten(data['groups'])
        for key, cap in data['capabilities'].items():
            require(re.fullmatch(r'[a-z][a-z0-9.-]*', key) and key not in caps and key not in aliases,
                    f'invalid or duplicate capability: {key}')
            require(not set(cap) - {'name', 'entry', 'required', 'options', 'required_options', 'rules', 'tools',
                                    'max_references', 'batch_scope', 'batch_peers', 'requires'},
                    f'unknown fields: {key}')
            scoped = 'batch_scope' in cap and not (policy_id(key) or flow_id(key))
            require(('batch_peers' in cap) == scoped, f'missing or misplaced batch_peers: {key}')
            items(cap.get('requires', []))
            if 'max_references' in cap:
                require(type(cap['max_references']) is int and cap['max_references'] >= 0, f'invalid budget: {key}')
            require(cap['name'] and cap['entry'] in expand(cap['required']), f'missing entry: {key}')
            options = cap.get('options', {})
            require(set(items(cap.get('required_options', []))) <= options.keys(), f'unknown option: {key}')
            if 'batch_scope' in cap:
                scope = cap['batch_scope']
                require(re.fullmatch(r'\$?[a-z][a-z0-9_-]*', scope), f'invalid batch scope: {key}')
                if scope.startswith('$'):
                    require(scope[1:] in cap.get('required_options', []), f'scope option must be required: {key}')
            for values in options.values():
                require(values, f'empty option: {key}')
                for resources in values.values():
                    expand(resources)
            for rule in cap.get('rules', []):
                require(rule['when'] and not set(rule) - {'when', 'require', 'load', 'requires', 'allow'}, f'invalid rule: {key}')
                if 'allow' in rule:
                    require(flow_id(key) and items(rule['allow']), f'invalid flow supplements: {key}')
                items(rule.get('requires', []))
                for k, v in rule['when'].items():
                    # A null condition matches an omitted optional selector, never the text "null".
                    omitted = v is None and k not in cap.get('required_options', [])
                    require(k in options and (omitted or v in options[k]), f'invalid condition: {k}={v}')
                for spec in items(rule.get('require', [])):
                    k, sep, v = spec.partition('=')
                    require(k in options and (not sep or v in options[k]), f'invalid requirement: {spec}')
                expand(rule.get('load', []))
            caps[key] = (owner, cap, expand)
        for alias, target in data['aliases'].items():
            # Legacy task IDs such as 3d-generation may start with a digit, unlike canonical IDs.
            require(re.fullmatch(r'[a-z0-9][a-z0-9.-]*', alias) and alias not in aliases and alias not in caps
                    and target.partition(':')[0] in data['capabilities'],
                    f'invalid or duplicate alias: {alias}')
            aliases[alias] = target
        # A partial installation must not let another owner answer a missing
        # provider's qualified requests. Preserve unqualified and extension IDs.
        for name in (*data['capabilities'], *data['aliases']):
            provider = provider_for(name)
            require(provider == owner or (provider is None and not (policy_id(name) or flow_id(name))),
                    f'reserved namespace: {name} cannot be declared by {owner}')
    missing = set(OWNERS) - {row[0] for row in caps.values()}
    for key, (owner, cap, _) in caps.items():
        peers = cap.get('batch_peers')
        if peers is None:
            continue
        require(isinstance(peers, list) and all(isinstance(p, str) for p in peers)
                and len(set(peers)) == len(peers), f'invalid batch_peers: {key}')
        for peer in peers:
            provider = provider_for(peer)
            registered = caps[peer][0] == provider if peer in caps else provider in missing
            require(registered and provider not in (None, owner) and not (policy_id(peer) or flow_id(peer))
                    and peer not in aliases and re.fullmatch(r'[a-z][a-z0-9-]*(\.[a-z0-9-]+)+', peer),
                    f'invalid batch peer for {key}: {peer}')
    require(GUARD in caps and caps[GUARD][0] == 'conventions', 'missing rules.guard')
    guard = resolve(GUARD, caps, aliases)
    require(guard['paths'] == [GUARD_PATH] and not guard['requires'] and not guard['tools'],
            'invalid mandatory rules.guard')
    return caps, aliases


def resolve(spec, caps, aliases):
    key, sep, raw = aliases.get(spec, spec).partition(':')
    require(key in caps, f'unknown capability: {key}')
    owner, cap, expand = caps[key]
    choices = cap.get('options', {})
    opts = {}
    for pair in raw.split(',') if sep else []:
        k, eq, v = pair.partition('=')
        require(eq and k not in opts and v in choices.get(k, {}), f'invalid or duplicate option: {pair}')
        opts[k] = v
    required = list(cap.get('required_options', []))
    requires = list(cap.get('requires', []))
    docs = cap['required'].copy()
    for k in choices:
        if k in opts:
            docs.extend(choices[k][opts[k]])
    for rule in cap.get('rules', []):
        if all(opts.get(k) == v for k, v in rule['when'].items()):
            required.extend(rule.get('require', []))
            requires.extend(rule.get('requires', []))
            docs.extend(rule.get('load', []))
    for constraint in required:
        k, eq, v = constraint.partition('=')
        require(k in opts and (not eq or opts[k] == v), f'{key} requires {constraint}')
    return {'id': key, 'options': opts, 'requires': list(dict.fromkeys(requires)),
            'paths': [qualify(owner, p) for p in expand(docs)],
            'tools': [qualify(owner, t, True) for t in items(cap.get('tools', []))]}


def absent_provider(spec, missing):
    """Only canonical, qualified references can be deferred in a partial inventory."""
    key = spec.partition(':')[0]
    prefix, _, name = key.partition('.')
    return bool(name) and provider_for(key) in missing


def expand_requests(requests, caps, aliases, *, inventory_missing=()):
    """Expand selected edges only. Keep explicit requests separate from automatic context."""
    ordered = {}

    def visit(request, stack=()):
        key = request['id']
        require(key not in stack, 'capability cycle: ' + ' -> '.join((*stack, key)))
        identity = (key, tuple(sorted(request['options'].items())))
        if identity in ordered:
            return
        for spec in request['requires']:
            # Only --check on a partial tree passes inventory_missing. Actual
            # requests (including --plan and reuse) must resolve every dependency.
            if inventory_missing and not policy_id(key) and absent_provider(spec, inventory_missing):
                continue
            child = resolve(spec, caps, aliases)
            require(not policy_id(key) or policy_id(child['id']),
                    f'policy cannot initiate a workflow or specialist: {key} -> {spec}')
            visit(child, (*stack, key))
        ordered[identity] = request

    visit(resolve(GUARD, caps, aliases))
    for request in requests:
        visit(request)
    return list(ordered.values())


def bundle_paths(expanded, caps):
    """Load installed handoff supplements only for the selected work."""
    owners = {caps[r['id']][0] for r in expanded} - {'conventions'}
    eligible = {row[0] for row in caps.values()}
    if owners:
        software = RESERVED['flow.dev']
        if owners == {software}:
            eligible = owners
        elif software not in owners:
            eligible.discard(software)
    paths = {}
    for req in expanded:
        paths.update(dict.fromkeys(req['paths']))
        if req['id'] == 'rules.common':
            for owner, entries in CATALOG['handoff'].items():
                if owner in eligible:
                    for selector, path in entries.items():
                        key, _, value = selector.partition('=')
                        if req['options'].get(key) == value:
                            paths[qualify(owner, path)] = None
    return list(paths)


def table(caps, owner):
    lines = [START, '| 能力 ID | 任务与手动入口 | 选项（* 必填） |', '|---|---|---|']
    for key, (skill, cap, _) in caps.items():
        if skill != owner:
            continue
        opts = []
        for k, choices in cap.get('options', {}).items():
            mark = '*' if k in cap.get('required_options', []) else ''
            opts.append(f'`{k}{mark}={"/".join(choices)}`')
        lines.append(f"| `{key}` | [{cap['name']}]({cap['entry']}) | {'；'.join(opts) or '—'} |")
    return '\n'.join([*lines, END])


def handoff_requested(expanded):
    return any(r['id'] == 'rules.common' and r['options'].get('handoff') in ('true', 'relocate') for r in expanded)


def compatible(expanded, caps, aliases):
    """Restrict the resolved graph, including descendants and canonicalized aliases."""
    flows = [r for r in expanded if flow_id(r['id'])]
    require(len(flows) <= 1, 'choose one pipeline node per request')
    specialists = [r for r in expanded if not (policy_id(r['id']) or flow_id(r['id']))
                   and caps[r['id']][0] != 'conventions']  # Local extensions of the policy-only core.
    ids = {r['id'] for r in expanded}
    policy = {key for key in ids if policy_id(key)}
    handoff = handoff_requested(expanded)
    if handoff:
        for req in specialists:
            key = req['id']
            allowed = CATALOG['diagnostics'].get(key)
            require(allowed is not None and allowed.items() <= req['options'].items(),
                    f'incompatible with read-only handoff: {key}; obtain authorization for a separate task')
    if 'flow.dev' in ids:
        require(policy <= SOFTWARE_RULES | {GUARD, 'rules.common'} and not specialists,
                'incompatible with software development')
    elif flows or specialists:
        require(not policy & SOFTWARE_RULES, 'incompatible software and production scope')
    if ids & {'flow.review', 'rules.review'}:
        allowed = {'flow.review', 'rules.review', 'rules.project', 'rules.retention', 'rules.guard', 'rules.common',
                   'rules.product', 'rules.asset', 'rules.video', 'rules.video-qc', 'rules.input'}
        require(ids <= allowed, 'incompatible with read-only review')
    if flows:
        flow = flows[0]
        key, opts = flow['id'], flow['options']
        routing = key in CATALOG['intake'] and not opts.get('stage')
        admission = opts.get('stage') == 'admit'
        if handoff:
            require(key in ('flow.review', 'flow.video') or (key == 'flow.dev' and opts == {'step': 'continuity'})
                    or (routing and not opts) or (admission and opts == {'stage': 'admit'}),
                    f'incompatible with read-only handoff: {key} {opts}; obtain authorization for a separate task')
        if admission or routing:
            require(not specialists, 'incompatible specialist during routing or admission')
        allowed = list(flow['requires'])
        missing = set(OWNERS) - {row[0] for row in caps.values()}
        for rule in caps[key][1].get('rules', []):
            if all(opts.get(k) == v for k, v in rule['when'].items()):
                # A permitted supplement is not a prerequisite. Explicit requests
                # were already resolved before entering this compatibility check.
                allowed.extend(spec for spec in rule.get('allow', []) if not absent_provider(spec, missing))
        # Explicit refinements can add selectors (e.g. platform), never contradict
        # the method chosen by the stage. Unmentioned actions are separate tasks.
        methods = [resolve(spec, caps, aliases) for spec in allowed]
        for req in specialists:
            require(any(req['id'] == m['id'] and all(req['options'].get(k, v) == v
                        for k, v in m['options'].items()) for m in methods),
                    f"incompatible with {key} {opts}: {req['id']}; select the matching branch or a separate task")

    scopes = {}
    video = {}
    for req in expanded:
        owner, cap, _ = caps[req['id']]
        scope = cap.get('batch_scope')
        if scope:
            if scope.startswith('$'):
                scope = req['options'][scope[1:]]
            require(scopes.setdefault(owner, scope) == scope, f'incompatible batch scopes for {owner}')
        if req['id'] == PLATFORM['capability']:
            for k, v in req['options'].items():
                require(video.setdefault(k, v) == v, f'incompatible video option: {k}')
    conflicts = set()
    for req in specialists:
        owner, cap, _ = caps[req['id']]
        peers = cap.get('batch_peers')
        if peers is not None and any(caps[r['id']][0] != owner and r['id'] not in peers for r in specialists):
            conflicts.add(owner)
    if conflicts:
        raise ValueError(next((msg for name, msg in BATCH_ERRORS.items() if name in conflicts),
                              'incompatible cross-owner batch'))


def reference_counts(paths, expanded, prior=()):
    expected = {PLATFORM['variants'].get(req['options'][PLATFORM['selector']], PLATFORM['default'])
                for req in expanded
                if req['id'] == PLATFORM['capability'] and req['options'].get('platform') == PLATFORM['platform']}
    require(len(expected) <= 1 and GUIDES.intersection(paths) == expected,
            'missing or incompatible H3 platform contract')
    require(len(GUIDES.intersection(set(paths).union(prior))) <= 1, 'incompatible H3 guides across reuse')
    counts = {'policy': 0, 'platform': 0, 'professional': 0}
    for path in set(paths).union(prior):
        if path.split('/')[1] == 'references':
            group = ('policy' if path.startswith('conventions/references/') or
                     path.split('/')[1:3] in (['references', 'development'], ['references', 'production']) or
                     path.partition('/')[0] == RESERVED['rules.input'] else
                     'platform' if path in GUIDES else 'professional')
            counts[group] += 1
    return counts


def reference_limit(expanded, caps):
    return min((caps[req['id']][1]['max_references'] for req in expanded
                if 'max_references' in caps[req['id']][1]), default=None)


def visible_resources(stream, caps, aliases, current):
    """Accept only an explicitly supplied full response, never a pathname or plan."""
    raw = stream.read(MAX_BYTES + 1)
    require(0 < len(raw) <= MAX_BYTES, 'reuse input must be one full bundle within 60000 bytes')
    try:
        result = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise ValueError('invalid reuse input; provide the original UTF-8 bundle') from exc
    require(isinstance(result, dict) and result.get('plan') is False and result.get('production_action') == 'none'
            and isinstance(result.get('resources'), list) and result['resources'], 'reuse requires a full bundle')
    visible = {}
    total = 0
    for doc in result['resources']:
        require(isinstance(doc, dict) and doc.get('reused') is False and isinstance(doc.get('text'), str)
                and isinstance(doc.get('path'), str) and doc['path'] not in visible, 'invalid or partial reuse input')
        name = doc['path']
        require(name.split('/')[0] in OWNERS and qualify(name.split('/')[0], name) == name,
                'invalid reuse path')
        data = doc['text'].encode('utf-8')
        digest = hashlib.sha256(data).hexdigest()
        require(data and len(data) == doc.get('bytes') and digest == doc.get('sha256'), 'reuse content mismatch')
        visible[doc['path']] = digest
        total += len(data)
    require(next(iter(visible)) == GUARD_PATH and total == result.get('body_bytes'), 'incomplete reuse input')
    # Re-resolve the prior requests, including indirect prompt dependencies.
    # An omitted selector in a supplement must not drop the original task limit.
    requests = result.get('requests')
    require(isinstance(requests, list) and 1 <= len(requests) <= 16, 'invalid reuse requests')
    for req in requests:
        require(isinstance(req, dict) and isinstance(req.get('options'), dict)
                and req.get('id') in caps, 'invalid reuse request')
        options = ','.join(f'{k}={v}' for k, v in req['options'].items())
        spec = req['id'] + (':' + options if options else '')
        require(resolve(spec, caps, aliases) == req, 'stale or invalid reuse request')
    expanded = expand_requests(requests, caps, aliases)
    compatible(expanded, caps, aliases)
    if handoff_requested(expanded) or handoff_requested(current):
        compatible(expand_requests([*expanded, *current], caps, aliases), caps, aliases)
    limit = reference_limit(expanded, caps)
    require(result.get('dependencies') == [r for r in expanded if r not in requests]
            and list(visible) == bundle_paths(expanded, caps)
            and 'max_references' in result and result['max_references'] == limit,
            'incomplete or inconsistent reuse bundle')
    return visible, limit


def check(caps, aliases, *, strict=False):
    owners = {row[0] for row in caps.values()}
    missing = sorted(set(OWNERS) - owners)
    if strict:
        require(not missing, f'missing suite owners: {missing}')
        for path in RUNTIME_FILES:
            require(check_path(path).stat().st_size, f'empty loader entry: {path}')
    checked = set()
    for owner, entries in CATALOG['handoff'].items():
        if owner in owners:
            for path in entries.values():
                read_document(qualify(owner, path))
    for key, (owner, cap, expand) in caps.items():
        docs = cap['required'].copy()
        for values in cap.get('options', {}).values():
            for extra in values.values():
                docs.extend(extra)
        for rule in cap.get('rules', []):
            docs.extend(rule.get('load', []))
        for name in expand(docs):
            path = qualify(owner, name)
            if path.partition('/')[0] in missing:
                continue  # Cross-owner resource; unavailable requests still fail in bundle().
            if path not in checked:
                read_document(path)
                checked.add(path)
        for tool in items(cap.get('tools', [])):
            check_path(qualify(owner, tool, True))
        # Validate even dormant branches; sibling branches need not be compatible in one batch.
        for source in (cap, *cap.get('rules', [])):
            for spec in source.get('allow', []):
                if absent_provider(spec, missing):
                    continue
                supplement = resolve(spec, caps, aliases)
                require(not (policy_id(supplement['id']) or flow_id(supplement['id'])), f'invalid supplement: {spec}')
            for spec in source.get('requires', []):
                if not policy_id(key) and absent_provider(spec, missing):
                    continue
                child = resolve(spec, caps, aliases)
                require(not policy_id(key) or policy_id(child['id']),
                        f'policy cannot invoke {spec}')
                expand_requests([child], caps, aliases, inventory_missing=missing)
        if strict and flow_id(key):
            # Check each declared branch with its required stage, including indirect edges.
            for rule in [{}] + cap.get('rules', []):
                selectors = {k: v for k, v in rule.get('when', {}).items() if v is not None}
                for constraint in rule.get('require', []):
                    k, eq, v = constraint.partition('=')
                    if eq:
                        require(selectors.setdefault(k, v) == v, f'contradictory selector: {key}')
                suffix = ','.join(f'{k}={v}' for k, v in selectors.items())
                node = resolve(key + (':' + suffix if suffix else ''), caps, aliases)
                compatible(expand_requests([node], caps, aliases), caps, aliases)
        if key == PLATFORM['capability']:
            for mode in cap['options'][PLATFORM['selector']]:
                video = resolve(f"{key}:platform={PLATFORM['platform']},{PLATFORM['selector']}={mode}", caps, aliases)
                reference_counts(video['paths'], [video])
    for alias in aliases:
        resolve(alias, caps, aliases)
    for owner in sorted(owners):
        text = check_path(f'{owner}/SKILL.md').read_text(encoding='utf-8')
        if strict:
            front = text.split('---', 2)
            require(len(front) == 3 and not front[0] and f'name: {owner}' in front[1].splitlines()
                    and re.search(r'^description: \S', front[1], re.M), f'invalid discovery metadata: {owner}')
        require(text.count(START) == text.count(END) == 1 and table(caps, owner) in text,
                f'stale catalog: {owner}/SKILL.md; regenerate with --table {owner}')
    return {'capabilities': len(caps), 'aliases': len(aliases), 'complete_suite': not missing,
            'missing_owners': missing, 'production_action': 'none'}


def bundle(args, caps, aliases):
    require(1 <= len(args.requests) <= 16, 'supply 1–16 capability requests')
    require(0 < args.max_bytes <= MAX_BYTES, f'byte limit must be 1–{MAX_BYTES}')
    require(all(re.fullmatch('[0-9a-f]{64}', h) for h in args.seen), 'invalid SHA-256')
    requests = [resolve(spec, caps, aliases) for spec in args.requests]
    expanded = expand_requests(requests, caps, aliases)
    compatible(expanded, caps, aliases)
    tools = list(dict.fromkeys(t for req in expanded for t in req['tools']))
    for tool in tools:
        check_path(tool)
    paths = bundle_paths(expanded, caps)
    visible, prior_limit = visible_resources(sys.stdin.buffer, caps, aliases, expanded) if args.reuse_stdin else ({}, None)
    limits = (reference_limit(expanded, caps), prior_limit)
    limit = min((value for value in limits if value is not None), default=None)
    counts = reference_counts(paths, expanded)
    charged = reference_counts(paths, expanded, visible) if visible else counts
    over_refs = limit is not None and charged['professional'] > limit
    if not args.plan:
        require(not over_refs, f"{charged['professional']} professional references exceed budget {limit}; narrow task scope")
    docs, size = [], 0
    for name in paths:
        data, text = read_document(name)
        digest = hashlib.sha256(data).hexdigest()
        reuse = digest in args.seen or visible.get(name) == digest
        doc = {'path': name, 'sha256': digest, 'bytes': len(data), 'reused': reuse}
        if not doc['reused']:
            size += len(data)
            doc['text'] = text
        docs.append(doc)
    result = {'production_action': 'none', 'plan': False, 'requests': requests,
              'dependencies': [req for req in expanded if req not in requests],
              'resources': docs, 'tools': tools, 'body_bytes': size,
              'reused_bytes': sum(doc['bytes'] for doc in docs if doc['reused']),
              'reference_count': sum(counts.values()), 'reference_counts': counts, 'max_references': limit}
    if visible:
        result['task_reference_counts'] = charged
    wire = encode(result)
    if args.plan:
        # Measure the same serialization as a real response, then return metadata only.
        for doc in docs:
            doc.pop('text', None)
        reasons = ['references'] if over_refs else []
        if len(wire) > args.max_bytes:
            reasons.append('bytes')
        result.update(plan=True, bundle_bytes=len(wire), over_budget=reasons)
        return encode(result)
    require(len(wire) <= args.max_bytes,
            f'need {len(wire)} bytes, limit {args.max_bytes}; use --plan, split tasks or read listed files')
    return wire


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--check-suite', action='store_true', help='Check all owners and catalogs registered for this version. Does not verify a release fingerprint.')
    mode.add_argument('--table', choices=OWNERS)
    mode.add_argument('--catalog', action='store_true')
    mode.add_argument('--plan', action='store_true')
    parser.add_argument('--seen', action='append', default=[], metavar='SHA256')
    parser.add_argument('--reuse-stdin', action='store_true', help='Confirm prior full bundle still visible; read original UTF-8 JSON via stdin')
    parser.add_argument('--max-bytes', type=int, default=MAX_BYTES)
    parser.add_argument('requests', nargs='*', metavar='ID[:KEY=VALUE,...]')
    args = parser.parse_args()
    try:
        caps, aliases = registry()
        if args.table or args.catalog or args.check or args.check_suite:
            require(not args.requests and not args.seen and not args.reuse_stdin, 'index commands do not load requests')
        if args.table:
            require(any(row[0] == args.table for row in caps.values()), 'owner not registered')
            output = (table(caps, args.table) + '\n').encode('utf-8')
        elif args.catalog:
            output = encode({'capabilities': {k: {'owner': owner, 'name': c['name'], 'entry': c['entry'],
                             'requires': c.get('requires', []),
                             'batch_scope': c.get('batch_scope'),
                             'options': {n: list(v) for n, v in c.get('options', {}).items()},
                             'required_options': c.get('required_options', []), 'rules': c.get('rules', [])}
                             for k, (owner, c, _) in caps.items()}, 'aliases': aliases})
        elif args.check or args.check_suite:
            output = encode(check(caps, aliases, strict=args.check_suite))
        else:
            output = bundle(args, caps, aliases)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(output)


if __name__ == '__main__':
    main()
