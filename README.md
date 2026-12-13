# GPT-ANIMATION

**A rendering pipeline and cinematic lighting system for hand-drawn cel animation in Blender, developed with GPT-6.3.**

Imagine a close-up of a pilot as the sun clears the edge of a space station. A thin reflection crosses the visor. The face stays in two clean tones, the ink holds along the helmet rim, and only then does the light bloom across the frame. That balance between graphic clarity and the behavior of light is the goal of GPT-ANIMATION.

## From Blender passes to a finished shot

Blender supplies the geometry, camera and lighting passes. The Python and C++ tools here run outside Blender, giving artists separate control over the drawing and the photographic effects.

- **Ink and cel shading.** Ink finds silhouettes and creases from alpha, depth, surface normals and changes in brightness. It groups tones into distinct shapes, then adds hatching, paper texture and fine grain. Artists can adjust line weight for a close-up or a distant subject.
- **Cinematic light and shadow.** First Light combines a fixed plate with a moving light pass. Paint, metal and glass respond separately, so a reflection can flare while the surrounding shadows stay legible. Ingress adds camera movement, keeping the plate and the reflection aligned through a push-in.

## Character performance

The wider project also includes an **in-house micro-expression and micro-movement system** for character animation. It focuses on the small changes that make a held pose feel alive. A pilot's gaze can shift toward a light before the head follows, or the eyelids can tighten as the glare builds.

The character controls, production rigs, models and shot assets remain private. This repository contains the standalone rendering and compositing tools. You can test them with generated inputs or use your own Blender passes.

## Public tools

| Pipeline | Input | Output |
| --- | --- | --- |
| [Ink](pipelines/ink/ink.py) | One multilayer EXR with color, depth and normals | A transparent PNG with outlines, stepped shading and paper grain |
| [First Light](pipelines/first_light/) | A still plate and an RGBA light pass per frame | A fixed-camera lighting sequence and a silent H.264 master |
| [Ingress](pipelines/ingress/) | A still plate, an RGB light pass per frame and your own audio for the sound mix | A moving optical composite with sound and a silent master |

## Check the installation

The tested environment is Linux with Python 3.12, g++ with C++17 and OpenMP support, and FFmpeg with libx264. Run these commands from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python check_pipeline.py
```

The check creates temporary test passes, compiles both optical kernels, renders one frame through each and checks all three ink profiles. It needs no project files. The optional video encoders use FFmpeg.

## Ink a frame

Supply a 16:9 multilayer EXR at least 64 pixels wide. The expected channels are premultiplied scene-linear `ViewLayer.Combined.{R,G,B,A}`, depth in metres in `ViewLayer.Depth.Z` and normals in `ViewLayer.Normal.{X,Y,Z}`.

```sh
python pipelines/ink/ink.py input.exr output.png --profile medium
```

Use `near` for strong edges and contact shading, `medium` for the standard treatment or `far` for finer lines. A fixed `--seed` keeps the paper pattern stable.

## Composite a sequence

Each optical pipeline reads a fixed RGB plate named `Emulsion.png` from its cache directory. Place numbered linear EXR passes under `Light/`, starting at `0001.exr`. Use a separate writable cache for each shot. Start with a clean cache you control because the printer compiles and loads a native shared library there.

- **First Light** reads RGBA. The source uses red for paint and the light disc, green for metal, blue for glass response and alpha for coverage. The disc has intensity 8 at full coverage, quantized in thirds. Edit `flight.py` to change its projected path and exposure.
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
