# Changelog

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
