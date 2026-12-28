# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path
from stokesmesh_industrial import cad_to_surface
try:
    import gmsh
except (ImportError, OSError):
    gmsh = None

@unittest.skipIf(gmsh is None, "optional Gmsh runtime unavailable")
class CADIntegration(unittest.TestCase):
    def test_box_step_and_brep(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            gmsh.initialize()
            try:
                gmsh.model.add("box")
                gmsh.model.occ.addBox(0,0,0,10,20,30)
                gmsh.model.occ.synchronize()
                for suffix in ("step","brep"):
                    gmsh.write(str(root/f"box.{suffix}"))
            finally:
                gmsh.finalize()
            for suffix in ("step","brep"):
                with self.subTest(suffix=suffix):
                    out=root/f"{suffix}.stl"
                    report=cad_to_surface(root/f"box.{suffix}",out,
                        size_m=.005,metres_per_unit=.001)
                    self.assertEqual(len(report["faces"]),6)
                    self.assertGreater(sum(report["triangle_counts"].values()),12)
                    self.assertTrue(out.exists())
                    vertices = [tuple(map(float, line.split()[1:]))
                                for line in out.read_text().splitlines() if line.startswith("vertex ")]
                    for axis, expected in enumerate((.01,.02,.03)):
                        self.assertAlmostEqual(min(p[axis] for p in vertices),0.)
                        self.assertAlmostEqual(max(p[axis] for p in vertices),expected)
                    volume6 = 0.
                    for a,b,c in zip(vertices[::3],vertices[1::3],vertices[2::3]):
                        volume6 += a[0]*(b[1]*c[2]-b[2]*c[1]) + a[1]*(b[2]*c[0]-b[0]*c[2]) + a[2]*(b[0]*c[1]-b[1]*c[0])
                    self.assertAlmostEqual(volume6/6, .01*.02*.03, places=12)
                    self.assertTrue(out.with_suffix(".faces.json").exists())
