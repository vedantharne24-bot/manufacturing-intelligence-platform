"""Geometry extraction from STEP and STL. Geometry only: no manufacturing process is inferred."""
import io
import numpy as np
import trimesh

ALLOWED = {".stl", ".step", ".stp"}


class CadError(ValueError):
    pass


def sniff(name: str, data: bytes) -> str:
    ext = "." + name.lower().rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED:
        raise CadError("Only STEP, STP and STL files are accepted.")
    if ext == ".stl":
        ascii_ = data[:5].lower() == b"solid" and b"facet" in data[:2000]
        ok = ascii_ or (len(data) >= 84 and len(data) == 84 + 50 * int.from_bytes(data[80:84], "little"))
    else:
        ok = data[:64].lstrip().startswith(b"ISO-10303-21")
    if not ok:
        raise CadError("The file content does not match its extension.")
    return ext


def load(name: str, data: bytes) -> tuple[trimesh.Trimesh, dict]:
    ext = sniff(name, data)
    try:
        if ext == ".stl":
            mesh = trimesh.load(io.BytesIO(data), file_type="stl", force="mesh")
        else:
            import cascadio
            glb = cascadio.load(data, file_type="step", tol_linear=.05, tol_angular=.2)
            mesh = trimesh.load(io.BytesIO(glb), file_type="glb").to_geometry()
            mesh.apply_scale(1000)        # cascadio returns metres
        if not len(mesh.faces):
            raise CadError("The file contains no surfaces.")
        mesh.merge_vertices()
    except CadError:
        raise
    except Exception as e:
        raise CadError(f"The file could not be read as geometry ({type(e).__name__}).")
    dims = mesh.extents
    vol = abs(float(mesh.volume)) if mesh.is_watertight else None
    # A face belongs to a curved surface if it meets a neighbour at a small but non-zero angle.
    curved = np.zeros(len(mesh.faces), bool)
    ang = np.degrees(mesh.face_adjacency_angles)
    curved[mesh.face_adjacency[(ang > .5) & (ang < 20)].ravel()] = True
    is_flat = ~curved
    flat = float(mesh.area_faces[is_flat].sum() / mesh.area)
    bbox = float(np.prod(dims))
    hull = float(mesh.convex_hull.volume) if bbox > 0 else 0.0
    g = {"format": ext[1:].upper().replace("STP", "STEP"), "units": "mm" if ext != ".stl" else "mm (assumed: STL carries no unit)",
         "bbox_mm": [float(x) for x in dims], "volume_cm3": None if vol is None else vol / 1000, "area_cm2": float(mesh.area) / 100, "watertight": bool(mesh.is_watertight), "triangles": len(mesh.faces),
         "bodies": int(mesh.body_count), "bbox_volume_cm3": bbox / 1000, "fill_ratio": None if vol is None or not bbox else vol / bbox, "planar_area_share": flat,
         "convexity": None if vol is None or not hull else vol / hull, "euler_number": int(mesh.euler_number), "through_hole_estimate": max(0, int(mesh.body_count) - int(mesh.euler_number) // 2) if mesh.is_watertight else None,
         "notes": ["Volume and area come from the triangulated surface, so curved faces carry a small tessellation error.", "Through-hole count is the topological genus, which counts handles as well as holes.",
                   "The manufacturing process is not inferred from geometry."] + ([] if mesh.is_watertight else ["The mesh is not watertight, so volume cannot be calculated."])}
    return mesh, g
