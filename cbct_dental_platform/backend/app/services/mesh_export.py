"""Export label surfaces as STL/OBJ using PyVista (VTK) + marching cubes."""
from __future__ import annotations

import logging
from pathlib import Path

import nibabel as nib
import numpy as np
import pyvista as pv
from nibabel.affines import apply_affine
from skimage.measure import marching_cubes

from app.constants import LABEL_NAMES

log = logging.getLogger(__name__)


def _mesh_from_label(data: np.ndarray, affine: np.ndarray, label_id: int) -> pv.PolyData | None:
    mask = (data == label_id).astype(np.float32)
    if mask.sum() < 50:
        return None
    try:
        verts, faces, _normals, _vals = marching_cubes(mask, level=0.5)
    except ValueError:
        return None
    verts_w = apply_affine(affine, verts)
    pv_faces: list[int] = []
    for tri in faces:
        pv_faces.extend([3, int(tri[0]), int(tri[1]), int(tri[2])])
    surf = pv.PolyData(verts_w, np.array(pv_faces, dtype=np.int64))
    if surf.n_points == 0:
        return None
    return surf.smooth(n_iter=6, relaxation_factor=0.08)


def export_label_meshes(seg_path: Path, mesh_dir: Path, formats: tuple[str, ...] = ("stl", "obj")) -> list[str]:
    mesh_dir.mkdir(parents=True, exist_ok=True)
    img = nib.load(str(seg_path))
    data = np.asanyarray(img.dataobj).astype(np.int16).squeeze()
    if data.ndim != 3:
        raise ValueError("Segmentation must be 3D")
    affine = img.affine
    written: list[str] = []
    for lab in sorted(LABEL_NAMES):
        if lab == 0:
            continue
        surf = _mesh_from_label(data, affine, int(lab))
        if surf is None:
            continue
        name = LABEL_NAMES[lab]
        for fmt in formats:
            fname = f"{name}.{fmt}"
            out = mesh_dir / fname
            surf.save(str(out))
            written.append(fname)
            log.info("Wrote mesh %s", out)
    return written
