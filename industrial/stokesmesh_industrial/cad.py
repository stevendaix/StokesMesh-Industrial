# SPDX-License-Identifier: GPL-3.0-or-later
"""Single watertight CAD volume to named STL facets, using Gmsh OCC.

CAD coordinates are explicitly scaled to metres by the caller. The surface
mesh is faceted; no exact BREP projection occurs in the volume mesher.
"""
from pathlib import Path
import math
import re
import json

CAD_EXTENSIONS = {".step", ".stp", ".iges", ".igs", ".brep"}
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*\Z")

def _orient_closed_shell(groups):
    """Orient one connected, closed triangular shell without changing patch membership."""
    triangles = [(name, tri) for name, tris in groups.items() for tri in tris]
    edges = {}
    for i, (_, (a, b, c)) in enumerate(triangles):
        if len({a, b, c}) != 3 or not all(math.isfinite(x) for p in (a, b, c) for x in p):
            raise ValueError("degenerate or non-finite CAD triangle")
        u = [b[k]-a[k] for k in range(3)]
        v = [c[k]-a[k] for k in range(3)]
        if math.hypot(u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]) == 0:
            raise ValueError("zero area CAD triangle")
        for u, v in ((a, b), (b, c), (c, a)):
            key = tuple(sorted((u, v)))
            edges.setdefault(key, []).append((i, u == key[0]))
    neighbours = [[] for _ in triangles]
    for incident in edges.values():
        if len(incident) != 2:
            raise ValueError("CAD triangulation is open or non-manifold")
        (i, forward_i), (j, forward_j) = incident
        # Identical edge directions require exactly one triangle to be flipped.
        different = forward_i == forward_j
        neighbours[i].append((j, different))
        neighbours[j].append((i, different))
    if not triangles:
        raise ValueError("empty CAD shell")
    flips = {0: False}
    pending = [0]
    while pending:
        i = pending.pop()
        for j, different in neighbours[i]:
            wanted = flips[i] ^ different
            if j in flips:
                if flips[j] != wanted:
                    raise ValueError("CAD shell has inconsistent orientation")
            else:
                flips[j] = wanted
                pending.append(j)
    if len(flips) != len(triangles):
        raise ValueError("prototype requires one connected shell; cavities are not supported")
    oriented = [(name, (a, c, b) if flips[i] else (a, b, c))
                for i, (name, (a, b, c)) in enumerate(triangles)]
    origin = oriented[0][1][0]
    def six_volume(tri):
        a, b, c = ([p[k]-origin[k] for k in range(3)] for p in tri)
        return a[0]*(b[1]*c[2]-b[2]*c[1]) + a[1]*(b[2]*c[0]-b[0]*c[2]) + a[2]*(b[0]*c[1]-b[1]*c[0])
    volume = math.fsum(six_volume(tri) for _, tri in oriented)
    if not math.isfinite(volume) or volume == 0:
        raise ValueError("CAD shell has no finite nonzero enclosed volume")
    result = {name: [] for name in groups}
    for name, (a, b, c) in oriented:
        result[name].append((a, c, b) if volume < 0 else (a, b, c))
    return result

def cad_to_surface(source, destination, *, size_m, metres_per_unit, face_names=None):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).resolve()
    if source.suffix.lower() not in CAD_EXTENSIONS:
        raise ValueError("expected STEP, IGES or BREP")
    if destination.suffix.lower() != ".stl":
        raise ValueError("destination must be STL")
    if destination.exists() or destination.with_suffix(".faces.json").exists():
        raise FileExistsError(destination)
    if any(not math.isfinite(x) or x <= 0 for x in (size_m, metres_per_unit)):
        raise ValueError("size and scale must be finite and positive")
    import gmsh  # optional GPL dependency
    if gmsh.isInitialized():
        raise RuntimeError("CAD import requires an independent Gmsh session")
    gmsh.initialize()
    try:
        gmsh.model.add("industrial-cad")
        gmsh.model.occ.importShapes(str(source))
        gmsh.model.occ.synchronize()
        volumes = gmsh.model.getEntities(3)
        if len(volumes) != 1:
            raise ValueError("prototype requires exactly one closed CAD volume")
        boundary = gmsh.model.getBoundary(volumes, oriented=True, combined=True)
        faces = {abs(tag): 1 if tag > 0 else -1 for dim, tag in boundary if dim == 2}
        if not faces:
            raise ValueError("empty CAD volume")
        names = {tag: f"face_{tag}" for tag in faces}
        for tag, name in (face_names or {}).items():
            if tag not in faces or not _NAME.fullmatch(name):
                raise ValueError("unknown face or invalid patch name")
            names[tag] = name
        gmsh.option.setNumber("Mesh.MeshSizeMin", size_m / metres_per_unit)
        gmsh.option.setNumber("Mesh.MeshSizeMax", size_m / metres_per_unit)
        gmsh.option.setNumber("Mesh.ElementOrder", 1)
        gmsh.model.mesh.generate(2)
        nodes, coords, _ = gmsh.model.mesh.getNodes()
        points = {int(n): tuple(float(v)*metres_per_unit for v in coords[3*i:3*i+3]) for i,n in enumerate(nodes)}
        groups = {}
        for tag, sign in sorted(faces.items()):
            types, _, elements = gmsh.model.mesh.getElements(2, tag)
            tris = groups.setdefault(names[tag], [])
            for kind, ids in zip(types, elements):
                if kind != 2 or len(ids) % 3:
                    raise ValueError("expected linear triangular CAD elements")
                for i in range(0,len(ids),3):
                    a,b,c = (points[int(n)] for n in ids[i:i+3])
                    tris.append((a,b,c) if sign > 0 else (a,c,b))
        if not all(groups.values()):
            raise ValueError("empty boundary patch")
        groups = _orient_closed_shell(groups)
        with destination.open("x", encoding="ascii") as f:
            for name, tris in groups.items():
                f.write(f"solid {name}\n")
                for a,b,c in tris:
                    u = [b[i]-a[i] for i in range(3)]
                    v = [c[i]-a[i] for i in range(3)]
                    n = [u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
                    norm = math.hypot(*n)
                    if norm == 0:
                        raise ValueError("zero area CAD triangle")
                    f.write("facet normal " + " ".join(str(x/norm) for x in n) + "\nouter loop\n")
                    for p in (a,b,c):
                        f.write("vertex " + " ".join(format(x,".17g") for x in p) + "\n")
                    f.write("endloop\nendfacet\n")
                f.write(f"endsolid {name}\n")
        manifest = {"schema":1,"metres_per_unit":metres_per_unit,"size_m":size_m,
                    "faces":{str(k):v for k,v in names.items()},
                    "triangle_counts":{k:len(v) for k,v in groups.items()}}
        destination.with_suffix(".faces.json").write_text(json.dumps(manifest, indent=2),encoding="utf-8")
        return manifest
    finally:
        gmsh.finalize()
