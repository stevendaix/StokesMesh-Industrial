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
                    self.assertTrue(out.with_suffix(".faces.json").exists())
