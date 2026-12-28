# SPDX-License-Identifier: GPL-3.0-or-later
from dataclasses import dataclass
from pathlib import Path
import math
import subprocess
import json

_METHODS = {"tetrahedra", "hexcore", "polyhedra", "poly-hexcore", "hexahedra"}

@dataclass(frozen=True)
class MeshOptions:
    method: str = "poly-hexcore"
    size: float = 0.002
    layers: int = 0
    first: float = 0.0003
    ratio: float = 1.2
    cores: int = 1
    walls: tuple[str, ...] = ()

    def __post_init__(self):
        if self.method not in _METHODS:
            raise ValueError("unsupported fill method")
        if any(not math.isfinite(x) or x <= 0 for x in (self.size, self.first, self.ratio)):
            raise ValueError("sizes and ratio must be finite and positive")
        if type(self.layers) is not int or type(self.cores) is not int or self.layers < 0 or self.cores < 1:
            raise ValueError("invalid layer/core count")
        if self.layers and not self.walls:
            raise ValueError("layers require explicit walls")
        if any(not w or "," in w or any(c.isspace() for c in w) for w in self.walls):
            raise ValueError("invalid wall name")

@dataclass
class Mesher:
    case: Path
    executable: str = "stokesmesh"
    gmsh: str = "gmsh"
    timeout: float = 3600

    def __post_init__(self):
        self.case = Path(self.case).resolve()

    def run(self, *args):
        return subprocess.run([self.executable, *map(str, args)], check=True,
                              capture_output=True, text=True, timeout=self.timeout)

    def generate(self, surface, options=MeshOptions(), *, overwrite=False):
        surface = Path(surface).resolve(strict=True)
        if surface.suffix.lower() != ".stl":
            raise ValueError("use cad_to_surface first")
        if (self.case / "constant" / "polyMesh").exists() and not overwrite:
            raise FileExistsError("mesh already exists; choose a fresh case")
        self.case.mkdir(parents=True, exist_ok=True)
        args = ["fill", self.case, "--surface", surface, "--with", options.method,
                "--largest", options.size, "--cores", options.cores, "--gmsh", self.gmsh]
        if options.walls:
            args += ["--walls", ",".join(options.walls)]
        if options.layers:
            args += ["--layers", options.layers, "--first", options.first, "--ratio", options.ratio]
        return self.run(*args)

    def check(self):
        return self.run("check", self.case)

    def advise(self):
        return json.loads(self.run("advise", self.case, "--json").stdout)

    def export_fluent(self, destination, *, zones=False, solid_zones=()):
        destination = Path(destination).resolve()
        if destination.exists():
            raise FileExistsError(destination)
        if solid_zones and not zones:
            raise ValueError("solid_zones requires zones=True")
        args = ["export", self.case, "--fluent", destination]
        if zones:
            args += ["--fluent-zones"]
        if solid_zones:
            args += ["--solid-zones", ",".join(solid_zones)]
        return self.run(*args)
