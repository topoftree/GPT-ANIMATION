"""Bundle the expression sidebar from an explicit list of standalone sources."""

import argparse
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "gpt_expressions"


def build(output):
    output = Path(output)
    output.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as bundle:
        bundle.write(ROOT / "pipelines/performance/sidebar.py", PACKAGE + "/__init__.py")
        bundle.writestr(PACKAGE + "/pipelines/__init__.py", "")
        bundle.writestr(PACKAGE + "/pipelines/first_light/__init__.py", "")
        for path in (
            "LICENSE", "examples/expressions/take.json", "pipelines/first_light/flight.py",
            "pipelines/performance/__init__.py", "pipelines/performance/acting.py",
            "pipelines/performance/blender.py", "pipelines/performance/library.py",
        ):
            bundle.write(ROOT / path, PACKAGE + "/" + path)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(build(parser.parse_args().output))
