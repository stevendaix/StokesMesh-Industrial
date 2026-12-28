# Python CAD and mesh adapter

Install with `python -m pip install "./industrial[cad]"`. Build the Rust executable and make it and Gmsh 4.12+ visible in PATH (the Python package and CLI are separate installations).

```python
from pathlib import Path
from stokesmesh_industrial import cad_to_surface, Mesher, MeshOptions

manifest = cad_to_surface("part.step", "surface.stl", size_m=0.002,
                          metres_per_unit=0.001)
# Check manifest against the CAD before selecting wall faces.
print(manifest)
m = Mesher(Path("case"), executable="stokesmesh", gmsh="gmsh")
m.generate("surface.stl", MeshOptions(size=0.002, method="poly-hexcore"))
m.check()
print(m.advise())
m.export_fluent("mesh.msh")
```

Use a new case and new output paths. The scale refers to Gmsh's imported coordinate units; verify bounding-box dimensions independently. For a known CAD face map, pass `face_names={1: "wall", 2: "inlet"}` using actual returned tags from that CAD import. For boundary layers explicitly list walls and specify the desired first height.

```bash
stokesmesh export case --fluent mesh.msh --fluent-zones --solid-zones metal
```

The opt-in Fluent zone exporter requires mutually exclusive, nonempty OpenFOAM cell zones covering all cells. Fluid is the default, solids must be named explicitly. It rejects mixed fluid/solid internal faces and unsupported patch types. It is not a complete CHT exporter. Do not rely on any Fluent result until import and geometry checks pass. The original exporter is unchanged.

## Tests
`PYTHONPATH=industrial python -m unittest discover -s industrial/tests -v` (PowerShell: `$env:PYTHONPATH="industrial"`). CAD integration is skipped if optional Gmsh is absent. CI installs it; no license server is used.

## Reusing the upstream test parts

The upstream `tests/make_parts.py`, `tests/run_features.py`, `tests/stacks.py` and
`tests/run_kinds.py` already provide analytical parts, layer measurements and
checkMesh comparisons. The industrial pipe regression imports the existing
rotated pipe generator and reuses the independent ASCII mesh and layer reader.
It builds tetrahedra, hexcore, polyhedra and poly-hexcore through the Python API
with five layers (0.004 first height, growth 1.2). It requires a passing
StokesMesh verdict, positive volumes, less than 0.5% volume error against the
STL reference, and median layer heights within 4% (matching the upstream
layer tolerance). It measures complete-layer coverage and records any fallback.
It checks Fluent ASCII coordinates, cell and face counts, face connectivity,
orientation and remapped cell zones. The two-fluid-zone case is a synthetic
even/odd partition, not a physical CHT simulation; mixed-material interfaces
must be refused while wall/shadow is unimplemented.

```bash
python -m pip install "./industrial[cad]" numpy
cargo build --release --locked --manifest-path rust/Cargo.toml
python industrial/tests/run_examples.py --stokesmesh rust/target/release/stokesmesh --gmsh gmsh --work example-results
```

Use a new work directory each time. Linux CI runs this end-to-end example and
publishes the JSON report, logs and Fluent mesh files as an artifact.
The parser tests run on both Linux and Windows; the real Windows Gmsh CLI
example is still unqualified. The checks are not a replacement for importing
the files into licensed Fluent. Additional upstream examples (elbow, wedge,
gyroid, drilled/core, air/chip/heater, rotor) are covered by the inherited
suite or are candidates for the next dedicated export/CHT tests.
