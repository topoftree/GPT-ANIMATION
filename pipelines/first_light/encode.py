# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Encode the five-second silent, progressive BT.709 master."""

from pathlib import Path
import argparse, subprocess


def encode(out, frames, threads):
    out.parent.mkdir(exist_ok=True, parents=True)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-framerate",
            "24",
            "-start_number",
            "1",
            "-i",
            str(frames / "%04d.png"),
            "-map",
            "0:v:0",
            "-an",
            "-sn",
            "-dn",
            "-frames:v",
            "120",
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
            "-movflags",
            "+faststart",
            str(out),
        ],
        check=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=Path("FirstLight.mp4"))
    p.add_argument("--frames", type=Path, default=Path("Frames"))
    p.add_argument("--threads", type=int, default=4)
    a = p.parse_args()
    encode(a.out, a.frames, a.threads)
