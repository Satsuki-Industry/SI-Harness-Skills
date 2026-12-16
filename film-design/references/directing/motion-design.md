# 镜头运动设计与交接示例

下列形式只用于表达镜头意图与衔接条件，不是平台提交参数。已确认设计的提示词交付按[媒体编译入口](../../../media-generation/modules/prompting/00-entry.md)执行。 资源裸路径相对 film-design 根目录。返回[导演与分镜](../../modules/10-directing.md)。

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
