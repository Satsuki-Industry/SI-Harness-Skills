# Blender Reference Reconstruction

Interpret spatial evidence, test hypotheses in reversible Blockout, and compare results. `modules/production/01-scene-design.md` sets visual intent. Construction choices and repairs belong to the relevant domains. Report the earliest local failure; do not restart analysis or create parallel state.

## Scope and authority

A reference does not imply a shot-only task. For a fixed shot, preserve visible geometry, contacts, reflections and shadows. For reusable assets or navigable scenes, connections, support and off-camera completion matter as much as the reference view. A matching projection does not prove valid depth or connectivity. Do not promise first-pass fidelity from one image.

For selected concepts or concept selection, follow [混合场景还原](../../references/production/reference-reconstruction/scene-reconstruction-workflow.md). Use the [assembly plan](../../assets/production/reference-reconstruction/scene_assembly.plan.template.json) and [box/placement tool](../../scripts/production/reference-reconstruction/scene_assembly.py) only for registered task objects. Route extraction, dual views and Tripo per `pipelines/references/shared/asset-routing-contract.md`.

R0–R4 are cumulative evidence gates under the Router’s `stage_state.json`: `R0=analysis`, `R1=blockout`, `R2=primary_surface`, `R3=surfacing_lighting`, `R4=final`. Only the Router changes stages, retries or rollback state. Each required check needs `passed` and its own evidence. Preserve the accepted camera, crop, hierarchy, P0 silhouette, material identity, lighting direction and declared scope even when changing methods.

## Evidence protocol

Inspect every original at source resolution. For nontrivial reference-locked work, use `scripts/production/reference-reconstruction/init_reference_artifacts.py` to initialize schema `1.0`. Populate only fields affecting routing, gates, repair or handoff, at the stage needed. Record observations before inferences, confidence `0.0`–`1.0` and unknown or inapplicable fields. Neither ambiguous evidence nor a convenient build method establishes identity.

| Record | Required evidence |
|---|---|
| `reference_observation.json` | Sources, dimensions, regions, entities, normalized bounds, uncertainty, evidence and confidence. Rank P0/P1/P2 by frame importance. For P0 record supported contours, overlaps, contacts, negative space and occlusion order. Set `production_domain`: geometry, material, lighting, atmosphere, post, presentation or spatial_region. |
| `spatial_hypothesis.json` | Before final naming: scene kind, coordinates, camera region, axes, depth, portals, connectivity, elevations, occlusions, hidden support, scale anchors, alternatives, invariants and cross-view evidence. |
| `camera_match.json` | Projection, lens range, horizon, vanishing evidence, anchors, negative-space ratios and tolerances. |
| `material_hypotheses.json` | Substrate, coating, damage, contamination, age, wetness, light response, physical causes, alternatives and confidence. |
| `visual_targets.json` | Hierarchy, luminance zones, palette, light sources, depth, photographic treatment and simplification limits. |
| `reference_gate.json` | Checks, measurements, evidence paths, approvals, blockers. |
| `reference_derivatives.json` | At startup check generation/editing availability and authorization. If available and permitted, attempt one depth and one neutral white-model guide; record provenance. Use `skipped_capability_unavailable` for unavailable tools and `failed_non_blocking` for failed attempts. Neither blocks work. Guides are low-confidence hypotheses, not topology or source truth. |

Under `references/production/reference-reconstruction/`, read `spatial-reconstruction.md` first for architecture or environments, then `directional-structure-recovery.md` for stairs, railings, ramps, curved paths or other directional structures. Consult `reference-audit.md`, `material-forensics.md` and `visual-comparison-gates.md` as needed.

## Gate R0: Reference Audit

- **Entry:** verify sources, target, deliverable, protection, major P0 parts/regions, scale strategy and provisional camera/spatial route. Stop for missing targets, protected-asset risk, uncertain deliverable/system class or incompatible irreversible outcomes. After at most two automatic reviews, document ordinary uncertainty as assumptions. Run `scripts/production/reference-reconstruction/validate_reference_artifacts.py --artifact-dir <dir> --stage blockout_entry`. A pass permits only reversible task-owned Blockout with `production_analysis.status=provisional`.
- **Formal readiness:** require at least three composition/camera anchors, connected spatial hypothesis, scale anchors, material/light hypotheses, five form levels, approved manufacturing Part Graph, geometry vs shading decisions and routes for affected parts. Required before R1 passes or formal topology, systems, surfacing or destructive work begins. Run the validator’s corresponding full stage before each visual advance.

Validator stage names for R0–R4 are `preflight`, `blockout`, `primary_surface`, `lookdev`, `final` respectively. Provide `--construction-graph <file>` for geometry evidence. Inspect the report: a zero exit may include warnings.

## Gate R1: Camera And Blockout

Compare a material-free render to the source. Require explicit passes for projection, horizon, P0 anchors and bounds, negative space, occlusion, silhouette, connections, portals, elevation, direction and scale. Environments require distinct camera, top, front and side views. Model required doorways, corridors, landings and hidden spaces; dark planes cannot replace them.

Keep the camera provisional but fixed during geometry changes. Reopen projection only if multiple stable lines or anchors show error. Lock after camera and cross-view checks pass. Until then, no hero materials, simulations, secondary props, final lighting or photographic effects. Never use camera shifts, lighting, crop or depth of field to mask layout errors.

Score only substantially complete white models attempting to leave Blockout, not entry or intermediate work. Body score /100: form and proportion 30, layout/connectivity 25, directional structures 25, contact/support/clearance 20. Judge camera separately. Critical directional errors (stair ascent, railing bend, supported edge, landing link, path frame) cap the total at 39.

1. Record evidence via `scripts/production/reference-reconstruction/update_blockout_score.py`. Immediately apply its decision through `scripts/production/router/apply_blockout_score_decision.py`. No intervening validation or Blender mutation. Only the latter writes production state.
2. `continue_r1_checks` (≥40) clears only the rebuild threshold; all R1 checks and approval remain mandatory.
3. `rebuild_required` (first score <40): preserve evidence and user camera. Revise spatial/model hypotheses and fully rebuild the task-owned Blockout from semantic anchors. Identify the failed attempt with `--rebuild-from-attempt`; rerendering does not count.
4. `stop_and_request_deletion_decision` (second consecutive <40 only after declared rebuild): stop all Blender mutation. Present exact project paths and protections for user decision. Never delete projects, backups, protected objects or unrelated assets without explicit approval.

Score parts separately in `part_review_scores.json`. Two consecutive scores below 60 pause only that part; independent parts may continue. Only a critical primary failure blocks the current gate. Part failure never triggers project deletion.

## Gate R2: Primary Form And Material Identity

Use manufacturing seams, motion, interfaces, instancing and export ownership, not color patches, to partition parts. Before R2, map each buildable P0 and material receiver by ID in `construction_graph.json` with nonempty `requirements` understood by `modules/production/13-geometry-validation.md`. Link negative space to boundaries and regions; never invent meshes for light, atmosphere, post or regions.

Require approved Part Graph and final mappings, routed formal geometry, continuous topology and component counts. Replace, convert or explicitly reclassify visible P0 proxies. No overlapping placeholders in Structural or Transition Forms. Pass Primary, Structural and Transition Forms before Functional or Detail parts. Classify visible contacts; require real assembly interfaces or welded/fused topology. Evaluate scale-appropriate Primary/Secondary/Micro/Sharp edges. Supply distinct front, side, top, hero clay, wireframe, MatCap, reflective and close-up topology evidence.

Join, overlap, smoothing and Weighted Normal do not establish fusion or bevels. Check `semantic_material_identity`: wood-like construction cannot represent a plastic crate by color alone; noise is not print, emission is not window projection, reflection alone is not water and a periodic sheet is not simulated cloth when behavior matters.

## Gate R3: Lighting And Surface State

Match practical-light direction, bounce, shadow detail, glass transmission, atmosphere, localized wetness and wear. Demonstrate transport or a documented photographic/compositing cause. Use gravity, contact, cavities, handling, oxidation or flow, not global noise. Retain R1 camera and layout unless new image evidence disproves them.

## Gate R4: Final Visible Frame

Run `scripts/production/reference-reconstruction/compare_reference_render.py --observation reference_observation.json`. Review overlay and difference at thumbnail and full size. Require P0 regions, matching anchors, identities, luminance zones and `final_semantic_review`. No similarity score or visual appeal overrides semantic failure. Completion requires `reference_gate.json` at R4 `passed`, existing visual evidence and no unresolved blocker. Report uncertainties. `WARN` and `REVIEW_REQUIRED` denote candidates, not delivery.

## Iteration and handoff

Compare each unique render in order: camera/crop → negative space → P0 silhouette/contact → grayscale hierarchy → material identity → light direction → detail. Address only the first failed cause or region; rerender under the same review settings. Accept improvement only without earlier regression; otherwise restore the checkpoint. Preserve review images under unique names. No falsified checks, validation-only geometry or administrative work in place of repair.

Within authorized limits, continue actionable technical repairs or report the blocker. Pause for user approval at Blockout, Primary Surface, visible Systems if present, and Final; never request approval of a known technical failure.

Route by physical cause under `modules/production/`: `03-direct-surface-modeling.md` for boundaries, support, static form and topology; `04-assembly-structure.md` for interfaces, pivots and constraints; `05-deformation-rigging.md` for controlled bends and paths; `06-simulation-effects.md` for gravity, flow and collision; `07-procedural-systems.md` for distribution. After hypothesis approval use `09-material-surfacing.md` for material construction and PBR, `10-lighting-analysis.md` for sources and Sun/World-to-production lighting, `13-geometry-validation.md` for topology, connection, shading, volume and evidence.
