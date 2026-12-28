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
CAD adapter uses OCC through Gmsh's Python API; exports a faceted STL and JSON metadata, not analytic BREP through the volume mesher. Only one closed solid with one connected shell is accepted; cavities and disconnected shells are explicitly rejected until nesting is supported. CAD names supplied explicitly; OCC entity tags are not guaranteed stable across re-imports. CAD scaling applies to coordinates returned by Gmsh after import, not necessarily native file units. IGES, multi-body, extraction of coolant volumes, and geometry repair remain unqualified. Fluent zone writer rejects unsupported patch types and fluid-solid internal faces; wall-shadow generation and streaming output are pending.

## Upstream-first contributions

Keep each general-purpose change on a branch based on upstream main, with an English rationale, a reproducer/regression test, and no unrelated industrial changes. Review in this fork first. Submit to dhanninacs/StokesMesh only after qualification and explicit review approval; do not assume merge acceptance. Preserve upstream GPL notices and license terms. No CONTRIBUTING.md or CLA.md found at the standard root/.github paths at the baseline; confirm maintainer-specific requirements before submitting.

Proposed sequence:
1. Gmsh stale output protection (independent branch `upstream/gmsh-fresh-output`, fork PR #2).
2. Gmsh failure handling and malformed mesh reader regression tests, keeping supported-version behavior explicit.
3. Isolated quality/strict fill fallback improvements and diagnostics.
4. Fluent cell zones, followed by verified fluid-solid wall/shadow handling and streaming export.
5. Optional CAD adapter and Python API, without mandatory dependencies for the Rust CLI.
6. Layer, poly-hexcore and scalability changes supported by reproducible benchmarks.

Synchronize upstream frequently; avoid sweeping rewrites and keep unqualified CAD/Fluent features off the release branch.
