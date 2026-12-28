# SPDX-License-Identifier: GPL-3.0-or-later
"""End-to-end qualification on the upstream pipe fixture; no OpenFOAM runtime required."""
import argparse
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from stokesmesh_industrial import Mesher, MeshOptions

# Reuse the canonical upstream geometry and independent ASCII mesh/layer reader.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from make_parts import pipe, rotate, volume, write
from stacks import read, stacks

METHODS = ("tetrahedra", "hexcore", "polyhedra", "poly-hexcore")
LAYERS = 5
FIRST = 0.004
RATIO = 1.2


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def validate_fluent(path, foam, zones=None):
    """Compare every exported ASCII face and cell reference against the source mesh.

    Only validates the ASCII subset emitted by our exporter, not Fluent's importer.
    zones is an optional ordered list of (name, original cell IDs) for remapping.
    """
    points, faces, owner, neighbour, patches = foam
    nc = 1 + max(int(max(owner)), int(max(neighbour)) if len(neighbour) else -1)
    text = Path(path).read_text(encoding="ascii")
    counts = {10: len(points), 12: nc, 13: len(faces)}
    for code, count in counts.items():
        header = re.search(rf"^\({code} \(0 1 ([0-9a-f]+) [0-9a-f ]+\)\)$", text, re.M)
        require(header is not None and int(header[1], 16) == count,
                f"Fluent section {code}: wrong declared count")
    sections = {10: [], 12: [], 13: []}
    for match in re.finditer(r"^\((10|12|13) \(([0-9a-f ]+)\)\(\s*\n(.*?)^\)\)$", text, re.M | re.S):
        code = int(match[1])
        fields = [int(x, 16) for x in match[2].split()]
        require(len(fields) == 5, "invalid section header")
        sections[code].append((fields, match[3]))

    require(len(sections[10]) == 1, "expected one coordinate section")
    hdr, body = sections[10][0]
    require(hdr[1:3] == [1, len(points)], "invalid coordinate range")
    xyz = np.asarray([float(x) for x in body.split()]).reshape(-1, 3)
    require(xyz.shape == points.shape and np.allclose(xyz, points, rtol=1e-12, atol=1e-12),
            "Fluent coordinates differ from the source mesh")

    zones = zones if zones is not None else [("fluid", list(range(nc)))]
    ordered = [int(c) for _, members in zones for c in members]
    require(sorted(ordered) == list(range(nc)), "invalid reference cell partition")
    ids = {c: i + 1 for i, c in enumerate(ordered)}
    require(len(sections[12]) == len(zones), "wrong number of Fluent cell sections")
    start = 1
    cell_kinds = {}
    for (hdr, body), (name, members) in zip(sections[12], zones):
        end = start + len(members) - 1
        require(hdr[1:3] == [start, end], f"invalid cell range for {name}")
        kinds = [int(x, 16) for x in body.split()]
        require(len(kinds) == len(members) and all(k in (2, 4, 5, 6, 7) for k in kinds),
                f"invalid cell types in {name}")
        require(f"(45 ({hdr[0]} fluid {name})())" in text, f"missing fluid zone {name}")
        for kind in kinds:
            cell_kinds[str(kind)] = cell_kinds.get(str(kind), 0) + 1
        start = end + 1

    seen = set()
    for hdr, body in sections[13]:
        start, end = hdr[1:3]
        rows = [line for line in body.splitlines() if line.strip()]
        require(1 <= start <= end <= len(faces) and len(rows) == end-start+1
                and hdr[4] == 5, "invalid face section range/type")
        for idx, row in zip(range(start-1, end), rows):
            require(idx not in seen, "overlapping face sections")
            seen.add(idx)
            other = ids[int(neighbour[idx])] if idx < len(neighbour) else 0
            expected = [len(faces[idx]), *[int(p)+1 for p in reversed(faces[idx])],
                        ids[int(owner[idx])], other]
            require([int(x, 16) for x in row.split()] == expected,
                    f"face {idx+1}: connectivity or orientation differs")
        if hdr[3] == 2:
            require(end <= len(neighbour), "interior section includes boundary faces")
        else:
            require(start > len(neighbour), "boundary section includes interior faces")
            matches = [name for name, ids_ in patches.items()
                       if ids_ and ids_.start == start-1 and ids_.stop == end]
            require(len(matches) == 1, "Fluent boundary range differs from source patches")
            name = matches[0]
            bc = {"wall": "wall", "inlet": "velocity-inlet", "outlet": "pressure-outlet"}.get(name)
            if bc:
                require(f"(45 ({hdr[0]} {bc} {name})())" in text, f"missing typed patch {name}")
    require(len(seen) == len(faces), "not all source faces were exported")
    return {"points": len(points), "cells": nc, "faces": len(faces),
            "cell_types": cell_kinds, "patches": sorted(patches)}


def write_partition(case, zones):
    """A synthetic disjoint cell-zone partition for testing index remapping."""
    path = case / "constant/polyMesh/cellZones"
    text = "FoamFile\n{\n version 2.0;\n format ascii;\n class cellZoneList;\n object cellZones;\n}\n"
    text += f"{len(zones)}\n(\n"
    for name, members in zones:
        text += f"{name}\n{{\n type cellZone;\n cellLabels List<label>\n{len(members)}\n(\n"
        text += "\n".join(map(str, members)) + "\n);\n}\n"
    path.write_text(text + ")\n", encoding="ascii")


def checked_pipe(work, exe, gmsh):
    raw = work / "pipe.stl"
    faces = {k: [rotate(t) for t in v] for k, v in pipe(0.5, 3.0).items()}
    reference = volume(faces)
    write(raw, faces)
    surface = work / "pipe_remesh.stl"
    tool = Mesher(work / "unused", executable=exe, gmsh=gmsh, timeout=300)
    tool.run("surface-remesh", raw, "--length", 0.06, "-o", surface)
    surface_report = json.loads(tool.run("surface-check", surface).stdout)
    require(surface_report["closed"], "remeshed pipe is not closed")
    return surface, reference


def run_case(work, exe, gmsh, surface, reference, method):
    case = work / method
    mesher = Mesher(case, executable=exe, gmsh=gmsh, timeout=300)
    start = time.perf_counter()
    made = mesher.generate(surface, MeshOptions(method=method, size=0.24, layers=LAYERS,
                                                 first=FIRST, ratio=RATIO, cores=2, walls=("wall",)))
    elapsed = time.perf_counter() - start
    (case / "fill.log").write_text(made.stdout + made.stderr, encoding="utf-8")
    check = mesher.check().stdout
    (case / "check.log").write_text(check, encoding="utf-8")
    # The upstream check command can exit zero even when its verdict is Failed.
    require("Mesh OK." in check, f"{method}: check did not pass")
    match = re.search(r"Min volume = ([-\d.eE+]+)\. Max volume = [-\d.eE+]+\.  Total volume = ([-\d.eE+]+)\.", check)
    require(match is not None, "volume not reported by check")
    minimum, actual = map(float, match.groups())
    error = abs(actual/reference - 1)
    require(minimum > 0 and error < 0.005, f"bad cell/total volume: {minimum}, {error}")
    angle = re.search(r"Mesh non-orthogonality Max: ([-\d.eE+]+) average: ([-\d.eE+]+)", check)
    skew = re.search(r"Max skewness = ([-\d.eE+]+) OK\.", check)
    require(angle is not None and skew is not None, "quality metrics missing from check")
    max_angle, avg_angle = map(float, angle.groups())
    max_skewness = float(skew[1])
    require(all(math.isfinite(x) for x in (max_angle, avg_angle, max_skewness)), "non-finite quality metrics")
    foam = read(case)
    heights = stacks(case, "wall", depth=LAYERS)
    full = [h for h in heights if len(h) == LAYERS]
    require(bool(full), "no complete stacks of five layers")
    median = np.median(full, axis=0)
    require(np.allclose(median, FIRST * RATIO ** np.arange(LAYERS), rtol=0.04, atol=1e-12),
            f"unexpected median layer heights: {median}")
    output = case / "pipe.msh"
    mesher.export_fluent(output)
    result = validate_fluent(output, foam)
    report = {"method": method, "status": "pass", "fill_seconds": elapsed,
              "minimum_volume": minimum, "volume": actual, "relative_volume_error": error,
              "max_non_orthogonality_deg": max_angle, "average_non_orthogonality_deg": avg_angle,
              "max_openfoam_skewness": max_skewness,
              "layer_coverage": len(full)/len(heights), "median_layer_heights": median.tolist(),
              "fallback_reported": "trying again with" in made.stdout, "fluent_ascii": result}

    if method == "tetrahedra":
        nc = result["cells"]
        zones = [("even", list(range(0, nc, 2))), ("odd", list(range(1, nc, 2)))]
        write_partition(case, zones)
        zoned = case / "pipe_zones.msh"
        mesher.export_fluent(zoned, zones=True)
        report["fluent_two_fluid_zones"] = validate_fluent(zoned, foam, zones)
        rejected = case / "unsupported_mixed.msh"
        try:
            mesher.export_fluent(rejected, zones=True, solid_zones=("even",))
        except subprocess.CalledProcessError as e:
            require("wall/shadow" in e.stderr and not rejected.exists(), "wrong mixed-material refusal")
        else:
            raise AssertionError("mixed fluid-solid faces must be rejected until wall/shadow is implemented")
        report["unsupported_mixed_material_refused"] = True
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stokesmesh", required=True)
    parser.add_argument("--gmsh", default="gmsh")
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    exe = str(Path(args.stokesmesh).resolve(strict=True))
    report = []
    try:
        surface, reference = checked_pipe(work, exe, args.gmsh)
        for method in METHODS:
            try:
                result = run_case(work, exe, args.gmsh, surface, reference, method)
            except Exception as e:
                result = {"method": method, "status": "fail", "error": str(e)}
                if isinstance(e, subprocess.CalledProcessError):
                    result.update(stdout=e.stdout, stderr=e.stderr)
            report.append(result)
            print(json.dumps(result), flush=True)
    except Exception as e:
        report.append({"method": "fixture", "status": "fail", "error": str(e)})
        if isinstance(e, subprocess.CalledProcessError):
            report[-1].update(stdout=e.stdout, stderr=e.stderr)
        print(json.dumps(report[-1]), flush=True)
    finally:
        (work / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return 0 if len(report) == len(METHODS) and all(r["status"] == "pass" for r in report) else 1


if __name__ == "__main__":
    sys.exit(main())
