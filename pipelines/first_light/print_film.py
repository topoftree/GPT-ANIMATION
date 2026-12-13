"""Compose a fixed EEVEE exposure with the animated angular response in linear light."""

from pathlib import Path
import argparse, ctypes, subprocess, time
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


def develop(develop_fn, negative, a, rays, threads):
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
    param = np.asarray(
        [a[k] for k in ("frame", "u", "v", "radius", "theta", "light", "stop", "white")] + list(KEY),
        np.float32,
    )
    film = np.empty((h, w, 3), np.uint8)
    assert all(x.flags.c_contiguous for x in (param, rgb, rays, bleed, fog, film))
    develop_fn(w, h, *[x.ctypes.data for x in (param, rgb, rays, bleed, fog, film)], threads)
    return film


def read(path):
    with OpenEXR.File(str(path)) as fp:
        return fp.channels()["RGBA"].pixels.astype("f")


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
        if min(rays.shape[:2]) < 16:
            raise ValueError(f"Use an EXR at least 16 pixels wide and high: {path}")
        h, w = rays.shape[:2]
        if (w, h) not in negative_sizes:
            negative_sizes[w, h] = cv2.resize(negative, (w, h), interpolation=cv2.INTER_LANCZOS4)
        film = develop(develop_fn, negative_sizes[w, h], plan(i), rays, a.threads)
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
    run(ap.parse_args())
