# Selective performance

This module separates the timing of a character drawing from the timing of light. A pose can hold for six frames while each frame receives its own reflection and exposure. The score compiler uses the Python standard library. The optional Blender adapter was tested in Blender 4.3.2.

## Write a score

Save the following example as `score.json`. The gaze moves on single frames. The head follows on twos and the final pose holds.

```json
{
  "frames": 120,
  "tracks": {
    "gaze_x": [[12, 0], [15, 0.32]],
    "pitch": [[19, 0], [31, 1.1]],
    "shoulder": [[34, 0], [49, 0.2]]
  },
  "phrases": {"concern": [[32, 0], [44, 0.45]]},
  "cadence": {"pitch": 2},
  "freeze": 52
}
```

From the repository root, run

```sh
python -m pipelines.performance score.json light/Cache/sheet.json --edition example-v1 --samples 4
```

Frame numbers start at 1. Each row of `frames` in the output contains a `pose` and a `cel` ID. The ID includes the pose rounded to five decimals, edition and sample count. Change the edition whenever the rig, camera, paint, materials, resolution or other stage settings change. Share a paint directory only across compatible stages.

| Group | Controls |
| --- | --- |
| Eyes | `gaze_x`, `gaze_y`, `pupil`, `blink`, `upper`, `lower`, `squint`, `resolve` |
| Brows | `knit`, `inside`, `uneven` |
| Mouth | `press`, `part`, `tremor`, `jaw`, `clench`, `strain` |
| Posture | `breath`, `pitch`, `yaw`, `retreat`, `shoulder`, `lean`, `brace`, `hold`, `swallow`, `arm`, `elbow` |
| Secondary motion | `hair`, `cloth`, `hose`, `gear` |

Pitch, yaw and lean use degrees. The rest use normalized weights. See [the limits and FACS-inspired phrases](acting.py) for signed ranges and combinations. Positive pupil values mean contraction. Give a tremor or a secondary movement an explicit return key to end it.

- `tracks` and `phrases` take ordered pairs of frame and value. Values start at zero and hold after the last key. The default cadence is two frames for the face and three for the body. Gaps of up to three frames sample on ones. Use `singles` for additional per-channel ranges.
- `intensity`, `amplitude` and `asymmetry` scale facial expression, body motion and brow imbalance. Blink and pupil have independent weights. Use `gain`, `limits` and `mute` to adjust individual channels.
- `raw` accepts one sample per frame per channel. `median_radius` and `noise_floor` filter samples. `protect` preserves chosen frames. Use `exposures` for a list of allowed drawing changes beginning at frame 1.
- Optional `iris_response` uses `latency` and `step` in frames, a light threshold `toe`, a positive `range` and `gain`. Pass a custom `light(frame)` callback to `sheet` to replace the First Light curve.

## Direct the gaze and jaw

Use `resolve` for a focused lid shape, `clench` for dental contact and `strain` for the pull of the cheek and its tension lines. Key `arm` and `elbow` separately to let the elbow trail the shoulder. All five weights run from 0 to 1. When they are zero, the compiler preserves drawing IDs from the earlier 27-channel system. The adapter reads older actions with these channels at rest. Change the edition if you revise the underlying geometry.

For a fixed target, project the eye pivot and target into the same camera plane at each pose. Give `fixed_gaze` the angular correction in degrees that undoes the head and torso rotation in that plane. Supply the pupil radius of travel, neutral displacement including yaw, and displacement per unit of each gaze control in the same units as the projected coordinates.

```python
from pipelines.performance import fixed_gaze

gx, gy = fixed_gaze((20, 10), (60, 15), rotation=2, radius=3,
                    offset=(2, 0), scale=(2, 2))
```

Use the resulting pairs as `gaze_x` and `gaze_y` tracks. The score compiler applies the control limits. Supply your own eyelid, bite and arm shapes on the rig.

## Bind a Blender scene

Add the repository root to Blender's Python import path. Supply your own prepared paint and light scenes, with a matching camera and rig. This example assumes a shared mesh with an unused shape key named Blink.

```python
import bpy
import json
from pathlib import Path
from pipelines.performance import sheet
from pipelines.performance.blender import controller, connect, exposures, export_action

paint, light = bpy.data.scenes["Paint"], bpy.data.scenes["Light"]
chart = sheet(json.loads(Path("score.json").read_text()), "example-v1", 4)
control = controller([paint, light], [r["pose"] for r in chart["frames"].values()])
connect(paint.objects["Face"].data.shape_keys.key_blocks["Blink"], control, "blink")
```

Bind the other channels to your own shape keys or transform drivers. Bind both rigs if the scenes use separate geometry. Use a signed slider where needed. The control action uses constant interpolation. After editing the curves, use `sheet(export_action(control, 120), "example-v1", 4)` to refresh the chart.

Iterate over `exposures(paint, control, chart, paint=True)` to render one PNG per distinct pose. Iterate over `exposures(light, control, chart)` to render every light EXR. Each iterator activates the scene, sets its frame and checks the evaluated controls before yielding the frame number and cel ID. The caller performs the renders. Only reuse paint when the pose fully determines the drawing under a fixed camera.

## Print an animated shot

Keep a base RGB plate at `light/Cache/Emulsion.png`. Store paint at `light/Paint/<cel>.png` and linear RGBA light passes at `light/Cache/Light/0001.exr` and subsequent numbers. An optional JSON next to each EXR with matching `frame` and `cel` fields guards against stale returns. Add `eyes` to a chart row as `[x1, y1, x2, y2, visibility]` for animated catchlights. Use top-left coordinates in a 1280 × 720 gate and visibility from 0 to 1. Omitted coordinates disable the highlights in sheet mode.

```sh
python pipelines/first_light/print_film.py --cache light/Cache --sheet light/Cache/sheet.json --bank light/Paint --frames 1-120 --out light/Frames
```

Full-frame PNGs use the final EXR resolution. For a left-side crop, keep the full height and original pixel scale. Set `--overlap` to the number of rightmost crop pixels to feather into the base, default 48. If the light passes are cropped too, pass `--field` with the directory of matching full-frame EXRs. Omit `--sheet` to use the original static workflow.

## Reuse an expression in another shot

The [library module](library.py) stores a pose or a clip as absolute weights after direction.
A cue acts on selected facial controls. Gaze, pupil and all 15 body controls stay with the shot.
The module uses only the Python standard library.

```python
from pipelines.performance import bake, library

assets = library.empty("demo", "front", fps=24)
take = bake({"frames": 12, "tracks": {
    "knit": [[1, .6]], "blink": [[1, 0], [3, 1], [5, 1], [8, 0]]
}})
library.capture(assets, "worry", take, 1, channels=["knit"])
library.capture(assets, "blink", take, 1, 8, channels=["blink"])
library.save(assets, "expressions.json")
score = library.compose(assets, {
    "character": "demo", "view": "front", "fps": 24, "frames": 24,
    "base": {"tracks": {"gaze_x": [[1, .25]]}},
    "cues": [
        {"at": 1, "pose": "worry", "weight": .75, "fade": 5, "step": 2},
        {"at": 6, "clip": "blink", "duration": 10}
    ],
    "overrides": [{"at": 18, "values": {"knit": .4}}]
})
frames = bake(score)
assert frames[-1]["gaze_x"] == .25 and frames[-1]["knit"] == .45
```

- Capture uses inclusive, one-based frame ranges. Omit the end for a pose. For a clip, choose channels explicitly to include blink or tremor. These events always release.
- Supply cues in frame order. Later entries blend over earlier entries. A pose holds through the end unless given a duration. A clip returns control to its underlying animation on exit unless captured with `hold=True`. Concurrent temporary cues on the same channel are rejected.
- `weight` runs from 0 to 1. `fade` includes the first and last exposures. `step` controls the fade cadence. Clip duration remaps key offsets onto integer frames and rejects collapsed keys. Every exposure is stepped.
- Add `channels` to limit a cue to a subset of its stored controls. Single-frame `overrides` take priority. Rebuild the character's contact shapes and drawing corrections after editing timing.
- The output is an ordinary directed score with all 32 raw tracks. Smoothing and secondary gain are disabled. Character, view and frame rate must match.

### Command line

The [complete two-shot example](../../README.md#reuse-a-performance) includes a source score and a cue file. Run each command from the repository root. Each command creates a new output file and refuses to overwrite an existing file.

| Operation | Inputs | Result |
| --- | --- | --- |
| `init` | Output path, `--character`, `--view`, optional `--fps` (default 24) | A new empty library |
| `capture` | Library, source score, output path, `--name`, `--start`, optional `--end`, `--channels` and `--hold` | A copy of the library with the new asset |
| `compose` | Library, shot and output path | A directed score for `python -m pipelines.performance` |

The [shot file](../../examples/expressions/shot.json) names the character, view, integer fps and frame count. Put the destination's existing score in `base`, list new expressions in `cues` and reserve `overrides` for single-frame adjustments. A cue needs `at` plus either `pose` or `clip`. If two cues share a frame, their list order determines the blend. Start with a full-strength pose and layer a smaller change on top.

| Control group | How to reuse it |
| --- | --- |
| Lids, brows and mouth | Capture defaults to all 12 pose controls. Use `--channels inside upper` to store a partial pose. |
| Blink and tremor | Give the clip an inclusive end frame and explicitly select `blink` or `tremor`. |
| Gaze and pupil | Set `gaze_x`, `gaze_y` and `pupil` in the destination score. |
| Body and secondary motion | Keep these 15 controls on the destination score. |

## Multiview expressions v2

Call [`views.direct(library_data, registration, shot, targets=None)`](views.py) to compile a score once and select several calibrated views. The returned `Take` contains the original 32-channel score, per-frame values with an extra `smile`, the requested view bindings and per-view drawing IDs. Frame 1 corresponds to index 0. Change a view's binding or revision to invalidate only its own drawing IDs.

Run [the two-view example](../../examples/expressions/multiview.py) with `python3 -m examples.expressions.multiview` from the repository root. See the [multiview stage guide](multiview/) for registration, Blender rendering and the optional six-view selector.

## Add-on packages and licenses

Both installable ZIPs include editable Python source, a `NOTICE.txt` granting [GPL-3.0-or-later](../../LICENSES/GPL-3.0-or-later.txt), and the full GPL v3 text in `LICENSE`. This follows the license example in [Blender 4.3.2's extension template](https://github.com/blender/blender/blob/v4.3.2/scripts/templates_toml/blender_manifest.toml). The packages use Blender's classic add-on format.

| Download | Package contents |
| --- | --- |
| [GPT-Expressions-v1.zip](GPT-Expressions-v1.zip) · 1.0.1 | Expressions sidebar, controller, curve sampler, Blender adapter, expression compiler, package initializers and synthetic take |
| [Orbital-Multiview-v2.zip](multiview/Orbital-Multiview-v2.zip) · 2.0.1 | Six-view pose and camera sidebar. Supply a compatible Blender stage separately. |

You may use these add-ons commercially, charge for copies and redistribute the source under the GPL. Keep the notices and follow the GPL's distribution requirements. The standalone optical printers and ink tools run in separate processes and retain their [own terms](../../LICENSE). The archives contain no production artwork or standalone render tools.

For a new distribution, use the current packages. The original v1 builder copied the repository-wide PolyForm notice and a complete optical timing module. The earlier v2 ZIP omitted the license. Rebuild both archives from the repository root using new output paths.

```sh
python3 -m pipelines.performance.build_addon GPT-Expressions-v1.zip
python3 -m pipelines.performance.build_addon --addon v2 Orbital-Multiview-v2.zip
```

## Blender Expressions sidebar

Use the v1 ZIP above for expression capture and playback. The [multiview guide](multiview/) covers the separate v2 selector.

1. In Blender 4.3, open **Edit → Preferences → Add-ons**, choose **Install from Disk** in the dropdown and select the ZIP. Enable **GPT-ANIMATION Expressions**. In the 3D Viewport press **N** and open **Expressions**.
2. Set the scene to 24 fps and frames 1–24. Leave **Character** as `demo` and **View** as `front`. Choose a writable absolute path ending in `.json` for **Library**. The first capture creates this file. To use an existing library, match its character, view and frame rate and click **Load Library**.
3. Click **Demo Control**. The selected Empty has 32 animated custom properties. Inspect them in the Dope Sheet or Object Properties. At frame 5 select **Current pose**, enter `lift` in **Save as**, then click **Save to Library**. Choose **Blink**, set frames 8–14, enter `blink` and save again. Each save adds a unique entry to the external file. Blender Undo does not roll back file writes.
4. Click **New Control** to create a second, neutral Empty. At frame 3 select the `lift` pose. Set **Weight** to 0.75, **Fade** to 5 and **Step** to 2. Click **Apply at Current Frame**. At frame 9 select the `blink` clip. Set weight to 1, fade to 1 and **Duration** to 10, then apply again. Scrub to frame 12 to check the closed eyes on the `blink` control.
5. Each application assigns a copy of the Action to the selected controller. The previous Action is kept with a fake user so you can select it again in the Action Editor. Existing shape key drivers keep pointing to the same controller.

**Full selection** uses the asset's stored channels on playback. Lids, brows and mouth restrict the operation to that group. Select **Full selection** for a blink, tremor or custom subset. Duration 0 keeps the original clip length or holds a pose. **Timed expression** records the selected pose channels as a clip.

The sidebar works on the [performance controller](blender.py). Connect a character's shape keys as described in [Bind a Blender scene](#bind-a-blender-scene) to see the facial geometry move. The demo creates controls only. Use editable stepped keyframes on the active Action, with frame numbers from 1 through the scene end. Apply rig-specific corrections and refresh the exposure sheet after changing the performance.

## Verify the library

The first check uses the standard library. The optional second check builds a temporary add-on, registers it in a background Blender process, captures both assets and checks the new Action and the preserved original.

```sh
python3 -m unittest pipelines.performance.test_library pipelines.performance.test_views pipelines.performance.test_addons
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P pipelines/performance/check_addon.py
```
