# Blender Lighting Analysis

Separate light inference from light creation. Analyze first; mutate Blender only after the lighting
hypothesis and gray-model prerequisites are recorded.

从天空和主光、实际发光体与反弹到摄影补光，最后检查雾、景深和合成。补光须说明来源、控制组、目标区域和移除损失；按[分组消融](../../references/production/reference-reconstruction/scene-optics.md)一次只关一组，复核保护区、高光和阴影。疑似冗余先比较合并方案，不按灯数或平均亮度自动删灯。

## Suite Authority

Follow [production controls](../../references/production/router/production-protocol.md) and [native component requirements](../../references/production/router/native-component-contract.md). Return evidence to the [Router](../10-production.md#状态权威).

Report lighting evidence, gray-light setup and light roles. Do not move an accepted camera or restart analysis to conceal geometry defects.

## Evidence Order

1. Identify an object-ground contact and the corresponding shadow endpoint.
2. Infer horizontal Sun direction opposite the shadow vector.
3. Estimate Sun elevation from object height and shadow length when the receiving plane and scale
   are credible.
4. Infer source angular size or atmospheric softness from shadow penumbra.
5. Compare lit and unlit faces to estimate World/sky fill and bounce.
6. Identify visible practical sources, window projections, emissive surfaces, and occluders.
7. Record ambiguity and alternative hypotheses instead of inventing lights.

Read `references/production/lighting-analysis/lighting-analysis.md` before building a reference-matched rig. Validate the plan
with `scripts/production/lighting-analysis/validate_lighting_plan.py`.

## Gray-Light Gate

The first production-light pass may contain only:

- one Sun for the primary directional source;
- one low-intensity World/sky fill;
- accepted gray geometry;
- the review camera chosen by the user or task.

Match shadow direction, length, softness, lit/backlit relationship, dark-side visibility, and
exposure before adding bounce or practical lights. Neutral topology-review lights are separate
diagnostic tools and must not be mistaken for the production rig.

Lighting analysis may happen during Production Analysis, but the production gray-light pass may
use only an accepted clay Blockout. Final lighting remains locked until formal topology,
Structural Forms, Transition Forms, real bevels, and wireframe review pass.

## Additional-Light Contract

Every added light records:

- ID and Blender object name;
- physical or photographic source;
- role;
- reference evidence;
- color/temperature and size rationale;
- affected region;
- what visible evidence is lost if the light is removed.

Add an Area, Point, Spot, emissive mesh, HDRI, bounce card, or volume contribution only when the
Sun/World model cannot explain evidence. Delete or disable lights with no accountable role.

## Hard Rules

- Do not use rim, fill, or colored lights to hide wrong geometry, missing bevels, or failed normals.
- Do not begin final lighting before Transition Forms and topology/wireframe gates pass.
- Do not use an HDRI as an unexplained replacement for source analysis.
- Do not accept a light setup because it makes primitive seams, missing transitions, or faceted
  curves less visible. Re-run neutral MatCap and reflective geometry review first.
- Do not multiply lights until one-source shadow logic has been tested.
- Do not change accepted geometry or camera merely to make the lighting plan easier.
- Do not treat emission color as proof of emitted intensity or real light transport.

## Completion Gate

Require a passed gray-light comparison, documented Sun and World responsibilities, justified extra
lights, stable exposure and color management, shadow evidence, dark-side readability, material
response review, and a `lighting_plan.json` with no unresolved blocking source.
