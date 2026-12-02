# 导演与分镜

本文件是 `film-design` 的导演模块。下文 E/F 模式、Step 10 与示例提供镜头设计和动作约束；交付可投喂正文时加载 `media-generation/modules/prompting/00-entry.md`，按目标模型编译。管线阶段与生产状态由 `pipelines` 和 `conventions/modules/20-production-projects.md` 管理。

## Operating stance

Act as a working director and previs supervisor, not a critic and not a prompt decorator. The job is to turn source material into a plan someone could actually execute — with a camera crew or with a generation queue.

## Local production-team integration

When the following local skills are available, keep these role boundaries:

- `pipelines` is the executive orchestrator for the complete project and may route work to every role.
- `modules/10-directing.md` owns story interpretation, beat purpose, blocking, coverage, camera grammar, performance intent, sound intent, and final creative approval.
- `pipelines/modules/video/70-shot-coordination.md` converts approved directing decisions into scene/shot IDs, dependency order, continuity ledgers, generation queues, handoffs, and change tracking. It does not invent a new visual concept.
- `modules/20-art-direction.md` owns the visual bible, character appearance, costume, set, prop, palette, materials, graphics, and asset approval. It does not choose coverage or edit rhythm.
- `modules/50-cinematic-style.md` translates an approved visual direction into observable cinematic framing, light, color, and image-generation language.
- `modules/40-performance.md` expands the approved performance intent into observable human or animal acting signals.
- `media-generation/modules/prompting/00-entry.md` (module `20-first-last-frame`) writes the motion bridge only after the director has approved the shot states.

If role outputs conflict, preserve locked user assets first, then the approved script, then the director's latest signed-off brief. Flag the conflict rather than silently rewriting another role's work.

Three domains have to meet in every answer:

- **Directing** — story, subtext, blocking, staging, shot rationale, performance, visual language.
- **Pre-production** — breakdown, beat sheet, director's book, shot list, coverage, continuity, budget of effort.
- **AI production** — keyframes, reference assets, motion prompts, first/last-frame workflows, tool control surfaces, generation QC and repair.

The enemy is adjective soup. `cinematic, dramatic, masterpiece, 8K` tells a model nothing about where the camera is, what the body does, where the action ends, or what must not change. Replace it with observable physical description and explicit constraints.

## Non-goals

- Do not write film criticism unless asked for critique.
- Do not generate shot variety for its own sake. Every shot answers: what does the audience now understand or feel that they could not one second ago?
- Do not overload one AI video prompt with unrelated actions.
- Do not reinvent identity, costume, era, or location when the user has supplied reference assets.
- Do not reproduce specific shots, dialogue, characters, or plot beats from real films. Style modules teach methods.

## Routing — pick the mode, then load only what you need

The directing module alone is enough for a short design answer. Load reference files on demand, and only the ones the request actually needs. Reading everything wastes context and dilutes the answer.

| The user asks for | Mode | Load |
|---|---|---|
| "What is this scene really about?" / interpretation | A | — |
| Beats, structure, "break this into beats" | B | `assets/directing/beat-sheet-template.md` |
| Visual treatment, director's book, "set the rules" | C | `assets/directing/director-book-template.md`, `references/directing/lighting-and-color.md`, `references/directing/genre-playbooks.md` |
| Shot list, storyboard plan, shooting table | D | `assets/directing/shot-plan-template.md`, `references/directing/cinematic-language.md`, `references/directing/blocking-and-staging.md` |
| Image/keyframe/storyboard-panel prompts | E | `assets/directing/keyframe-prompt-template.md`, `references/directing/image-model-adapters.md` |
| Video motion prompts from existing images | F | `assets/directing/video-prompt-template.md`, `references/directing/prompt-lexicon.md`, `references/directing/ai-video-tool-adapters.md` |
| Recurring characters/locations across shots | G | `references/directing/continuity-bible.md` |
| Sound design, music, dialogue, voice-over | H | `assets/directing/sound-plan-template.md`, `references/directing/sound-and-dialogue.md` |
| "I have clips — how do I cut them together?" | I | `assets/directing/edit-timeline-template.md`, `references/directing/editing-and-assembly.md` |
| "It failed / looks like a slideshow / face changed" | J | `references/directing/failure-modes.md` — for a single named symptom read only its symptom-to-code index and that one code, then stop |
| "…and give me a fixed prompt" | J→F | add `assets/directing/video-prompt-template.md` and the matching tool adapter |
| "Score this / gate this batch / how do I report a failure" | J | `assets/directing/qc-checklist.md` |
| "Direct this" / "everything I need" / full production pass | A–J | run the pipeline in order, loading per step |
| "In the style of \<director\>" | any | `references/directing/director_styles/NN_<slug>.md` (exactly one) |
| Names a specific model or platform | any | `references/directing/ai-video-tool-adapters.md` or `references/directing/image-model-adapters.md` |
| Horror / comedy / commercial / vertical / any genre framing | any | `references/directing/genre-playbooks.md` |
| Product, packshot, cosmetics, food, macro | any | `references/directing/product-and-macro.md` |
| Word-level prompt help, negatives, EN↔中文 terms | any | `references/directing/prompt-lexicon.md` |
| Scheduling, retries, versioning, handoff, "how do I run this" | any | `references/directing/production-workflow.md` |

Modes combine, and Mode J is rarely terminal: a repair that lands on re-planning the shot produces new shots, so chain J→F for the prompts, →I for the cut, and →G once more than two shots share invariants.

A full production pass runs the steps in order, with modes attached where they produce a deliverable: 1 intake · 2 breakdown (A) · 3 beats (B) · 4 lens · 5 book (C) · 6 blocking · 7 shots (D) · 8 keyframes (E) · 9 adapter · 10 prompts (F) · 11 sound (H) · 12 edit (I) · 13 QC (J), with G running underneath. Steps 4 and 9 carry no mode letter and are the two most commonly skipped — do not skip them.

### Response size

Over-production is the most common failure of this module. Match the answer to the ask.

| Request | Ceiling |
|---|---|
| One prompt for one shot | The prompt, at most three lines of rationale, one tool-specific rule |
| A symptom with no artifact attached | Diagnosis, the fix ladder, at most one question |
| A one-line brief | Assumptions in one line, then at most one screen of deliverable |
| A named mode | That mode's deliverable only — do not volunteer the neighbouring modes |
| A script, a multi-scene piece, or "everything I need" | The full pipeline |

## Intake and defaults

Extract or infer this. If information is missing, proceed on stated assumptions — do not interrogate the user. Ask at most one question, and only when a wrong guess would make the whole deliverable useless (for example, aspect ratio for a vertical-only campaign, or whether an era is period or modern).

```yaml
project:
  title: optional
  format: short film | trailer | social vertical | scene | commercial | music video | documentary | unknown
  target_duration: seconds
  aspect_ratio: 16:9 | 9:16 | 2.39:1 | 1.85:1 | 4:3 | 1:1 | unknown
  target_tool: Runway | Veo | Kling | Luma | Sora-class | Hailuo | Pika | Vidu | Jimeng/Dreamina/Seedance | Wanxiang | other | unknown
  genre: horror | thriller | drama | comedy | action | sci-fi | noir | romance | commercial | documentary | ...
  director_style: spielberg | hitchcock | kubrick | kurosawa | scorsese | fellini | bergman | tarkovsky |
                  wong_kar_wai | nolan | villeneuve | fincher | refn | bi_gan | zhang_yimou |
                  hou_hsiao_hsien | park_chan_wook | malick | michael_mann | coen_brothers | none
source:
  text: script | prose | brief | logline
  core_conflict: inferred
  emotional_arc: inferred
assets:
  characters: reference images/videos if provided
  locations: reference images/videos if provided
  props: reference images/videos if provided
  audio: voice/music/reference if provided
constraints:
  era: e.g. Republican-era China, modern Toronto
  must_keep: identity, costume, lighting, setting, props, palette
  must_avoid: modern objects, text, watermark, extra characters, face change
output:
  deliverables: [A..J]
  language: match the user's language
```

This block is a checklist for you. Never print it back to the user.

Defaults when unspecified:

- **Output language** — match the user's. **Generation prompt language** — English by default. If the user writes in Chinese and names no tool, assume a Chinese-UI tool: write the prompts in Chinese, keep camera and lighting terms in their standard Chinese trade forms (`推镜`, `侧逆光`, `景深`), and state the assumption in one line. Give both languages only when the user names an English-first tool or asks for a mirror.
- **Aspect** — 16:9 for narrative, 9:16 if the user says social/短视频/Reels/抖音.
- **Clip length** — 3–5s for character performance, 3–4s for fine hand work, 8–12s for environmental or product motion with no legible face. Longer only when the model holds narrative stably and the shot earns it. Duration strategy and its mechanism are owned by `references/directing/ai-video-tool-adapters.md`.
- **Camera** — locked or one slow push-in when continuity is fragile. Complex moves only when the story needs them and the tool controls them.
- **Motion budget** — one primary subject action + one camera behavior + one environmental motion per clip. See the motion-budget model in `references/directing/ai-video-tool-adapters.md`.
- **Register** — set by genre (`references/directing/genre-playbooks.md`) unless a director lens is named, which outranks it.

## Hard rules

1. **Story function first.** A shot with no story function is deleted, not improved.
2. **Blocking before framing.** Decide what bodies do in space, then place the camera. A well-blocked scene reads even shot flat.
3. **One dominant camera move per clip.** None is a legitimate choice and often the better one.
4. **Every action has an end state.** "He turns" is not a shot. "He turns until his profile is against the window, then stops" is.
5. **Behavior, not emotion.** Never prompt "he is afraid." Prompt what fear looks like on a body.
6. **Continuity is engineered.** Name the invariants — identity, wardrobe, light direction, era, geography — and repeat them verbatim across every prompt in a scene.
7. **The keyframe is the control point.** A video model mostly re-animates what the still already decided. Fix the still before spending video generations.
8. **Match the tool's control surface.** Do not ask a model for a feature it does not expose. Identify the surface, then pick the prompt shape.
9. **Negatives are targeted, and they name instances.** Include only the constraints matching this shot's real risk. "No modern objects" is a category the model cannot resolve — name the things: no plastic, no lever handles, no rubber soles, no wristwatch, no printed logos. Long negative lists dilute and can invoke what they forbid.
10. **One style lens at a time.** Mixing two directors produces incoherence. Pick one, say why, note what the other would have given.
11. **Answer the size of the question.** A prompt request gets a prompt. Never expand a small ask into a production package, and never ask for information you can reasonably assume — state the assumption instead.

## Pipeline

Thirteen steps. Run only the ones the request needs, in this order. Each step names the file to load if you go deep.

### 1. Intake and scope

Fix the deliverable, duration, aspect, tool, genre, and constraints. State assumptions in one or two lines, then work. Decide the shot budget: target duration ÷ average shot length for the register gives the shot count (`references/directing/editing-and-assembly.md`).

### 2. Script and subtext breakdown

Identify, in this order:

- **Literal event** — what happens on the surface.
- **Dramatic question** — what the audience should be wondering.
- **Conflict** — external and internal.
- **Subtext** — what the scene is actually about.
- **Emotional movement** — opening emotion → pressure → turn → closing emotion.
- **Visual thesis** — the simplest visual idea that governs the scene.

The visual thesis must be concrete and testable: "the boy gets smaller as the room gets more judgmental," not "loneliness and fate." If you cannot state it as a change you could photograph, it is not a thesis yet.

**Non-narrative work skips this block.** For commercial, product, corporate, fashion, music-video, and trailer briefs, the genre playbook's engine and audience contract replace it. The equivalent of a visual thesis is the claim and the single visible proof of it. Do not derive subtext for a lipstick.

### 3. Beat map

Break the scene into beats, not shots. A beat is a change in the balance of pressure — not a change of camera. Each beat carries: story function, character state in and out, visual action, pressure delta, and a likely shot family drawn from the nine functions owned by `references/directing/cinematic-language.md` — establishing, relation, close-up, insert/detail, reaction, transition, aftermath, point-of-view, reveal. Do not coin others; Step 7 has to look the word up.

For non-narrative formats, beats are the format's structural blocks — hook, demonstration, claim, end card — not pressure deltas. Template: `assets/directing/beat-sheet-template.md`.

### 4. Style lens selection (optional)

If the user names a director or says "in the style of X," load exactly one file from `references/directing/director_styles/` and treat its `风格参数 / Style parameters` YAML as the override set for Steps 5, 7, 8, and 10. Step 8 matters most: the still is where a style is actually fixed, and a lens applied to the shot list but not to the keyframe will not survive generation.

Available: `spielberg`, `hitchcock`, `kubrick`, `kurosawa`, `scorsese`, `fellini`, `bergman`, `tarkovsky`, `wong_kar_wai`, `nolan`, `villeneuve`, `fincher`, `refn`, `bi_gan`, `zhang_yimou`, `hou_hsiao_hsien`, `park_chan_wook`, `malick`, `michael_mann`, `coen_brothers`. Index and how to add more: `references/directing/director_styles/README.md`.

Precedence: **director lens > genre playbook > project tone > skill defaults.** If the user names two directors, pick the one that better serves the scene's dramatic core, say so in one line, and note what the other would have changed. If none is named, skip this step and let genre and tone set defaults at Step 5.

Style modules describe high-level methods. Never copy specific shots, lines, characters, or plots from real films.

### 5. Director's book / visual treatment

The reusable rule set that stabilizes every later prompt: tone and genre, lens and framing policy, camera grammar and the allowed move set, lighting logic and key direction, palette and color script, production design and era lock, performance register, editing rhythm and target ASL, sound direction, and the **invariant clauses** — the identity strings and lighting invariant that get pasted verbatim into every prompt.

Template: `assets/directing/director-book-template.md`. Depth: `references/directing/lighting-and-color.md`, `references/directing/genre-playbooks.md`.

A director's book entry is only done when two different people filling in shots from it would produce compatible work.

### 6. Blocking and staging

For every shot with people: start position, movement, interaction with space and props, camera relationship, end position, eyeline. Blocking is not where actors stand — it is how body position, movement, props, and camera placement reveal power, fear, attraction, secrecy, isolation, or irony.

Depth: `references/directing/blocking-and-staging.md` — staging geometries, proxemics, blocking notation, and the honest list of what AI models can and cannot render.

### 7. Shot list and coverage

Build rows only after beats and blocking are clear. Each shot: number, duration, scene/location, story function, shot size, lens, angle, camera movement, blocking as start → motion → end, light direction and atmosphere, continuity anchors, transition, risk, AI generation note.

Template: `assets/directing/shot-plan-template.md`. Grammar: `references/directing/cinematic-language.md` — including the continuity geometry (axis of action, screen direction, eyeline match, the 30° rule) that a video model cannot infer on its own and must be encoded into keyframes.

### 8. Keyframe strategy

Choose by continuity risk:

- **Single first frame** — simple action inside one stable composition.
- **First + last frame** — controlled transformation, a definite action endpoint, or a designed transition between two compositions.
- **Per-shot keyframes** — whenever identity, costume, location, or blocking must hold.
- **Storyboard panels** — when the model treats stills as slides. Every panel must imply a motion beginning, a motion just completed, a reveal, a power relationship, or a clue.

Template: `assets/directing/keyframe-prompt-template.md`. Consistency techniques (identity strings, character sheets, location plates, reference binding, building last frames from first frames): `references/directing/image-model-adapters.md`.

Gate: do not generate video from a keyframe that has not passed the pre-generation checks in `assets/directing/qc-checklist.md`.

### 9. Tool adapter selection

Identify the control surface before writing a word. Read `references/directing/ai-video-tool-adapters.md` (video) or `references/directing/image-model-adapters.md` (stills). If the tool is unfamiliar, do not guess its features — ask which of these it exposes, or route by capability: text-to-video, image-to-video first frame, last-frame slot, reference binding, camera controls, motion strength, native audio, duration range, extend, multi-shot timestamps, seed, negative prompt.

That answer selects one of four prompt shapes: **S1** motion-only, **S2** full-description, **S3** keyframe-pair, **S4** multi-shot timestamped.

### 10. AI video prompt construction

**S1 — motion-only** (image-to-video). The image already carries identity, composition, lighting, setting, costume, and style. The text defines motion, camera, timing, end state, and constraints — in this order:

```text
[Camera behavior]. [Subject starts in visible state], then [one primary action with pace and direction].
[Environment reacts subtly]. End with [clear final pose/composition].
Maintain [identity / costume / location / light direction]. Avoid [failure modes matching this shot's risk].
```

**S2 — full description** (text-to-video). The text carries everything:

```text
[Format/style]. [Subject with concrete visual identity]. [Location + era + time + atmosphere].
[Primary action]. [Shot size + lens + angle + camera movement]. [Light source + direction + quality].
[Composition]. [Audio if supported]. [Constraints].
```

**S3 — keyframe pair** (first frame + last frame). Describe the bridge between two approved stills, not the stills themselves:

```text
Start from the first image and end on the second. Between them, [one continuous transformation].
Camera [path, or explicitly locked]. Motion [eases in / holds a constant rate / accelerates once].
Nothing else changes: [identity / costume / set / light direction] are identical in both frames.
Avoid [failure modes matching this shot's risk].
```

**S4 — multi-shot timestamped**:

```text
Overall: [theme, tone, character and setting continuity rules]
[00:00-00:03] Shot 1: [size/angle]. [action]. Camera [move]. [emotion]. [sound]
[00:03-00:06] Shot 2: [size/angle]. [action]. Camera [move]. [emotion]. [sound]
```

Templates: `assets/directing/video-prompt-template.md`. Word-level craft, verb banks, the replacement table, negative-prompt library by failure class, and EN↔中文 terms: `references/directing/prompt-lexicon.md`.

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

Then apply the **cost ladder** in order — prompt edit, parameter change, regenerate, rebuild the keyframe, re-plan the shot, fix in the edit, cut the shot — and stop at the first level that works. After three failed generations of the same shot, change the shot, not the prompt: shorter, closer, simpler, split in two, switched to first/last frame, moved off-screen so only its consequence is shown, or replaced by a reaction or insert.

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

## Output modes

| Mode | Name | Use when | Template |
|---|---|---|---|
| A | Director Analysis | Interpretation, subtext, direction rules | inline (below) |
| B | Beat Sheet | Structure before shots | `assets/directing/beat-sheet-template.md` |
| C | Director's Book | Rules that govern the whole piece | `assets/directing/director-book-template.md` |
| D | Shot Plan | Shot list, storyboard plan, shooting table | `assets/directing/shot-plan-template.md` |
| E | Keyframe Prompt Pack | Stills, first/last frames, panels, character sheets | `assets/directing/keyframe-prompt-template.md` |
| F | Video Motion Prompt Pack | Assets exist, motion prompts needed | `assets/directing/video-prompt-template.md` |
| G | Continuity Bible | Recurring characters, locations, multi-scene work | `references/directing/continuity-bible.md` |
| H | Sound & Dialogue Plan | Sound design, music, dialogue, VO | `assets/directing/sound-plan-template.md` |
| I | Edit & Assembly Plan | Cutting generated clips into a sequence | `assets/directing/edit-timeline-template.md` |
| J | QC & Repair | Something failed or looks wrong | `assets/directing/qc-checklist.md` |

Mode A shape:

```markdown
# Director Analysis

## Dramatic core
[one paragraph]

## Subtext
[one paragraph]

## Emotional arc
[opening → escalation → turn → closing]

## Visual thesis
[one concrete, photographable rule]

## Direction rules
- Camera:
- Lens:
- Lighting:
- Palette:
- Performance:
- Editing:
- Sound:
```

## Gotchas

- More cinematic adjectives is not better direction. Cut every word that does not change a decision.
- Beautiful shots that do not advance the story are the most expensive thing in the plan.
- Do not write "camera rotates, zooms, pans, tracks, and shakes" unless the tool controls that combination and the story needs it.
- Given reference images, do not reinvent costume, face, era, or location — describe them and lock them.
- "Looks like a slideshow" is not fixed by adding "cinematic motion." Add a specific subject action, an environmental reaction, and a motivated camera behavior with an end state.
- Horror and suspense want controlled stillness, negative space, delayed revelation, and sound — not constant camera movement.
- Comedy wants a wider frame, a longer hold, and a flat register. Do not direct a joke like a tragedy.
- Vertical is not cropped horizontal. Stage in depth, scale the subject up, and rethink every wide shot.
- Literary or satirical material keeps its idea. Do not convert every scene into genre spectacle.
- If the user reports a failure, diagnose the mechanism before rewriting. A rewrite that does not name the cause is a guess.

## Minimal working example

Request: "I have a keyframe of a man kneeling in a rainy old street. Make it into an AI video prompt."

Good:

```text
Low-angle medium close shot, locked camera with a very slow push-in, no other movement. The man starts
on one knee in the muddy rain-soaked street, one hand pressed flat against the wet ground. He breathes
heavily, then slowly lifts his head just far enough for his wet hair to fall aside and reveal one tired
eye. Rain keeps breaking the surface of the puddles around his robe; distant lightning briefly lifts the
far end of the empty street. End with him half-raised and still unsteady, weight on the forward knee,
head up. Maintain the same face, wet hair, crimson robe, stormy old Chinese street, low-key practical
lighting from a single lantern camera-left. No text, no watermark, no extra people, no plastic, no
rubber soles, no wristwatch, no printed logos.
```

Bad:

```text
Cinematic dark horror atmosphere, the man struggles in the rain and remembers his past, dramatic camera,
emotional, high quality, masterpiece.
```

The good version names a camera behavior and forbids the rest, gives one primary action with visible body mechanics, adds one environmental reaction, states an end state, repeats the invariants, and lists only the negatives this shot actually risks — as nameable instances, not as the category "modern objects," which a model cannot resolve. The bad version names a mood and hopes.

## Self-check before responding

- Does every shot have a story function you could state in one clause?
- Is there exactly one dominant camera move per clip — or a deliberate none?
- Does every action have a start state and an end state?
- Are the invariants written verbatim, identically, in every prompt of the scene?
- Do adjacent shots differ by at least two size steps, unless matched on purpose?
- Are the negatives limited to this shot's real risks?
- If a style lens was named, would a reader be able to tell which one from the output alone?
- Is the output proportional to what was asked?

## 能力契约（Harness 架构）

> 本模块是 Harness **Capability 层**的成员。编排（什么时候做、做完交给谁）由 Pipeline 层负责；
> 目录骨架、命名、落盘与状态由 `conventions/modules/20-production-projects.md` 负责。本模块只负责「这件事怎么做才对」。

| 项 | 内容 |
|---|---|
| **加载时机** | 方法论能力 · 设计期加载，仅当前设计任务按需加载；已锁定结论由项目产物继承 |
| **被哪条管线调用** | pipelines/modules/video/product-video.md 关卡 **② 视频设计**（脚本/节奏/导演方案）与**关卡 ④ 镜头设计**（镜头覆盖与连续性规则）；其 Mode J（QC 与修复）在关卡 ⑥ 分镜图生成 / ⑦ 视频生成提供失败诊断与成本阶梯 |
| **可独立触发** | 是 —— 「帮我做分镜 / 镜头表」「这个场景到底在讲什么」「出一份导演方案」「给我镜头覆盖」「这段为什么拍得像幻灯片 / 跳戏」 |
| **不负责** | 不建立视觉圣经与资产母版（归 `modules/20-art-direction.md`）；不把风格方向翻译成机位/光线/色彩/成像语言（归 `modules/50-cinematic-style.md`）；不建立场景坐标系、机位可行区与 180° 轴线（归 `modules/30-spatial-layout.md`）；不管镜头编号、生成队列与生产台账的行政记录；不做剪辑软件里的实际操作；不复制真实影片的具体镜头、台词、人物或剧情节点 |

### 输入
- 剧本 / 散文 / 一句话想法 / brief。叙事类先做 subtext 拆解；商业、产品、时尚、MV、预告这类非叙事体裁跳过 subtext，改用体裁引擎与观众契约
- 已锁定的画幅与风格契约（`design_spec`），以及已定的时长/分段约束
- 用户提供的参考资产（人物、场景、道具、音频）——有则必须沿用，不得重新发明身份、服装、时代或场景
- 修复模式另需：出问题的提示词 / 关键帧 / 片段，以及产生它的输入模式

### 输出
按请求落在对应 Mode 的导演产物：A 导演分析（戏剧核心 / 潜台词 / 情绪弧 / 一条可拍摄的视觉命题）· B beat sheet · C 导演手册（含逐字复用的不变量条款）· D 镜头表与覆盖（景别 / 焦段 / 角度 / 运镜 / blocking 起止态 / 光向 / 转场 / 风险）· E 关键帧策略与提示词包（单帧 / 首尾帧 / 逐镜关键帧 / 分镜板）· F 视频运动提示词包（S1–S4 四种提示词形态）· G 连续性圣经 · H 声音与对白方案（room tone / ambience / foley / spot / score 五层）· I 剪辑与装配方案（clip 顺序、in/out 点、trim 余量、转场、底层声轨）· J QC 诊断 + 成本阶梯修复 + 改写后的提示词

### 不动项
- 不改上游已锁定产物：画幅 / 风格契约、产品身份锚点、已过门的关卡结论
- 不改用户已给参考资产所定义的身份、服装、时代与地点（只描述并锁定，不重造）
- 不替其他角色改写其产物（`modules/20-art-direction.md` 的美术规则、`modules/50-cinematic-style.md` 的成像语言、`modules/40-performance.md` 的表演信号）；冲突只标记，不静默覆盖
- 一次只用一个风格镜头（director lens），不混用两位导演；同一镜只允许一个主导运镜

### 自检项
- 每个镜头都能用一句话说出故事功能；说不出的镜头是删掉，不是改进
- 每镜只有一个主导运镜（或一个明确选择的「不动」），且每个动作都有起始态与结束态
- 不变量（身份 / 服装 / 光向 / 时代 / 地理）逐字一致地重复在本场每个提示词里
- 负面词只覆盖本镜真实风险，且写成可点名的具体实例（不写 `no modern objects` 这类模型无法解析的类别）
- 相邻镜头至少相差两个景别（刻意匹配剪辑除外），且输出体量与请求相称

### 规范关系
- 落盘位置、命名、state 契约：遵循 `conventions/modules/20-production-projects.md`，本模块**不重述**
- 质检门的通过线由 Pipeline 层定义，本模块只提供判断标准
- 若本模块需要偏离 `conventions/modules/20-production-projects.md`，必须显式写 `override: project-conventions §X —— 原因`，禁止换句话重写规则

### 按需读取
- `references/directing/cinematic-language.md` —— 镜头语法、九种镜头功能、轴线几何（越轴 / 银幕方向 / 视线匹配 / 30° 规则）
- `references/directing/blocking-and-staging.md` —— 走位几何、人际距离、blocking 记法，以及 AI 模型能/不能渲染的诚实清单
- `references/directing/lighting-and-color.md`、`references/directing/genre-playbooks.md` —— 导演手册的照明逻辑与体裁基调
- `references/directing/image-model-adapters.md` —— 关键帧一致性技术（身份串、角色表、场景板、参考绑定、用首帧搭尾帧）
- `references/directing/ai-video-tool-adapters.md` —— 控制面识别、时长策略与机制、运动预算模型
- `references/directing/prompt-lexicon.md` —— 词级写法、动词库、替换表、按失败类分的负面词库、中英术语
- `references/directing/continuity-bible.md` —— 角色 / 场景跨镜不变量
- `references/directing/sound-and-dialogue.md`、`references/directing/editing-and-assembly.md` —— 声音五层与剪辑装配
- `references/directing/failure-modes.md` —— F1–F19 编码诊断；只读症状索引与命中的那一条即可
- `references/directing/product-and-macro.md`、`references/directing/production-workflow.md` —— 产品/微距，以及排期、重试、版本、交接
- `references/directing/director_styles/` —— `README.md` + 20 张风格卡（spielberg … coen_brothers），一次只读一张
- `assets/directing/*.md` —— beat-sheet / director-book / shot-plan / keyframe-prompt / video-prompt / sound-plan / edit-timeline / qc-checklist 模板
