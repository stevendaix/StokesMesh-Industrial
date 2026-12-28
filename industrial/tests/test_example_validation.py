# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path

import numpy as np
from run_examples import validate_fluent

# One tetrahedron in the ASCII subset emitted by the exporter.
FLUENT = """(0 "test")
(2 3)
(10 (0 1 4 0 3))
(12 (0 1 1 0 0))
(13 (0 1 4 0 0))
(10 (1 1 4 1 3)(
0 0 0
1 0 0
0 1 0
0 0 1
))
(12 (2 1 1 1 0)(
2
))
(13 (4 1 4 3 5)(
3 3 2 1 1 0
3 2 4 1 1 0
3 4 3 1 1 0
3 3 4 2 1 0
))
(45 (2 fluid fluid)())
(45 (4 wall wall)())
"""


class FluentFixtureTest(unittest.TestCase):
    def test_exact_connectivity_and_corruption(self):
        points = np.array([(0,0,0),(1,0,0),(0,1,0),(0,0,1)], float)
        faces = [np.array(x) for x in [(0,1,2),(0,3,1),(0,2,3),(1,3,2)]]
        foam = points, faces, np.zeros(4, int), np.array([], int), {"wall": range(4)}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.msh"
            path.write_text(FLUENT)
            self.assertEqual(validate_fluent(path, foam)["cell_types"], {"2":1})
            for damaged in (FLUENT.replace("3 3 2 1 1 0", "3 2 3 1 1 0"),
                            FLUENT.replace("(12 (0 1 1 0 0))", "(12 (0 1 2 0 0))"),
                            FLUENT.replace("(45 (4 wall wall)())", "(45 (4 wall wrong)())")):
                path.write_text(damaged)
                with self.assertRaises(AssertionError):
                    validate_fluent(path, foam)
