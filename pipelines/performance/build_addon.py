# SPDX-License-Identifier: GPL-3.0-or-later

"""Build either Blender sidebar from a fixed, source-only file list."""

import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "gpt_expressions"
PERFORMANCE = "pipelines/performance"
MARKER = b"# SPDX-License-Identifier: GPL-3.0-or-later"
LICENSE = "LICENSES/GPL-3.0-or-later.txt"
NOTICE = PERFORMANCE + "/ADDON-NOTICE.txt"

# Archive paths are relative to the add-on's importable package. The generated
# package marker keeps the embedded modules independent of the parent checkout.
ADDONS = {
    "v1": (PACKAGE, {
        "__init__.py": PERFORMANCE + "/sidebar.py",
        "pipelines/__init__.py": None,
        "examples/expressions/take.json": "examples/expressions/take.json",
        **{f"{PERFORMANCE}/{f}.py": f"{PERFORMANCE}/{f}.py"
           for f in ("__init__", "acting", "blender", "curves", "library")},
    }),
    "v2": ("orbital_multiview", {
        "__init__.py": PERFORMANCE + "/multiview/orbital_multiview/__init__.py",
    }),
}


def build(output, *, addon="v1"):
    """Build a new ZIP. The default keeps the original build(output) API."""
    package, sources = ADDONS[addon]
    files = {}
    for dest, source in {**sources, "LICENSE": LICENSE, "NOTICE.txt": NOTICE}.items():
        data = (ROOT / source).read_bytes() if source else MARKER + b"\n"
        data = data.replace(b"\r\n", b"\n")
        if dest.endswith(".py") and not data.startswith(MARKER + b"\n"):
            raise ValueError(f"Expected a GPL-3.0-or-later source header in {source}")
        files[dest] = data

    output = Path(output)
    output.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(output, "x") as bundle:
        for dest, data in sorted(files.items()):
            # Avoid copying host timestamps, permissions or path metadata.
            info = ZipInfo(f"{package}/{dest}")
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, data, compress_type=ZIP_DEFLATED)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--addon", choices=ADDONS, default="v1")
    args = parser.parse_args()
    print(build(args.output, addon=args.addon))
