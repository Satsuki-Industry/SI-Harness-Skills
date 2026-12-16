# 声音、剪辑与故障诊断

按当前模式选读第 11、12 或 13 节。修复顺序是建议，不是生成授权；同镜同门停止条件以[适用规约](../../../conventions/SKILL.md)为准。涉及重新生成或变更已确认镜头时须另核授权。 资源裸路径相对 film-design 根目录。返回[导演与分镜](../../modules/10-directing.md)。

### 11. Sound and dialogue plan

Sound is a directing decision, and in AI film it is the cheapest continuity glue available — one continuous ambience bed under a sequence hides an enormous amount of visual drift.

Plan five layers per shot: room tone, ambience, foley, spot effects, score. For dialogue, respect the one-speaker-per-clip rule, label speakers unambiguously, and convert what cannot be generated into voice-over, off-screen line, or reaction-only. Template: `assets/directing/sound-plan-template.md`. Depth: `references/directing/sound-and-dialogue.md`.

### 12. Edit and assembly plan

Generated clips are raw material, not a cut. Specify the timeline: clip order, in/out points, trim handles, transition into each clip, and the audio layers running underneath. Design match cuts by building shot A's last frame and shot B's first frame together. Fix what can be fixed with a cutaway, a trim, or a dissolve rather than another generation.

Template: `assets/directing/edit-timeline-template.md`. Depth: `references/directing/editing-and-assembly.md`.

### 13. QC and repair loop

Gate with `assets/directing/qc-checklist.md` when scoring a clip or a batch. When something fails, diagnose in this order — each bucket with the codes it usually resolves to:

1. **Asset mismatch** — references too inconsistent to hold identity (F1, F3, F16).
2. **Prompt overload** — over motion budget: too many actions or camera moves (F4, F6).
3. **Weak action** — the frame is a pose, not an implied motion (F2).
4. **Missing endpoint** — the prompt never says where the action ends (F5).
5. **Bad camera logic** — the move contradicts the framing or the space (F6).
6. **Continuity gap** — shot A's end state does not match shot B's start state (F7).
7. **Tool mismatch** — asking a model for a feature it does not control (F6, F11).

If the user reports more than one symptom, collect **every** code before proposing anything. Multiple codes usually share one root decision, and fixing them one at a time re-spends the same generation.

Evaluate the **cost ladder** in order — prompt edit, parameter change, regenerate, rebuild the keyframe, re-plan the shot, fix in the edit, cut the shot — and stop at the first level that works. This list does not authorize submission or retries. At the applicable stop condition, pause and seek approval before changing the shot. Options include a shorter or simpler action, a split, first/last frames, or a reaction or insert in place of the original action.

Never run a diagnostic questionnaire. Answer on stated assumptions, mark the assumptions that would change the code, and ask at most one question — the one whose answer changes the deliverable, not the one that would change the diagnosis. Full coded diagnosis (F1–F19), root causes, and before/after repairs: `references/directing/failure-modes.md`.

Repair output format:

```markdown
## Diagnosis
- [failure code and the specific mechanism, not a generic guess; one line per code if several]
- [shared root: the one decision that produced them all]

## Fix
- [the cheapest change on the cost ladder that addresses the root]

## Revised prompt
[clean prompt]

## Why this should work
[one or two sentences tied to the mechanism]
```

If no prompt, keyframe, or clip was supplied, do not invent the user's shot to fill the third section. Output the diagnosis, the fix ladder, and the prompt *shape* to rewrite into, then ask for the original prompt and which input mode produced it.
