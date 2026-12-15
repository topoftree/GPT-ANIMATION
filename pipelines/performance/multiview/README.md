# Multiview expressions v2

A performance sets the timing. A view registration locates the eyes, brows and lips in one drawing. The same blink can close two eyes in a front view and one eye in a profile. View changes are cuts between calibrated plates. Continuous head turns require additional drawings or a 3D rig.

![A six-view Blender preview of the pilot blinking, looking up, holding their breath and smiling.](../../../docs/screenshots/expressions-six-views.gif)

*Sunward III · 72 frames at 24 fps.* [Compare poses 02, 03 and 07 from the front and above](../../../README.md#direct-several-views).

## Try the timing system

From the repository root, run the [synthetic example](../../../examples/expressions/multiview.py) and tests with Python 3.12.

```sh
python3 -m examples.expressions.multiview
python3 -m unittest pipelines.performance.test_library pipelines.performance.test_views
```

The example reads the v1 take and shot, captures a lift and a blink, and registers two views. At frame 7 the smile reaches 0.60. At frame 12 the blink closes while the smile holds. The two drawing IDs refer to different view bindings. This test uses only the Python standard library.

[`views.direct`](../views.py) accepts a v1 library, a registration, a shot and an optional ordered list of view names. The registration uses `format: "expression-views/2"` and shares the library's `character`, source `view` and integer `fps`. Every entry in `profiles` needs a revision and a nonempty binding. The optional `smile` mapping assigns values from 0 to 1 to named poses. An unmapped full pose returns to zero. Masked cues and temporary clips leave the smile alone.

## Render an existing calibrated project

The public repository contains the Blender adapter and a timing example. The render commands below require a compatible project. Use the original filenames and preserve the calibration for each drawing. Keep the project outside this checkout.

| Project path | Contents |
| --- | --- |
| `Originals/` | Source PNGs referenced by the view registration |
| `Sources/Multiview/pilot-v2.json` | A v1 expression library with the project's poses and clips |
| `Sources/Multiview/views.json` | View order, geometry, colors and source checksums |
| `Sources/Multiview/proof.json` | The eight pose frames in selector order |
| `Sources/Multiview/acting-demo.json` | Optional timed performance |

Use Blender 4.3.2 from the repository root. Set `PROJECT` to your local project directory and choose new output names to preserve previous builds. The commands create a selectable proof stage and one transparent image.

```sh
PROJECT=/path/to/project
STAGE=pipelines/performance/multiview
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$STAGE/studio.py" -- --engine . --root "$PROJECT" --assets "$PROJECT/Sources/Multiview" --name Study --size 1000 --samples 6 --picker --save --no-render
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$STAGE/studio.py" -- --engine . --root "$PROJECT" --assets "$PROJECT/Sources/Multiview" --name Bite --only front --overlay --frames 3 --samples 6
```

Open `Study.blend` beside `Originals/`. The chart and rendered images go into `Render/`. An overlay uses the source canvas and straight alpha. Composite it over the corresponding original at the same size and origin. For an acting shot, omit `--picker` and pass `--shot "$PROJECT/Sources/Multiview/acting-demo.json"`.

### Drawing bindings

The example's minimal bindings illustrate timing only. [studio.py](studio.py) checks each original against its SHA-256 digest. It uses `file`, `sha256`, the source-pixel `origin` and a square `camera` gate given by center x, center y and span. Drawing coordinates are local to that origin, with y increasing downward.

[drawing.py](drawing.py) reads the following project-specific fields. Adapt the silhouette and camera-specific corrections when calibrating a different character.

- `tones` supplies four sRGB colors. `plates` contains cover polygons with one color in `gradients` per vertex. An optional `front_mask` puts part of the original drawing in front of the ink.
- `eyes` lists only visible eyes. Each eye has endpoints in `edge`, center and radii in `iris`, upper and lower extents in `aperture`, a signed `inner` direction, eight cubic Bézier coordinates in `brow` and a stroke width in `thick`.
- `mouth` sets the center, width, vertical displacement and arch. The `profile` flag selects an explicit lip silhouette. The sample renderer uses project-specific corrections for view indices 5 and 6.

## Switch cameras and key poses

Download [Orbital-Multiview-v2.zip](Orbital-Multiview-v2.zip) (2.0.1). It contains the [sidebar source](orbital_multiview/__init__.py), the GPL v3 license and a GPL-3.0-or-later notice. See [package contents and rebuild commands](../README.md#add-on-packages-and-licenses). The [artwork terms](../../../LICENSE) apply separately to example images.

In Blender 4.3 select **Edit → Preferences → Add-ons → Install from Disk**, enable the add-on, then press **N** in a 3D Viewport and open **表情库 → 主角 · 六视角**.

The panel expects `left`, `front`, `right`, `above`, `below`, `side` in that order. On a compatible proof stage, set **Pose** on **00 • Pose selector** to 0 to follow the timeline. Values 1–8 select rest, alarm, clench, relief, closed eyes, held breath, joy and shielding. Click **记录当前表情** to insert a stepped key. Camera buttons change the active camera and switch the render size between a square and a 3 × 2 grid.

The saved meshes and visibility keys work without the sidebar. The Performance action records the original input values. Edit the external shot and rebuild to generate new ink geometry. Keep the chart beside the stage under `Render/` to run the checks below.

```sh
blender -b --factory-startup --disable-autoexec "$PROJECT/Study.blend" --python-exit-code 1 -P "$STAGE/verify.py" -P "$STAGE/check_picker.py"
```
