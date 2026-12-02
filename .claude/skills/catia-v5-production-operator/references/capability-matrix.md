# Baseline Capability Matrix

This file defines the baseline operating classification for the repository implementation represented by this skill. It is a server-contract classification, not a statement about CATIA V5 product capability.

If the active server provides a newer explicit capability contract, reclassify only with implementation and validation evidence. Do not promote a capability from schema presence alone.

## Status identifiers

- `SUPPORTED_WITH_VERIFICATION`: usable when normal preconditions hold and required postconditions are checked.
- `CONDITIONAL`: usable only within the stated scope or with stronger verification.
- `UNSUPPORTED_EXACT`: the baseline implementation cannot reliably express or verify the advertised exact intent.

## Session and document

| Tool | Status | Contract |
|---|---|---|
| `catia_connect` | `SUPPORTED_WITH_VERIFICATION` | Establish connection state before work when state is unknown. |
| `catia_disconnect` | `CONDITIONAL` | Use only when ending or resetting a session intentionally. |
| `catia_new_part` | `SUPPORTED_WITH_VERIFICATION` | Verify resulting active document type. |
| `catia_new_product` | `SUPPORTED_WITH_VERIFICATION` | Verify resulting active document type. |
| `catia_open_document` | `SUPPORTED_WITH_VERIFICATION` | Use an explicit path and verify active document/type. |
| `catia_save_document` | `CONDITIONAL` | Persistent side effect; use only when required. |
| `catia_close_document` | `CONDITIONAL` | May discard unsaved work; use only when required. |
| `catia_list_documents` | `SUPPORTED_WITH_VERIFICATION` | Context inspection. |
| `catia_get_active_document_info` | `SUPPORTED_WITH_VERIFICATION` | Required context probe for existing-model mutation. |

## Sketcher

| Tool | Status | Contract |
|---|---|---|
| `catia_create_sketch` | `CONDITIONAL` | Baseline support is limited to origin XY/YZ/ZX planes. |
| `catia_close_sketch` | `SUPPORTED_WITH_VERIFICATION` | Close before Part Design consumption. |
| `catia_sketch_line` | `SUPPORTED_WITH_VERIFICATION` | Re-query geometry before index-based constraints. |
| `catia_sketch_rectangle` | `SUPPORTED_WITH_VERIFICATION` | Verify the resulting 3D dimensions rather than relying on sketch creation text. |
| `catia_sketch_centered_rectangle` | `SUPPORTED_WITH_VERIFICATION` | Same requirement as rectangle. |
| `catia_sketch_circle` | `SUPPORTED_WITH_VERIFICATION` | Require positive radius and verify downstream geometry. |
| `catia_sketch_arc` | `SUPPORTED_WITH_VERIFICATION` | Live validated 03.10.2026: counterclockwise from +X; created fully dimensioned (center, radius, one coordinate each of start/end point). |
| `catia_sketch_spline` | `SUPPORTED_WITH_VERIFICATION` | Live validated: the curve passes through the points; every point is dimensioned; `closed` adds a straight closing line with coincident end points. |
| `catia_sketch_point` | `SUPPORTED_WITH_VERIFICATION` | Positioned by two driving dimensions. Valid only where the consuming feature supports it. |
| `catia_sketch_constraint` | `CONDITIONAL` | Geometry indices are ephemeral; refresh immediately before use. |
| `catia_sketch_get_geometry` | `SUPPORTED_WITH_VERIFICATION` | Treat returned indices as current-observation data. |

## Part Design

| Tool | Status | Contract |
|---|---|---|
| `catia_pad` | `SUPPORTED_WITH_VERIFICATION` | Verify update, feature, volume increase, and relevant bbox. |
| `catia_pocket` | `CONDITIONAL` | Verify non-zero volume decrease; direction/support can produce a no-effect result. |
| `catia_shaft` | `CONDITIONAL` | Requires valid revolution-axis semantics; verify volume and bbox. |
| `catia_groove` | `CONDITIONAL` | Verify non-zero volume decrease and intended revolution result. |
| `catia_hole` | `SUPPORTED_WITH_VERIFICATION` for simple holes; counterbore, countersink, tapered and threaded are rejected | Live validated 03.10.2026 (volume = pi*r^2*depth). Position from `position` or a one-point sketch; the support face is the planar face containing the position. |
| `catia_rect_pattern` | `SUPPORTED_WITH_VERIFICATION` | Live validated for X/Y directions (3x2 pocket pattern gives 6 instances). Directions are explicit world axes; no effect on volume raises `FEATURE_NO_EFFECT`. |
| `catia_circ_pattern` | `SUPPORTED_WITH_VERIFICATION` | Live validated for axis z (4 instances). Axis is explicit; x and y use the same mechanism but are not yet live validated. |
| `catia_mirror` | `SUPPORTED_WITH_VERIFICATION` for whole-solid mirroring; `feature_name` is rejected | CATIA mirrors the whole solid built so far (live validated). |
| `catia_fillet` | `SUPPORTED_WITH_VERIFICATION` | Live validated 03.10.2026 (R5 on one edge removes 321.9 mm3 = (r^2 - pi r^2/4) * length). Edges are selected explicitly from `catia_list_edges` (positional, current geometry only), by `edge_at` center or `all_edges`; no default target. |
| `catia_chamfer` | `SUPPORTED_WITH_VERIFICATION` | Live validated (3 mm x 45 deg on one edge removes 270 mm3). Same explicit edge selection as fillet. |
| `catia_shell` | `SUPPORTED_WITH_VERIFICATION` | Live validated (3 mm wall, open top face leaves 52 188 mm3 of 240 000). At least one face to remove is required; faces come from `catia_list_faces`, `faces_at` or `face_name`. |
| `catia_draft` | `SUPPORTED_WITH_VERIFICATION` for one face per call | Live validated with a planar neutral face perpendicular to the pulling axis (default: the lowest such face). |
| `catia_thickness` | `UNSUPPORTED_EXACT` for requested face | Same exact-target limitation. |
| `catia_list_features` | `SUPPORTED_WITH_VERIFICATION` | Structural evidence only; not proof of geometric effect. |
| `catia_list_edges` | `CONDITIONAL` | Returns name, center and length. Names are positional for the current geometry, not durable identifiers; list again after every feature. |
| `catia_list_faces` | `CONDITIONAL` | Returns name, center and area. Same positional-name limitation. |

## Measurement and parameters

| Tool | Status | Contract |
|---|---|---|
| `catia_measure_distance` | `CONDITIONAL` | Display-name lookup may be ambiguous or localized. |
| `catia_get_inertia` | `SUPPORTED_WITH_VERIFICATION` | Strong evidence for volume/area/COG where available. |
| `catia_get_bounding_box` | `SUPPORTED_WITH_VERIFICATION` | Live validated 03.10.2026 on a 100 x 60 x 40 block. Creates temporary construction geometry. |
| `catia_get_parameters` | `SUPPORTED_WITH_VERIFICATION` | Filter to reduce ambiguity. |
| `catia_set_parameter` | `CONDITIONAL` | Record the old value externally; baseline server has no verified journal recovery. |
| `catia_update_part` | `SUPPORTED_WITH_VERIFICATION` | Necessary but not sufficient for design correctness. |

## Assembly

| Tool | Status | Contract |
|---|---|---|
| `catia_add_component` | `CONDITIONAL` | Verify component listing after insertion. |
| `catia_add_new_part` | `CONDITIONAL` | Verify component listing. |
| `catia_fix_constraint` | `CONDITIONAL` | Verify constraint listing/status. |
| `catia_coincidence_constraint` | `UNSUPPORTED_EXACT` for geometry-specific mating | Baseline does not establish deterministic `element1`/`element2` geometry resolution. |
| `catia_offset_constraint` | `UNSUPPORTED_EXACT` for geometry-specific mating | Requires exact component-local reference resolution. |
| `catia_angle_constraint` | `UNSUPPORTED_EXACT` for geometry-specific mating | Requires exact component-local reference resolution. |
| `catia_move_component` | `CONDITIONAL` | Use for coarse positioning only; verify position. |
| `catia_list_components` | `SUPPORTED_WITH_VERIFICATION` | Structural/position evidence. |
| `catia_list_constraints` | `CONDITIONAL` | Status evidence does not prove intended geometric references were used. |

## View and export

| Tool | Status | Contract |
|---|---|---|
| `catia_export` | `SUPPORTED_WITH_VERIFICATION` | Verify returned path/format and file existence where available. |
| `catia_screenshot` | `CONDITIONAL` | Baseline width/height inputs are not an enforced pixel-size contract. |
| `catia_set_view` | `CONDITIONAL` | Useful for standard review views; verify only what the tool actually controls. |
| `catia_fit_all` | `SUPPORTED_WITH_VERIFICATION` | Use before final visual evidence. |

## Baseline missing primitives

Do not emulate these in prompt logic when the active server lacks them:

- dedicated serialized STA worker and explicit session-health state;
- structured success/error result envelope;
- stable session object handles;
- topology generation plus stale-token rejection;
- reliable face enumeration and exact BRep face references;
- exact edge references consumed by edge-specific features;
- journal-based recovery for feature/parameter mutations;
- modal-dialog guard;
- native update diagnostics and locale-independent feature typing;
- sketch-on-reference and offset-plane support;
- per-operation `volume_delta_mm3` and `FEATURE_NO_EFFECT` classification.
