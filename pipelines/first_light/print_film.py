# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Compose a held plate or stepped EEVEE exposures with the animated angular response in linear light."""

from pathlib import Path
import argparse, ctypes, subprocess, time, json, re
import OpenEXR, cv2, numpy as np
from flight import plan, KEY

here = Path(__file__).resolve().parent


def make_printer(cache):
    cache.mkdir(exist_ok=True, parents=True)
    src = here / "optical.cpp"
    path = cache / "first_light_optics.so"
    if not path.exists() or path.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-O3",
                "-fno-math-errno",
                "-ffast-math",
                "-fopenmp",
                "-shared",
                "-fPIC",
                str(src),
                "-o",
                str(path),
            ],
            check=True,
        )
    fn = ctypes.CDLL(str(path.resolve())).develop
    ip = ctypes.c_int
    fn.argtypes = [ip, ip] + [ctypes.c_void_p] * 6 + [ip]
    fn.restype = None
    return fn


def soft(data, w):
    s = w / 1280
    # Separate the glow from the form of the bright, angular highlight.
    scale = cv2.resize(data, (w // 4, data.shape[0] // 4), interpolation=cv2.INTER_AREA)
    a = cv2.GaussianBlur(scale, (0, 0), max(1.0, s * 1.07))
    b = cv2.resize(scale, (w // 12, data.shape[0] // 12), interpolation=cv2.INTER_AREA)
    b = cv2.GaussianBlur(b, (0, 0), 2.06 * s)
    return tuple(cv2.resize(x, (w, data.shape[0]), interpolation=cv2.INTER_LINEAR) for x in (a, b))


def develop(develop_fn, negative, a, rays, threads, eyes=None):
    w, h = rays.shape[1], rays.shape[0]
    rgb = (
        negative
        if negative.shape[:2] == (h, w)
        else cv2.resize(negative, (w, h), interpolation=cv2.INTER_LANCZOS4)
    )
    # The disc uses a unit emission of 8. Other materials return diffuse values below 1.5.
    # At three samples, the encoded coverage falls into four non-overlapping ranges.
    coverage = np.clip(np.rint(rays[:, :, 0] * (3.0 / 8.0)) * (1.0 / 3.0), 0.0, 1.0)
    foreground = np.clip(rays[:, :, 3] - coverage, 0.0, 1.0)
    rays[:, :, 0] = np.clip(rays[:, :, 0] - coverage * 8.0, 0.0, 1.29)
    rays[:, :, 3] = coverage
    bleed, fog = soft(rays, w)
    rays[:, :, 3] = foreground
    rays = cv2.GaussianBlur(rays, (0, 0), 0.595 * w / 1280)
    if eyes is None:
        eyes = [408.8, 164.8, 450.13, 176.5, 1.0]
    eye_values = np.asarray(eyes, np.float32)
    if eye_values.shape != (5,) or not np.isfinite(eye_values).all() or not 0 <= eye_values[4] <= 1:
        raise ValueError("Expected two eye positions and one visibility value in [0,1]")
    param = np.asarray(
        [a[k] for k in ("frame", "u", "v", "radius", "theta", "light", "stop", "white")]
        + list(KEY)
        + eye_values.tolist(),
        np.float32,
    )
    film = np.empty((h, w, 3), np.uint8)
    assert all(x.flags.c_contiguous for x in (param, rgb, rays, bleed, fog, film))
    develop_fn(w, h, *[x.ctypes.data for x in (param, rgb, rays, bleed, fog, film)], threads)
    return film


def read(path):
    with OpenEXR.File(str(path)) as fp:
        return fp.channels()["RGBA"].pixels.astype("f")


def load_cel(path, plate, overlap):
    """Read either a full drawing or a left sub-gate at the final pixel pitch."""
    image = cv2.imread(str(path))
    if image is None:
        raise FileNotFoundError(path)
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    if image.shape == plate.shape:
        return image
    h, w = image.shape[:2]
    if h != plate.shape[0] or w > plate.shape[1] or not 0 <= overlap < w:
        raise ValueError(f"Invalid sub-gate or overlap at {path}")
    result = plate.copy()
    result[:, :w] = image
    if overlap:
        weights = np.linspace(1, 0, overlap, dtype="f")[None, :, None]
        result[:, w - overlap : w] = np.rint(
            image[:, -overlap:] * weights + plate[:, w - overlap : w] * (1 - weights)
        )
    return result


def run(a):
    cv2.setNumThreads(a.threads)
    dst = a.out
    dst.mkdir(parents=True, exist_ok=True)
    source = a.cache / "Emulsion.png"
    plate = cv2.imread(str(source))
    if plate is None:
        raise SystemExit(f"Supply a readable RGB plate at {source}")
    negative = cv2.cvtColor(plate, cv2.COLOR_BGR2RGB)
    develop_fn = make_printer(a.cache)
    negative_sizes = {}
    rows = json.loads(a.sheet.read_text())["frames"] if a.sheet else None
    last_key = last_image = None
    bank = a.bank or a.cache / "Paint"
    if a.field and not rows:
        raise ValueError("Windowed light passes require an exposure sheet")
    frames = []
    for item in a.frames.split(","):
        start, *rest = map(int, item.split("-"))
        frames.extend(range(start, rest[0] + 1 if rest else start + 1))
    for i in frames:
        path = a.cache / a.layer / ("%04d.exr" % i)
        if a.wait:
            while not path.is_file():
                time.sleep(0.5)
        stamp = time.monotonic()
        rays = read(path)
        row = None if rows is None else rows[str(i)]
        if row is not None:
            cel = row["cel"]
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", cel):
                raise ValueError("Use plain exposure IDs")
            sidecar = path.with_suffix(".json")
            if sidecar.exists():
                record = json.loads(sidecar.read_text())
                if record["cel"] != cel or record["frame"] != i:
                    raise ValueError(f"Pose mismatch at frame {i}")
                if record.get("window") and not a.field:
                    raise ValueError("Supply --field for windowed returns")
            if a.field:
                field = read(a.field / path.name)
                if field.shape[0] != rays.shape[0] or rays.shape[1] >= field.shape[1]:
                    raise ValueError(f"Light window does not fit the field at frame {i}")
                field[:, : rays.shape[1]] = rays
                rays = field
        if min(rays.shape[:2]) < 16:
            raise ValueError(f"Use an EXR at least 16 pixels wide and high: {path}")
        h, w = rays.shape[:2]
        if (w, h) not in negative_sizes:
            negative_sizes[w, h] = cv2.resize(negative, (w, h), interpolation=cv2.INTER_LANCZOS4)
        image = negative_sizes[w, h]
        eyes = None
        if row is not None:
            if (cel, w, h) != last_key:
                source = bank / (cel + ".png")
                if a.wait:
                    while not source.is_file():
                        time.sleep(0.5)
                last_image = load_cel(source, image, a.overlap)
                last_key = cel, w, h
            image = last_image
            eyes = row.get("eyes", [0, 0, 0, 0, 0])
        film = develop(develop_fn, image, plan(i), rays, a.threads, eyes)
        outpath = dst / ("%04d.png" % i)
        if not cv2.imwrite(str(outpath), film[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 1]):
            raise OSError(f"Cannot write {outpath}")
        print("Frame", i, "done", round(time.monotonic() - stamp, 2), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("Cache"))
    ap.add_argument("--out", type=Path, default=Path("Frames"))
    ap.add_argument("--layer", default="Light")
    ap.add_argument("--frames", default="1-120")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--sheet", type=Path, help="Optional JSON exposure chart")
    ap.add_argument("--bank", type=Path, help="Directory of PNG cels named by exposure ID")
    ap.add_argument("--field", type=Path, help="Full-size light EXRs for left-window passes")
    ap.add_argument("--overlap", type=int, default=48, help="Feather width for a left sub-gate")
    run(ap.parse_args())
