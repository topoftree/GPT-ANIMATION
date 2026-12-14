# GPT-ANIMATION

**Rendering, cinematic lighting and selective character performance for hand-drawn cel animation in Blender, developed with GPT-6.3.**

Imagine a close-up of a pilot as the sun clears the edge of a space station. A thin reflection crosses the visor. The face stays in two clean tones, the ink holds along the helmet rim, and only then does the light bloom across the frame. That balance between graphic clarity and the behavior of light is the goal of GPT-ANIMATION.

## From Blender passes to a finished shot

Blender supplies the geometry, camera and lighting passes. The Python and C++ compositors run outside Blender. An optional Blender adapter connects the timing system to character controls.

- **Ink and cel shading.** Ink finds silhouettes and creases from alpha, depth, surface normals and changes in brightness. It groups tones into distinct shapes, then adds hatching, paper texture and fine grain. Artists can adjust line weight for a close-up or a distant subject.
- **Cinematic light and shadow.** First Light combines a fixed plate or a sequence of held drawings with a moving light pass. Paint, metal and glass respond separately, so a reflection can flare while the surrounding shadows stay legible. Ingress adds camera movement, keeping the plate and the reflection aligned through a push-in.

## Character performance

The [performance module](pipelines/performance/) turns sparse direction into 32 channels of stepped facial and body animation. Keep the gaze on a fixed target as the head turns, tighten the jaw independently of the cheek and time the elbow to follow the upper arm. A held expression can share a drawing across multiple frames while light and reflections continue at full speed. Use the optional Blender adapter to drive your own shape keys and check that the paint and lighting scenes agree.

Production rigs, models, shot scores and rendered media stay private. The checks below use synthetic inputs.

## Public tools

| Pipeline | Input | Output |
| --- | --- | --- |
| [Ink](pipelines/ink/ink.py) | One multilayer EXR with color, depth and normals | A transparent PNG with outlines, stepped shading and paper grain |
| [Performance](pipelines/performance/) | Sparse JSON control tracks or sampled motion | Exposure IDs, pose values and optional Blender controls |
| [First Light](pipelines/first_light/) | A base plate, optional keyed drawings and an RGBA light pass per frame | A fixed-camera lighting sequence and a silent H.264 master |
| [Ingress](pipelines/ingress/) | A still plate, an RGB light pass per frame and your own audio for the sound mix | A moving optical composite with sound and a silent master |

## Check the installation

The tested environment is Linux with Python 3.12, g++ with C++17 and OpenMP support, and FFmpeg with libx264. Run these commands from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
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

The standalone source is available under the [PolyForm Noncommercial License 1.0.0](LICENSE). See its permitted purposes and notice requirements before reuse. It grants no general permission for commercial use. Third-party dependencies retain their own terms.

This project grew out of independent, unofficial animation studies inspired by Katsuhiro Otomo’s *Orbital Era*. The original creators and rights holders have no affiliation with this project and have not endorsed it. All rights in the original work, characters and designs remain with their respective holders. The software license grants no rights in earlier artwork, models, films, audio or production archives.
