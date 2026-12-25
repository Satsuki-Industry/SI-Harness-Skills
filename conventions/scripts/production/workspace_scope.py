"""Audit only Agent-owned trees; human indexes are read-only derived views, never task state."""
from __future__ import annotations
from functools import lru_cache
import fnmatch
import os
from pathlib import Path

AGENT = 'AGENT'
HUMAN = 'HUMAN'
ASSETS = 'ASSETS'
SHARED_NAMES = ('ASSETS', 'DOCS', 'DELIVERABLES')
LEGACY_PAIRS = (('Agent工作', '人工制作'),)
PAIRS = ((AGENT, HUMAN),) + LEGACY_PAIRS


def _linked(path):
    return path.is_symlink() or path.is_junction()


def _shared_v2(container):
    navigation = container / 'README.md'
    if _linked(navigation) or not navigation.is_file():
        return False
    with navigation.open(encoding='utf-8-sig', errors='replace') as stream:
        return '<!-- layout: shared-project-v2 -->' in stream.read(4096)


def audit_root(given):
    selected = Path(given).absolute()
    if any(_linked(part) for part in (selected, *selected.parents)):
        raise ValueError('Audit root must not traverse a linked directory')
    root = selected.resolve(strict=True)
    if not root.is_dir():
        raise ValueError('Audit root must be a directory')
    # Check outer boundaries first. A selected subtree must neither become a new
    # legacy project nor implicitly grant permission to scan its siblings.
    for ancestor in reversed((root, *root.parents)):
        parent = ancestor.parent
        if any(ancestor == parent / name for name in SHARED_NAMES):
            if ((parent / AGENT).is_dir() and (parent / HUMAN).is_dir()) or _shared_v2(parent):
                raise ValueError('shared workspace or descendant is not an Agent audit root')
        for agent_name, human_name in PAIRS:
            agent, human = parent / agent_name, parent / human_name
            if ancestor == human and (agent.is_dir() or (agent_name == AGENT and _shared_v2(parent))):
                raise ValueError('human workspace or descendant is not an Agent audit root')
            if ancestor == agent and (human.exists() or _linked(human) or (agent_name == AGENT and _shared_v2(parent))):
                if _linked(human) or not human.is_dir():
                    raise ValueError('incomplete or linked human workspace')
                if root != agent:
                    raise ValueError('Select the project container or Agent root, not a workspace subtree')
                return root
    if _shared_v2(root) and not ((root / AGENT).is_dir() and (root / HUMAN).is_dir()):
        raise ValueError('incomplete shared-project-v2 workspace pair')
    complete = [(root / agent, root / human) for agent, human in PAIRS if (root / agent).exists() and (root / human).exists()]
    present = any((root / name).exists() for pair in PAIRS for name in pair)
    legacy_state = (root / '00_SPEC/pipeline_state.md').is_file()
    if len(complete) > 1:
        raise ValueError('ambiguous English and legacy workspace pairs')
    if complete:
        agent, human = complete[0]
        if legacy_state:
            raise ValueError('ambiguous legacy state and split workspace; select the actual Agent root explicitly')
        if _linked(agent) or _linked(human) or not agent.is_dir() or not human.is_dir():
            raise ValueError('split roots must be ordinary independent directories')
        return agent.resolve(strict=True)
    if present and not legacy_state:
        raise ValueError('incomplete human/Agent workspace pair')
    return root


def is_owned(root, path):
    root = Path(root).resolve(strict=True)
    path = Path(path)
    try:
        rel = path.relative_to(root)
        if '..' in rel.parts:
            return False
        current = root
        for part in rel.parts:
            current = current / part
            if _linked(current):
                return False
        return path.resolve(strict=True).is_relative_to(root)
    except (ValueError, OSError, RuntimeError):
        return False


def layout_roots(given):
    agent = audit_root(given)
    for agent_name, human_name in PAIRS:
        if agent != agent.parent / agent_name:
            continue
        human = agent.parent / human_name
        ascii_layout = agent_name == AGENT
        version = 2 if ascii_layout and _shared_v2(agent.parent) else 1
        if _linked(human) or ((human.exists() or version == 2) and not human.is_dir()):
            raise ValueError('Incomplete or linked human workspace cannot be reinterpreted as a legacy project')
        if not human.is_dir():
            continue
        shared_roots = {name.lower(): agent.parent / name for name in (SHARED_NAMES if version == 2 else ('ASSETS',))} if ascii_layout else {}
        return {'kind': 'ascii-shared' if ascii_layout else 'legacy-split',
                'version': version, 'container': agent.parent, 'agent': agent, 'human': human,
                'shared': agent.parent / ASSETS if ascii_layout else None, 'shared_roots': shared_roots}
    return {'kind':'legacy-single', 'version':0, 'container':agent, 'agent':agent, 'human':None, 'shared':None, 'shared_roots':{}}


def render_task_references(given, text):
    """Render only the new task copy; never mutate legacy schemas, templates or source files."""
    import re
    if layout_roots(given)['kind'] != 'ascii-shared':
        return text
    text = re.sub(r'(?<![A-Za-z0-9_./-])04_ASSETS(?=/|[\s`\"\u0027,}:]|$)', '../ASSETS', text)
    if layout_roots(given)['version'] >= 2:
        text = text.replace('00_SPEC/project_spec.md', '../DOCS/project_spec.md')
        text = re.sub(r'(?<![A-Za-z0-9_./-])01_DOC/', '../DOCS/', text)
    return text


def is_shared_reference(given, path):
    try:
        return any(shared.is_dir() and not _linked(shared) and Path(path).resolve().is_relative_to(shared.resolve(strict=True)) for shared in layout_roots(given)['shared_roots'].values())
    except (OSError, ValueError, RuntimeError):
        return False


def is_human_reference(given, path):
    """Classify an explicitly referenced sibling-human path; do not read or validate its content."""
    try:
        human = layout_roots(given)['human']
        if human is None or _linked(human) or not human.is_dir():
            return False
        return Path(path).resolve().is_relative_to(human.resolve(strict=True))
    except (OSError, ValueError, RuntimeError):
        return False


def _raise(error):
    raise error


def ascii_relative_path(relative):
    import re
    parts = str(relative).replace('\\', '/').split('/')
    reserved = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}
    return all(part and part not in ('.', '..') and re.fullmatch(r'[A-Za-z0-9_.-]+', part) and not part.endswith(('.', ' ')) and part.split('.')[0].upper() not in reserved for part in parts)


def walk_paths(root, start=None):
    root = Path(root).resolve(strict=True)
    start = root if start is None else Path(start)
    if not is_owned(root, start) or not start.is_dir():
        return
    for base, dirs, files in os.walk(start, topdown=True, followlinks=False, onerror=_raise):
        dirs[:] = sorted(name for name in dirs if is_owned(root, Path(base) / name))
        for name in dirs + sorted(files):
            path = Path(base) / name
            if is_owned(root, path):
                yield path


def walk_files(root, start=None):
    root = Path(root).resolve(strict=True)
    start = root if start is None else Path(start)
    if not is_owned(root, start) or not start.is_dir():
        return
    for base, dirs, files in os.walk(start, topdown=True, followlinks=False, onerror=_raise):
        dirs[:] = sorted(name for name in dirs if is_owned(root, Path(base) / name))
        for name in sorted(files):
            path = Path(base) / name
            if is_owned(root, path) and path.is_file():
                yield path


def glob_match(relative, pattern):
    parts = tuple(Path(relative).as_posix().split('/'))
    tokens = tuple(pattern.replace('\\', '/').split('/'))
    @lru_cache(None)
    def match(i, j):
        if j == len(tokens):
            return i == len(parts)
        if tokens[j] == '**':
            return match(i, j + 1) or (i < len(parts) and match(i + 1, j))
        return i < len(parts) and fnmatch.fnmatch(parts[i], tokens[j]) and match(i + 1, j + 1)
    return match(0, 0)


def human_index(container, *, max_entries=1000, max_depth=3):
    return content_index(container, kind='human', max_entries=max_entries, max_depth=max_depth)


def shared_index(container, *, max_entries=1000, max_depth=3):
    return content_index(container, kind='shared', max_entries=max_entries, max_depth=max_depth)


def content_index(container, *, kind='human', max_entries=1000, max_depth=3):
    root = Path(container).absolute()
    layout = layout_roots(root)
    if kind not in ('human', 'shared', 'docs', 'deliverables'):
        raise ValueError('Unknown content index kind')
    agent = layout['agent']
    human = layout['human'] if kind == 'human' else layout['shared'] if kind == 'shared' else layout['shared_roots'].get(kind)
    if agent == root or human is None or not human.is_dir() or _linked(human):
        raise ValueError(kind + ' index requires an explicit complete split workspace')
    if type(max_entries) is not int or max_entries < 1 or type(max_depth) is not int or max_depth < 0:
        raise ValueError('index limits must be nonnegative depth and positive entry count')
    entries, warnings, truncated = [], [], False
    for base, dirs, files in os.walk(human, topdown=True, followlinks=False, onerror=lambda e: warnings.append(str(e))):
        relative = Path(base).relative_to(human)
        depth = len(relative.parts)
        allowed_dirs = sorted(name for name in dirs if not _linked(Path(base) / name))
        if depth >= max_depth:
            truncated = truncated or bool(allowed_dirs)
            dirs[:] = []
        else:
            dirs[:] = allowed_dirs
        for name in sorted(files):
            path = Path(base) / name
            if _linked(path):
                continue
            if len(entries) >= max_entries:
                truncated = True
                dirs[:] = []
                break
            entries.append({'path': path.relative_to(human).as_posix(), 'type': path.suffix.lower()})
        if len(entries) >= max_entries and truncated:
            break
    return {'kind': kind + '-content-index', kind + '_root': str(human), 'entries': entries,
            'truncated': truncated, 'warnings': warnings,
            'scope': 'File discovery only; no content hashes, approval, task status or production validation'}


def main():
    import argparse
    import json
    parser = argparse.ArgumentParser(description='List human-owned content without auditing, hashing or changing it')
    parser.add_argument('project_root', type=Path)
    parser.add_argument('--render-template', type=Path, help='Render a new task copy to stdout; do not modify the template')
    parser.add_argument('--kind', choices=('human', 'shared', 'docs', 'deliverables'), default='human')
    parser.add_argument('--max-entries', type=int, default=1000)
    parser.add_argument('--max-depth', type=int, default=3)
    args = parser.parse_args()
    try:
        if args.render_template is not None:
            print(render_task_references(args.project_root, args.render_template.read_text(encoding='utf-8')), end='')
            return 0
        result = content_index(args.project_root, kind=args.kind, max_entries=args.max_entries, max_depth=args.max_depth)
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({'kind': args.kind + '-content-index', 'index_error': str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
