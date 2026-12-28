# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from stokesmesh_industrial import Mesher, MeshOptions, cad_to_surface
from stokesmesh_industrial.cad import _orient_closed_shell

class TestAPI(unittest.TestCase):
    def test_invalid_options(self):
        for kw in ({"size":0}, {"size":float("nan")}, {"layers":2}, {"cores":0}, {"method":"invalid"}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                MeshOptions(**kw)

    def test_command(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input file.stl"
            p.touch()
            m=Mesher(Path(d)/"case")
            with patch("subprocess.run") as run:
                m.generate(p,MeshOptions(layers=3,walls=("wall",)))
                args=run.call_args.args[0]
                self.assertIn(str(p.resolve()),args)
                self.assertIn("poly-hexcore",args)
                self.assertIn("--first",args)
                self.assertTrue(run.call_args.kwargs["check"])
                self.assertNotIn("shell",run.call_args.kwargs)

    def test_existing_mesh_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.stl"; p.touch()
            m=Mesher(Path(d)/"case")
            (m.case/"constant"/"polyMesh").mkdir(parents=True)
            with self.assertRaises(FileExistsError):
                m.generate(p)

    def test_export_zones(self):
        with tempfile.TemporaryDirectory() as d, patch("subprocess.run") as run:
            m=Mesher(Path(d)/"case")
            m.export_fluent(Path(d)/"x.msh",zones=True,solid_zones=("metal",))
            self.assertIn("--fluent-zones",run.call_args.args[0])
            self.assertIn("metal",run.call_args.args[0])
            with self.assertRaises(ValueError):
                m.export_fluent(Path(d)/"x.msh",solid_zones=("metal",))

    def test_shell_orientation(self):
        a,b,c,d = (0.,0.,0.), (1.,0.,0.), (0.,1.,0.), (0.,0.,1.)
        groups = {"wall": [(a,b,c), (a,b,d), (a,d,c)], "outlet": [(b,c,d)]}
        fixed = _orient_closed_shell(groups)
        self.assertEqual(len(fixed["wall"]),3)
        self.assertEqual(fixed["outlet"],[(b,c,d)])
        self.assertIn((a,c,b),fixed["wall"])
        with self.assertRaisesRegex(ValueError,"open or non-manifold"):
            _orient_closed_shell({"wall": groups["wall"]})
        with self.assertRaisesRegex(ValueError,"open or non-manifold"):
            _orient_closed_shell({"wall": groups["wall"] + [(a,b,c)], "outlet": groups["outlet"]})

    def test_invalid_cad_format(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.obj"; p.touch()
            with self.assertRaises(ValueError):
                cad_to_surface(p,Path(d)/"x.stl",size_m=.01,metres_per_unit=.001)

if __name__ == "__main__":
    unittest.main()
