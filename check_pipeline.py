"""Smoke test each standalone compositor using temporary numeric test inputs."""

from pathlib import Path
import subprocess
import sys
import tempfile

import cv2
import numpy as np
import OpenEXR

ROOT = Path(__file__).resolve().parent / "pipelines"


def run(name, *args):
    subprocess.run([sys.executable, "-B", str(ROOT / name), *map(str, args)], check=True)


def check(path, shape):
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None or image.shape != shape or np.ptp(image) == 0:
        raise ValueError(f"Invalid output from {path.name}")


def smoke(folder):
    h, w = 144, 256
    y, x = np.mgrid[0:h, 0:w].astype("f")
    x /= w
    y /= h
    plane = np.ones_like(x)
    mask = ((x - 0.5)**2 + (y - 0.5)**2 < 0.14).astype("f")
    rgb = np.dstack((x, y, plane * 0.25))
    for name in ("first_light", "ingress"):
        cache = folder / name
        (cache / "Light").mkdir(parents=True)
        cv2.imwrite(str(cache / "Emulsion.png"), (rgb * 190).astype("uint8"))
        channels = {"R": x * 0.5, "G": y * 0.4, "B": mask * 0.25}
        if name == "first_light":
            channels["A"] = mask
        OpenEXR.File({}, channels).write(str(cache / "Light/0076.exr"))
        run(name + "/print_film.py", "--cache", cache, "--out", cache / "out",
            "--frames", 76, "--threads", 2)
        check(cache / "out/0076.png", (h, w, 3))
        print(f"{name} passed", flush=True)

    exr = folder / "layers.exr"
    channels = {
        "ViewLayer.Combined.R": x * mask,
        "ViewLayer.Combined.G": y * mask,
        "ViewLayer.Combined.B": mask * 0.2,
        "ViewLayer.Combined.A": mask,
        "ViewLayer.Depth.Z": 9 - 7 * mask,
        "ViewLayer.Normal.X": x * mask,
        "ViewLayer.Normal.Y": y * mask,
        "ViewLayer.Normal.Z": mask,
    }
    OpenEXR.File({}, channels).write(str(exr))
    for profile in ("near", "medium", "far"):
        out = folder / (profile + ".png")
        run("ink/ink.py", exr, out, "--profile", profile)
        check(out, (h, w, 4))
    print("ink passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        smoke(Path(directory))
