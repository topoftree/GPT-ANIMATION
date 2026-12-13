"""Smoke test each standalone compositor using temporary numeric test inputs."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

import cv2
import numpy as np
import OpenEXR

from pipelines.performance import ALL, denoise, sheet

ROOT = Path(__file__).resolve().parent / "pipelines"


def run(name, *args):
    subprocess.run([sys.executable, "-B", str(ROOT / name), *map(str, args)], check=True)


def check(path, shape):
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None or image.shape != shape or np.ptp(image) == 0:
        raise ValueError(f"Invalid output from {path.name}")


def check_performance():
    score = {
        "frames": 76,
        "tracks": {"blink": [[1, 0], [3, 1], [6, 0]], "pitch": [[4, 0], [12, 2]]},
        "phrases": {"concern": [[6, 0], [10, 0.7]]},
        "limits": {"pitch": [-1, 1]},
        "mute": ["uneven"],
        "freeze": 12,
    }
    chart = sheet(score, "smoke")
    rows = chart["frames"]
    assert set(rows["1"]["pose"]) == set(ALL)
    assert rows["3"]["pose"]["blink"] == 1
    assert rows["1"]["cel"] == rows["6"]["cel"]
    assert rows["12"] == rows["76"]
    assert rows["12"]["pose"]["pitch"] == 1
    assert rows["12"]["pose"]["knit"] > 0 and rows["12"]["pose"]["uneven"] == 0
    assert denoise([0, 1, 0, 1, 0], [1, 2, 5], 0.05) == [0, 1, 1, 0, 0]
    assert sheet({"frames": 1}, "smoke")["frames"]["1"]["cel"] == rows["1"]["cel"]
    return chart


def smoke(folder):
    chart = check_performance()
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
        if name == "first_light":
            row = chart["frames"]["76"]
            row["eyes"] = [430, 170, 470, 180, 0.5]
            (cache / "sheet.json").write_text(json.dumps(chart))
            (cache / "Light/0076.json").write_text(json.dumps({"cel": row["cel"], "frame": 76}))
            (cache / "Paint").mkdir()
            path = cache / "Paint" / (row["cel"] + ".png")
            cv2.imwrite(str(path), (rgb[:, :128] * 90).astype("uint8"))
            run("first_light/print_film.py", "--cache", cache, "--out", cache / "dynamic",
                "--sheet", cache / "sheet.json", "--frames", 76, "--threads", 2)
            out = cache / "dynamic/0076.png"
            check(out, (h, w, 3))
            assert not np.array_equal(cv2.imread(str(out)), cv2.imread(str(cache / "out/0076.png")))
            print("performance and dynamic exposure passed", flush=True)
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
