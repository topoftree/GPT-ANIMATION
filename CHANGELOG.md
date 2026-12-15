# Changelog

## 2026-12-15 · Blender package licenses · 1.0.1 and 2.0.1

- The [component license map](LICENSE) covers Blender and performance code under GPL-3.0-or-later. The standalone First Light, Ingress and Ink tools retain PolyForm Noncommercial 1.0.0. Original preview artwork retains CC BY-NC 4.0 within the stated rights.
- Rebuilt [Expressions 1.0.1](pipelines/performance/GPT-Expressions-v1.zip) and [Multiview 2.0.1](pipelines/performance/multiview/Orbital-Multiview-v2.zip). Each archive carries its source, a GPL notice and the full license text. Replace earlier ZIPs before redistributing the add-ons.
- Isolated the controller's interpolation and pupil reference curve from the First Light optical model. The v1 builder now packages only the required performance files and synthetic demo. The same builder handles the v2 sidebar with `--addon v2`.
- Added archive checks for exact contents, source parity and license notices. The controller and shot formats are unchanged.

## 2026-12-15 · Multiview expressions v2

Direct one performance across several registered views. [Try the two-view example](README.md#direct-several-views) or [set up a Blender stage](pipelines/performance/multiview/).

### Added

- Compile a shot once with `views.direct`. Each view has its own drawing IDs, revision and binding. Character, source view and fps checks remain in force.
- Map named poses to smile weights. Stepped timing, duration and weight follow the pose cue. Partial edits, blinks and lip tremors preserve the current smile.
- Build native Blender ink meshes for eyelids, brows, irises, mouth openings and teeth. Render a grid, a single camera or a full-resolution transparent overlay.
- Install an optional Chinese Blender sidebar to switch the six cameras and key the eight-pose selector on a compatible stage.
- Check the score with a synthetic example and four new regression tests. Blender checks cover the saved chart, camera dimensions, visibility and stepped keys.

### Compatibility

The v1 library, controller and shot formats retain their 32 tracks. The new `expression-views/2` registration holds drawing-specific data separately. The public package includes code and a synthetic example. Artists supply calibrated originals, pose libraries and production shots.

## 2026-12-14 · Expression library v1

A saved expression can now travel between shots of the same character and view. [Run the 24-frame example](README.md#reuse-a-performance) or [try the Blender sidebar](pipelines/performance/README.md#blender-expressions-sidebar).

### Added

- Capture single poses and timed clips from baked performances. The `expression-library/1` JSON format records the character, view, integer frame rate, selected channels and changes in exposure.
- Compose cues with channel masks, weights, stepped fades and duration changes. Blink and lip tremor clips release their channels when they finish. Single-frame corrections take priority over cues.
- Use `python -m pipelines.performance.library` with `init`, `capture` and `compose`. The output feeds the existing exposure sheet compiler.
- Build an optional Blender 4.3 sidebar from source. It can create demo controls, capture a keyed performance and apply a cue on a copy of the selected controller's Action.
- Two synthetic example files, standard-library regression tests and a background Blender check cover the capture and playback workflow.

### Compatibility

Existing scores and the two optical printers keep their previous interfaces. A composed score contains 32 directed tracks with smoothing and secondary gain disabled. Cues leave the destination's gaze, pupil and 15 body controls intact.

The library rejects mismatched character, view or frame rate, overlapping temporary cues on the same channel, and timing changes that collapse distinct keys onto one frame. Keep clips in frame range and increase their duration if a retime loses an exposure.

The Blender package includes a numeric demo and the controller adapter. Artists supply the rig, shape keys and drawing corrections for each view.
