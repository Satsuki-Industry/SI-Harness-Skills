# Engineering checkpoint retention and closure cleanup review

## While a project is active

Keep a usable current editable project and rollback checkpoints for unfinished or risky work. Separate transient safe-save/automatic backup from named milestones and published delivery versions; not every saved project becomes a permanent deliverable. Use task-local process directories rather than mixing all experiments into the current project root.

Retention count, duration and important milestones belong to the project's actual agreement; do not invent a universal keep-three/keep-seven-days quota. Don't silently prune active rollback history or overwrite accepted versions merely to save space.

## After completion

Completion permits a retention review, not automatic deletion. Keep:

- Current final editable source, including dependencies needed to open/rebuild it.
- Explicitly kept milestones and adopted assets, whether stored in process folders or elsewhere.
- Shared project facts, human files, product masters, published deliverables/packages and necessary provenance/QC/business evidence.
- Any file with unknown ownership, reference status or recovery role until that uncertainty is resolved.

Unreferenced obsolete Agent-only process projects, auto-backups, caches and rejected experiments may be reviewed for cleanup. A name like _IP, _work, V1 or blend1 alone is not proof they are disposable. Before a later authorized cleanup: bind the list to exact file hashes/current versions, inspect native DCC/binary dependencies and external references, verify retained editable source actually opens with its required resources, then obtain applicable deletion authorization. New user changes invalidate the old cleanup list; never overwrite or delete them.

Moving an archive on the same disk does not free capacity. Candidate logical sizes are not guaranteed reclaimed storage, deduplication/compression savings or backup retention costs. If off-device or compressed recovery is chosen, verify destination/recoverability separately before removing local copies; do not just archive everything forever.

## Default read-only planner

Use the conventions Skill's `scripts/production/plan_retention.py` only to inspect an explicitly selected project:

```text
python -B scripts/production/plan_retention.py PROJECT_ROOT
python -B scripts/production/plan_retention.py PROJECT_ROOT --declared-complete --keep 02_PROJ/blender/S1_Work_V5.blend
python -B scripts/production/plan_retention.py PROJECT_ROOT --declared-complete --reference ../DOCS/Review_V1.md
```

The tool protects normal/current/unknown-role files, Agent state/QC, explicit keep/dependency files and process paths mentioned by selected references. It only traverses owned ordinary files, not human/shared trees or link targets. Unsplit legacy ownership is retained by default. Oversize/unreadable/truncated reference scopes are disclosed rather than inferred complete.

Active process files remain retain_active. Completion produces requires_dependency_review candidates, never deletion permits; binary_dependencies_verified stays false. Select current/milestone/dependency files explicitly when names or locations do not show their roles. A heuristic text mention is protective evidence, not a complete dependency graph.

The report exposes logical candidate bytes and file stat snapshot, not authorization or a hash-bound execution manifest. No delete/apply/move/compress mode exists. Stdout is default; --out must be a new report outside the entire project. The planner never modifies originals, project state, or adopted files. Native dependency review and any later cleanup remain separate tasks with real evidence and explicit scope.
