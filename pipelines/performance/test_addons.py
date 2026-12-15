# SPDX-License-Identifier: GPL-3.0-or-later

"""Check both distributed sidebars without importing Blender or a compositor."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from .build_addon import build
from .curves import hermite, pupil_light


ROOT = Path(__file__).resolve().parents[2]
PERF = ROOT / "pipelines/performance"
GPL = "GPL-3.0-or-later"


def read_archive(path):
    with ZipFile(path) as bundle:
        names = bundle.namelist()
        if len(names) != len(set(names)):
            raise ValueError(f"Duplicate archive entries in {path}")
        return {name: bundle.read(name) for name in names}


class AddonChecks(unittest.TestCase):
    def check_package(self, version, package, published, sources):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "addon.zip"
            build(target, addon=version)
            generated = read_archive(target)
            with self.assertRaises(FileExistsError):
                build(target, addon=version)

        shipped = read_archive(published)
        expected = {f"{package}/{f}" for f in sources | {"LICENSE", "NOTICE.txt"}}
        self.assertEqual(set(generated), expected)
        self.assertEqual(set(shipped), expected)
        for member in expected:
            with self.subTest(member=member):
                data = shipped[member]
                self.assertEqual(data, generated[member], f"Rebuild {published.name}")
                self.assertNotIn(b"polyform", data.lower())
                if member.endswith(".py"):
                    self.assertEqual(data.splitlines()[0], f"# SPDX-License-Identifier: {GPL}".encode())
                    compile(data, member, "exec")

        text = (ROOT / "LICENSES/GPL-3.0-or-later.txt").read_text(encoding="utf-8")
        self.assertIn("Version 3, 29 June 2007", text)
        self.assertIn("END OF TERMS AND CONDITIONS", text)
        self.assertEqual(shipped[f"{package}/LICENSE"], text.encode())
        self.assertIn(f"SPDX-License-Identifier: {GPL}".encode(), shipped[f"{package}/NOTICE.txt"])

    def test_expressions_zip(self):
        self.check_package("v1", "gpt_expressions", PERF / "GPT-Expressions-v1.zip", {
            "__init__.py", "pipelines/__init__.py", "examples/expressions/take.json",
            "pipelines/performance/__init__.py", "pipelines/performance/acting.py",
            "pipelines/performance/blender.py", "pipelines/performance/curves.py",
            "pipelines/performance/library.py",
        })

    def test_multiview_zip(self):
        self.check_package("v2", "orbital_multiview", PERF / "multiview/Orbital-Multiview-v2.zip",
                           {"__init__.py"})

    def test_reference_curve(self):
        # Known samples from the original 120-frame iris response.
        for frame, expected in [(0, 0.007), (5, 0.013632489795918367),
                                (76, 0.4978466262345084), (99, 1.3818908940359345),
                                (112, 4.994193105002872), (121, 7.7)]:
            self.assertAlmostEqual(pupil_light(frame), expected)
        keys = [(1, 0), (4, 1), (6, 1), (10, -1)]
        self.assertEqual(hermite(keys, 5), 1)
        self.assertEqual(hermite(keys, 8), 0.25)
        self.assertEqual(hermite([(2, -1)], 1), -1)


if __name__ == "__main__":
    unittest.main()
