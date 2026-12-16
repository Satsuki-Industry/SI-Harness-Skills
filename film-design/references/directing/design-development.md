# 导演分析、节拍与镜头规划

更详细的输入检查和模式 A 交付结构见下文。项目已有要求优先于缺省值，画幅与媒介以风格模块和已确认设计为准。平台字段与语言以媒体编译模块为准。 资源裸路径相对 film-design 根目录。返回[导演与分镜](../../modules/10-directing.md)。

## Intake and defaults

Extract or infer this. If information is missing, proceed on stated assumptions — do not interrogate the user. Ask at most one question, and only when a wrong guess would make the whole deliverable useless (for example, aspect ratio for a vertical-only campaign, or whether an era is period or modern).

```yaml
project:
  title: optional
  format: short film | trailer | social vertical | scene | commercial | music video | documentary | unknown
  target_duration: seconds
  aspect_ratio: "<approved W:H or unknown>"  # Examples only: 21:9, 2.39:1, 2:1, 1:1, 1.85:1, 16:9, 9:16, 4:3
  frame_pixels: "<actual width × height in pixels or unknown>"
  aspect_source: "<source: brief, confirmed design or measured file>"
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

Use this checklist internally. Preserve the requested ratio, including custom values; 21:9 is not 2.39:1. Record measured pixels separately and flag disagreements before reframing.

Defaults when unspecified:

- **Output language** — match the user's language. The [prompt compiler](../../../media-generation/modules/prompting/00-entry.md) owns platform syntax. Do not infer a platform from the user's language.
- **Aspect** — retain an approved ratio. When unspecified, apply the [framing rules](../../modules/50-cinematic-style.md) for the actual delivery format.
- **Clip length** — 3–5s for character performance, 3–4s for fine hand work, 8–12s for environmental or product motion with no legible face. Longer only when the model holds narrative stably and the shot earns it. Duration strategy and its mechanism are owned by `references/directing/ai-video-tool-adapters.md`.
- **Camera** — locked or one slow push-in when continuity is fragile. Complex moves only when the story needs them and the tool controls them.
- **Motion budget** — one primary subject action + one camera behavior + one environmental motion per clip. See the motion-budget model in `references/directing/ai-video-tool-adapters.md`.
- **Register** — set by genre (`references/directing/genre-playbooks.md`) unless a director lens is named, which outranks it.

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
