# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Encode matching full and silent masters with BT.709 metadata."""

from pathlib import Path
import argparse, subprocess


def movies(out, frames, wave, threads):
    out.mkdir(exist_ok=True, parents=True)
    common = ["ffmpeg", "-hide_banner", "-v", "error", "-y"]
    dst = out / "Ingress.mp4"
    subprocess.run(
        common
        + [
            "-framerate",
            "24",
            "-start_number",
            "1",
            "-i",
            str(frames / "%04d.png"),
            "-i",
            str(wave),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-vf",
            "scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-tune",
            "film",
            "-crf",
            "13",
            "-threads",
            str(threads),
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-g",
            "48",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
            "-t",
            "5",
            "-movflags",
            "+faststart",
            str(dst),
        ],
        check=True,
    )
    subprocess.run(
        common
        + [
            "-i",
            str(dst),
            "-map",
            "0:v:0",
            "-c",
            "copy",
            "-an",
            "-movflags",
            "+faststart",
            str(out / "Ingress_Silent.mp4"),
        ],
        check=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=Path("."))
    p.add_argument("--frames", type=Path, default=Path("Frames"))
    p.add_argument("--audio", type=Path, default=Path("Cache/Ingress.wav"))
    p.add_argument("--threads", type=int, default=4)
    a = p.parse_args()
    movies(a.out, a.frames, a.audio, a.threads)
