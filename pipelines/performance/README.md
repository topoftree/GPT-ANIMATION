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
