"""Read-only review of explicit, action-level handoffs from a trusted task record (Python 3.10+).

Read one JSON projection on stdin. The caller selects authorized paths and declares
adoption and evidence. Matching bytes do not authenticate approvals, prove the
completeness of the projection or grant permission to execute an action.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

from project_context import LIMIT, MAX_DOCUMENT, digest, encode, file_mark, normalized, require, unique

STATES = ('pending', 'running', 'candidate', 'accepted', 'failed', 'cancelled', 'superseded')
KINDS = ('required', 'optional', 'impact', 'uncertain')


def label(value):
    require(isinstance(value, str) and 0 < len(value) <= 96 and value == value.strip()
            and value.isprintable(), 'invalid action ID or version')


def checksum(value):
    require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value), 'invalid SHA-256')


def fields(row, required, optional=()):
    require(isinstance(row, dict) and required <= row.keys() <= required.union(optional),
            'missing or unexpected field')


def validate(request):
    """Validate the entire projection before opening any artifacts."""
    fields(request, {'actions'})
    actions = request['actions']
    require(isinstance(actions, dict) and 1 <= len(actions) <= 128, 'supply 1 to 128 actions')
    for name, row in actions.items():
        label(name)
        fields(row, {'status'}, {'uses', 'output', 'reads', 'writes'})
        require(row['status'] in STATES, 'unknown action status')
        uses = row.get('uses', [])
        require(isinstance(uses, list) and len(uses) <= 128, 'invalid uses')
        seen = set()
        for edge in uses:
            fields(edge, {'action', 'kind'}, {'version', 'sha256'})
            label(edge['action'])
            require(edge['kind'] in KINDS, 'unknown dependency kind')
            require(edge['action'] not in seen, 'duplicate dependency')
            seen.add(edge['action'])
            require(('version' in edge) == ('sha256' in edge), 'incomplete input pin')
            if 'version' in edge:
                label(edge['version'])
                checksum(edge['sha256'])
        if 'output' in row:
            out = row['output']
            fields(out, {'path', 'sha256', 'version'}, {'evidence'})
            label(out['version'])
            checksum(out['sha256'])
            path = normalized(out['path'])
            if 'evidence' in out:
                evidence = out['evidence']
                fields(evidence, {'path', 'sha256', 'candidate_sha256'})
                require(normalized(evidence['path']).casefold() != path.casefold(), 'self evidence')
                checksum(evidence['sha256'])
                checksum(evidence['candidate_sha256'])
    return actions


def conflicts(actions):
    """Compare caller-declared logical scopes only. A snapshot is never a lock."""
    entries = []
    clashes = {key:set() for key in actions}
    declared = set()

    def add(key, resource, writing):
        path = normalized(resource)
        require(len(path) <= 512 and len(entries) < 1024, 'resource budget exceeded')
        entries.append((path.casefold()+'/', key, writing))
        declared.add(key)

    for key, row in actions.items():
        for field in ('reads', 'writes'):
            if field in row:
                require(row['status'] in ('pending', 'running') and isinstance(row[field], list),
                        'declare resources for pending or running actions only')
                for resource in row[field]:
                    add(key, resource, field == 'writes')
        if 'output' in row:
            out = row['output']
            planned = row['status'] in ('pending', 'running')
            add(key, out['path'], planned)
            if 'evidence' in out:
                add(key, out['evidence']['path'], planned)

    entries.sort()
    for i, (path, a, write) in enumerate(entries):
        for j in range(i+1, len(entries)):
            other, b, other_write = entries[j]
            if not other.startswith(path):
                break
            if a != b and (write or other_write):
                clashes[a].add(b)
                clashes[b].add(a)
    return {key:sorted(v) if key in declared else None for key,v in clashes.items()}


def delivery_problem(root, row):
    """Only an adopted, pinned output and its distinct, bound evidence can satisfy an input."""
    out = row.get('output')
    if not out or 'evidence' not in out:
        return 'missing_delivery_or_evidence'
    proof = out['evidence']
    if proof['candidate_sha256'] != out['sha256']:
        return 'wrong_candidate'
    if proof['sha256'] == out['sha256']:
        return 'duplicate_evidence'
    for subject, record in [('output', out), ('evidence', proof)]:
        actual = file_mark(root, record['path'])
        if actual is None:
            return 'missing_' + subject
        if actual == digest(b''):
            return 'empty_' + subject
        if actual != record['sha256']:
            return 'changed_' + subject
    return None


def review(root, request):
    actions = validate(request)
    peers = conflicts(actions)
    reports = {}
    stack = []
    cycles = set()

    def visit(name):
        if name in reports:
            return
        row = actions[name]
        stack.append(name)
        issues = []
        blocked = False
        for edge in row.get('uses', []):
            upstream, kind = edge['action'], edge['kind']
            if kind == 'optional':  # explicitly unused, never evidence for this action
                continue
            if kind == 'uncertain':
                reason = 'unresolved_reference'
            elif upstream not in actions:
                reason = 'missing_action'
            elif upstream in stack:
                cycles.update(stack[stack.index(upstream):])
                continue
            else:
                visit(upstream)
                producer = actions[upstream]
                if reports[upstream]['delivery'] != 'verified':
                    reason = 'unverified_delivery'
                elif 'version' not in edge:
                    reason = 'unpinned_input'
                elif any(edge[k] != producer['output'][k] for k in ('version', 'sha256')):
                    reason = 'changed_input'
                else:
                    continue
            issues.append(dict(action=upstream, reason=reason))
            blocked |= kind == 'required'
        stack.pop()
        if name in cycles:
            issues.append(dict(action=name, reason='cycle'))
            blocked = True
        inputs = 'blocked' if blocked else 'check' if issues else 'clear'
        verified = row['status'] == 'accepted' and inputs == 'clear' and not peers[name]
        if verified:
            problem = delivery_problem(root, row)
            if problem:
                issues.append(dict(action=name, reason=problem))
                verified = False
        reports[name] = dict(status=row['status'], inputs=inputs, issues=issues, conflicts=peers[name],
                             delivery='verified' if verified else 'unverified')

    for name in actions:
        visit(name)
    flagged = any(r['issues'] or r['conflicts'] for r in reports.values())
    return dict(actions=reports, status='REVIEW_REQUIRED' if flagged else 'CHECKED',
                production_ready=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--root', type=Path, required=True, help='trusted, stable project root')
    args = parser.parse_args()
    try:
        require(not str(args.root).startswith(('\\\\', '//')), 'local project root required')
        root = args.root.resolve(strict=True)
        require(root.is_dir(), 'project root required')
        raw = sys.stdin.buffer.read(MAX_DOCUMENT + 1)
        require(len(raw) <= MAX_DOCUMENT, 'projection too large')
        result = review(root, json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique))
        blob = encode(result)
        require(len(blob) <= LIMIT, 'result too large; narrow scope without cutting inputs')
    except (ValueError, OSError, RuntimeError) as exc:
        # File-access failures must not expose absolute paths or private file contents.
        message = str(exc)[:180] if type(exc) is ValueError else 'invalid input or inaccessible file'
        sys.stdout.buffer.write(encode(dict(status='INVALID', error=message, production_ready=False)))
        return 2
    sys.stdout.buffer.write(blob)
    return int(result['status'] == 'REVIEW_REQUIRED')


if __name__ == '__main__':
    raise SystemExit(main())
