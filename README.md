# GPT-ANIMATION

**Rendering, cinematic lighting and selective character performance for hand-drawn cel animation in Blender, developed with GPT-6.3.**

[Multiview expressions v2](#direct-several-views) · [Expression library v1](#reuse-a-performance) · [Blender sidebar](pipelines/performance/README.md#blender-expressions-sidebar) · [Licenses](#license-and-credits) · [Changelog](CHANGELOG.md)

![A pilot in an orange pressure suit stands beside a sunlit rail against black space.](docs/screenshots/sunward.jpg)

*Sunward III.* A thin reflection crosses the visor. The face stays in two clean tones, and the ink holds along the helmet rim.

I used **Midjourney** for concept art and keyframe studies to explore the character design, color palette and lighting. I developed the rendering pipeline with **GPT-6.3** and used **Blender** to stage the shots and render the lighting passes.

## From Blender passes to a finished shot

Blender supplies the geometry, camera and lighting passes. The Python and C++ compositors run outside Blender. An optional Blender adapter connects the timing system to character controls.

- **Ink and cel shading.** Ink finds silhouettes and creases from alpha, depth, surface normals and changes in brightness. It groups tones into distinct shapes, then adds hatching, paper texture and fine grain. Artists can adjust line weight for a close-up or a distant subject.
- **Cinematic light and shadow.** First Light combines a fixed plate or a sequence of held drawings with a moving light pass. Paint, metal and glass respond separately, so a reflection can flare while the surrounding shadows stay legible. Ingress adds camera movement, keeping the plate and the reflection aligned through a push-in.

### Ingress

![Four Blender previews of the pilot as a small reflection on the visor grows into a blue-white flare.](docs/screenshots/ingress-composite.jpg)

*Blender composite preview.* Follow the reflection across the visor. As the camera moves closer, the highlight grows bright enough to obscure the pilot’s eye while the ink lines on the suit stay sharp.

| RGB lighting pass | Final flare |
| --- | --- |
| ![Six views of the light pass with red and green highlights on the suit and helmet and a blue reflection on the visor.](docs/screenshots/ingress-light.jpg) | ![Nine consecutive frames in which the visor flare expands until the image holds on white.](docs/screenshots/ingress-flare.jpg) |
| Red records diffuse light, green picks out polished edges and blue isolates the reflection on the glass. | In frames 103–111, the compositor spreads the glint into rays until the frame turns white. |

## Character performance

The [performance module](pipelines/performance/) turns sparse direction into 32 channels of stepped facial and body animation. Keep the gaze on a fixed target as the head turns, tighten the jaw independently of the cheek and time the elbow to follow the upper arm. A held expression can share a drawing across multiple frames while light and reflections continue at full speed. Use the optional Blender adapter to drive your own shape keys and check that the paint and lighting scenes agree.

![First Light takes A, B and C at frames 12, 44, 60, 79 and 88, showing changes in the pilot's eyelids, gaze and mouth.](docs/screenshots/first-light-performance.jpg)

*First Light.* Read down each column to compare three takes. At frame 12, the pilot’s eyes are open in A and closed in B and C. At frame 79, notice how the lips part in B.

The screenshots illustrate the production workflow. The rigs, models, shot scores and full-resolution production files remain private. The checks below use synthetic inputs.

### Direct several views

**Multiview expressions v2** plays one performance across six calibrated views. Watch the pilot blink, glance up in surprise, hold their breath and ease into a smile.

![Six synchronized views of the pilot blinking, reacting to a surprise and smiling in a three-second loop.](docs/screenshots/expressions-six-views.gif)

*Sunward III · 72 frames at 24 fps.* The second blink starts just as the pilot relaxes. Watch the eyelids close together in the front view and the profile.

| 02 · Alarm | 03 · Clench | 07 · Joy |
| :---: | :---: | :---: |
| ![Front view with raised brows, wide eyes and parted lips.](docs/screenshots/expressions-front-02.jpg) | ![Front view with knitted brows and clenched teeth.](docs/screenshots/expressions-front-03.jpg) | ![Front view with closed eyes and a broad smile.](docs/screenshots/expressions-front-07.jpg) |
| ![High view with widened eyes under the helmet rim.](docs/screenshots/expressions-above-02.jpg) | ![High view with narrowed eyes and a tight jaw.](docs/screenshots/expressions-above-03.jpg) | ![High view with closed eyes and upturned mouth corners.](docs/screenshots/expressions-above-07.jpg) |

*Blender pose selector.* Each column shows the same pose from the front and from above. In the lower row the helmet rim hides part of the brows, so the eyes and mouth carry more of the expression. The numbers match the selector in Blender.

Run the [two-view example](examples/expressions/multiview.py) from the repository root with Python 3.12.

```sh
python3 -m examples.expressions.multiview
```

On frame 12 both views close their eyes and hold a smile of 0.60. Their drawing IDs differ. The example uses synthetic registrations and runs without artwork or Blender.

The [Blender 4.3 guide](pipelines/performance/multiview/) covers the six-camera stage, optional [Chinese sidebar ZIP](pipelines/performance/multiview/Orbital-Multiview-v2.zip), pose keys and transparent overlays. Rendering requires your own registered artwork and shot data. The stage switches among fixed views.

### Reuse a performance

The **expression library v1** saves a pose or a timed clip once and recalls it in other shots of the same character and view. For example, a character can raise a brow and blink while looking left, then repeat both beats more slowly while looking right. The second shot keeps its own gaze, pupil response and body motion.

Try the [sample take](examples/expressions/take.json) and [second shot](examples/expressions/shot.json) from the repository root with Python 3.12. The example uses the standard library and writes new files under `expression-demo/`. Choose a fresh output directory on subsequent runs.

```sh
python3 -m pipelines.performance.library init expression-demo/empty.json --character demo --view front
python3 -m pipelines.performance.library capture expression-demo/empty.json examples/expressions/take.json expression-demo/lift.json --name lift --start 5 --channels inside upper
python3 -m pipelines.performance.library capture expression-demo/lift.json examples/expressions/take.json expression-demo/library.json --name blink --start 8 --end 14 --channels blink
python3 -m pipelines.performance.library compose expression-demo/library.json examples/expressions/shot.json expression-demo/score.json
python3 -m pipelines.performance expression-demo/score.json expression-demo/sheet.json --edition demo-v1
```

Open `expression-demo/sheet.json`. At frame 7 the brow reaches 75% of its original lift. At frame 12 the eyes close. All 24 frames retain the second shot's `gaze_x` of 0.25 and `pitch` of −1 degree.

For Blender 4.3, download [GPT-Expressions-v1.zip](pipelines/performance/GPT-Expressions-v1.zip) or build it with `python3 -m pipelines.performance.build_addon GPT-Expressions-v1.zip`. The [sidebar walkthrough](pipelines/performance/README.md#blender-expressions-sidebar) covers the demo controls, saving a take and applying it to a new Action. The [Python API guide](pipelines/performance/README.md#reuse-an-expression-in-another-shot) covers channel masks, timing and hand corrections.

## Public tools

| Pipeline | Input | Output |
| --- | --- | --- |
| [Ink](pipelines/ink/ink.py) | One multilayer EXR with color, depth and normals | A transparent PNG with outlines, stepped shading and paper grain |
| [Performance](pipelines/performance/) | Sparse JSON control tracks or sampled motion | Exposure IDs, pose values and optional Blender controls |
| [Expression library](pipelines/performance/library.py) | A source performance and shot cues | Reusable JSON assets, a directed score or a new Blender Action |
| [Multiview expressions](pipelines/performance/multiview/) | A library, shot cues and calibrated views | Synchronized drawing IDs, a Blender stage or registered RGBA overlays |
| [First Light](pipelines/first_light/) | A base plate, optional keyed drawings and an RGBA light pass per frame | A fixed-camera lighting sequence and a silent H.264 master |
| [Ingress](pipelines/ingress/) | A still plate, an RGB light pass per frame and your own audio for the sound mix | A moving optical composite with sound and a silent master |

## Check the installation

The tested environment is Linux with Python 3.12, g++ with C++17 and OpenMP support, and FFmpeg with libx264. Run these commands from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest pipelines.performance.test_library pipelines.performance.test_views pipelines.performance.test_addons
python check_pipeline.py
```

The check creates temporary test passes, compiles both optical kernels, checks static and animated exposures, tests the performance controls and checks all three ink profiles. It needs no project files. The optional video encoders use FFmpeg.

## Ink a frame

Supply a 16:9 multilayer EXR at least 64 pixels wide. The expected channels are premultiplied scene-linear `ViewLayer.Combined.{R,G,B,A}`, depth in metres in `ViewLayer.Depth.Z` and normals in `ViewLayer.Normal.{X,Y,Z}`.

```sh
python pipelines/ink/ink.py input.exr output.png --profile medium
```

Use `near` for strong edges and contact shading, `medium` for the standard treatment or `far` for finer lines. A fixed `--seed` keeps the paper pattern stable.

## Composite a sequence

Each optical pipeline reads a base RGB plate named `Emulsion.png` from its cache directory. Place numbered linear EXR passes under `Light/`, starting at `0001.exr`. Use a separate writable cache for each shot. Start with a clean cache you control because the printer compiles and loads a native shared library there.

- **First Light** reads RGBA. The source uses red for paint and the light disc, green for metal, blue for glass response and alpha for coverage. The disc has intensity 8 at full coverage, quantized in thirds. Edit `flight.py` to change its projected path and exposure. For animated drawings, supply an [exposure sheet and paint directory](pipelines/performance/#print-an-animated-shot).
- **Ingress** reads RGB. Its printer registers the plate to the moving light pass. Adjust the camera, reflection and exposure curves in the local `flight.py` for your shot.

The included curves span 120 frames at 24 fps and use a 16:9 camera gate. For a quick preview, replace `1-120` with one frame number such as `76`. Render the full range before encoding.

```sh
python pipelines/first_light/print_film.py --cache light/Cache --out light/Frames --frames 1-120
python pipelines/first_light/encode.py --frames light/Frames --out light/FirstLight.mp4

python pipelines/ingress/print_film.py --cache ingress/Cache --out ingress/Frames --frames 1-120
python pipelines/ingress/encode.py --frames ingress/Frames --audio my-audio.wav --out ingress
```

The Ingress encoder takes a user-supplied audio track and writes both `Ingress.mp4` and `Ingress_Silent.mp4`. To encode just a silent sequence from either printer, use the First Light encoder with the corresponding frames. Encoders overwrite existing files at the selected output paths.

## License and credits

Choose the license for the component you use. The [license map](LICENSE) lists the covered paths and exclusions.

| Component | License | What that means |
| --- | --- | --- |
| [Expression library](pipelines/performance/), both Blender add-ons, their bundled dependencies, synthetic examples and performance checks | [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt) | Commercial use and sale are allowed. When redistributing covered code, follow the GPL's license, notice and source requirements. |
| Standalone [Ink](pipelines/ink/), [First Light](pipelines/first_light/) and [Ingress](pipelines/ingress/) tools | [PolyForm Noncommercial 1.0.0](LICENSES/PolyForm-Noncommercial-1.0.0.md) | These tools are source-available. Contact the project owner for a separate commercial license for uses outside the permitted purposes. |
| Original [renders, screenshots and GIFs](docs/screenshots/) by **topoftree** | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) | Credit the creator, link the source and license, indicate changes and use the covered artwork only for noncommercial purposes. Third-party rights are excluded. |

The two [Blender downloads](pipelines/performance/README.md#add-on-packages-and-licenses) include their editable source, notices and the full GPL text. You can use the add-ons commercially without a separate fee. Your own renders depend on the rights in the assets you use. Third-party dependencies retain their own licenses.

This project grew out of independent, unofficial animation studies inspired by Katsuhiro Otomo’s *Orbital Era*. The original creators and rights holders have no affiliation with this project and have not endorsed it. All rights in the original work, characters and designs remain with their respective holders. The software license grants no rights in earlier artwork, models, films, audio or production archives.
