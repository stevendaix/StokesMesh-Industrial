# Industrial roadmap

Baseline: upstream `6e50bf265d2b2828c6fee04e45e2f34f58863260`. GPLv3 or later for new code; preserve upstream copyright, license, credits and citations.

| Work item | Priority | Acceptance |
|---|---|---|
| Reproducible Rust build | P0 | Linux and Windows compile, locked Cargo, upstream + new tests pass |
| Native cfMesh fallback | P0 | OpenFOAM 14 Linux build, FoamWin source-based Windows build in separate job; no proprietary GUI required |
| CAD intake | P0 | STEP/BREP/IGES fixtures, correct units, closed oriented manifold surface, per-face CAD map; no silent tessellation loss |
| Python API | P0 | Explicit options, subprocess error propagation, overwrite protection, actual Gmsh + StokesMesh fixture |
| Fluent export | P0 | Valid cell/face zones, explicit types, absolute volumes and connectivity round-trip in Fluent; stream large meshes |
| CHT | P0 | Multi-solid Boolean fragmentation/shared topology, paired wall/shadow faces, fluid/solid material assignment, heat conservation |
| Quality | P1 | Document metric definitions (Fluent orthogonal quality/skewness separate from OpenFOAM metrics), inspect first layer height and volume |
| Poly-hexcore | P1 | Strict mode and fallback reporting, hex fraction vs target, narrow gap and prism coverage studies |
| Benchmarks | P2 | Cube, pipe, BFS, NACA0012, heated channel, CHT cold plate, 1–50M cells; independent timing incl. CAD and peak memory |

## Release gates
No production release until an independent build, license/dependency inventory, positive cell volumes, boundary and material zone conservation, and real Fluent import are demonstrated. Separate the GUI (not GPL) from this fork. Never commit private geometries or solver license data. Upstream changes should be merged deliberately; no changes to CFDX are part of this repository.

## Known prototype limits
CAD adapter uses OCC through Gmsh's Python API; exports a faceted STL and JSON metadata, not analytic BREP through the volume mesher. Only one closed solid is accepted. CAD names supplied explicitly; OCC entity tags are not guaranteed stable across re-imports. CAD scaling applies to coordinates returned by Gmsh after import, not necessarily native file units. IGES, multi-body, extraction of coolant volumes, and geometry repair remain unqualified. Fluent zone writer rejects unsupported patch types and fluid-solid internal faces; wall-shadow generation and streaming output are pending.
