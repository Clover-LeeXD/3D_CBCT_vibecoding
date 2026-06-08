"""Instance separation, jaw grouping metadata, and basic FDI numbering heuristics."""
from __future__ import annotations

import json
import logging
from typing import Any

import nibabel as nib
import numpy as np
from scipy import ndimage

from app.constants import LABEL_NAMES, DentalSegmentatorLabels

log = logging.getLogger(__name__)


def _centroids_for_instances(labeled: np.ndarray) -> dict[int, tuple[float, float, float]]:
    """Return voxel indices as (x, y, z) assuming labeled array is ordered (z, y, x)."""
    out: dict[int, tuple[float, float, float]] = {}
    ids = [int(i) for i in np.unique(labeled) if i > 0]
    for i in ids:
        mask = labeled == i
        com = ndimage.center_of_mass(mask)
        z_idx, y_idx, x_idx = (float(com[0]), float(com[1]), float(com[2]))
        out[i] = (x_idx, y_idx, z_idx)
    return out


def _assign_fdi_basic(
    centroids_xyz: dict[int, tuple[float, float, float]],
    arch: str,
) -> dict[int, str]:
    """
    Heuristic FDI from voxel-space ordering (image coordinates).
    arch: 'upper' | 'lower'
    """
    if not centroids_xyz:
        return {}
    items = sorted(centroids_xyz.items(), key=lambda kv: kv[0])
    xs = [v[0] for _, v in items]
    med_x = float(np.median(xs))
    left = [(i, v) for i, v in items if v[0] >= med_x]
    right = [(i, v) for i, v in items if v[0] < med_x]
    left.sort(key=lambda iv: -iv[1][1])
    right.sort(key=lambda iv: -iv[1][1])
    mapping: dict[int, str] = {}
    if arch == "upper":
        q1 = list(range(11, 19))
        q2 = list(range(21, 29))
        for idx, (iid, _) in enumerate(right[:8]):
            mapping[iid] = str(q1[min(idx, len(q1) - 1)])
        for idx, (iid, _) in enumerate(left[:8]):
            mapping[iid] = str(q2[min(idx, len(q2) - 1)])
    else:
        q4 = list(range(41, 49))
        q3 = list(range(31, 39))
        for idx, (iid, _) in enumerate(right[:8]):
            mapping[iid] = str(q4[min(idx, len(q4) - 1)])
        for idx, (iid, _) in enumerate(left[:8]):
            mapping[iid] = str(q3[min(idx, len(q3) - 1)])
    for iid, _ in items:
        mapping.setdefault(iid, None)  # type: ignore[assignment]
    return {k: v for k, v in mapping.items() if v is not None}


def build_postprocess_metadata(seg_path: Path, job_id: str) -> dict[str, Any]:
    img = nib.load(str(seg_path))
    data = img.get_fdata().astype(np.int16)
    hdr = img.header
    zooms = hdr.get_zooms()[:3]
    spacing_xyz = (float(zooms[0]), float(zooms[1]), float(zooms[2]))
    upper = (data == int(DentalSegmentatorLabels.UPPER_TEETH)).astype(np.uint8)
    lower = (data == int(DentalSegmentatorLabels.LOWER_TEETH)).astype(np.uint8)
    ulab, n_up = ndimage.label(upper)
    llab, n_lo = ndimage.label(lower)
    log.info("Tooth instances: upper=%d lower=%d", n_up, n_lo)
    up_centroids = _centroids_for_instances(ulab)
    lo_centroids = _centroids_for_instances(llab)
    fdi_up = _assign_fdi_basic(up_centroids, "upper")
    fdi_lo = _assign_fdi_basic(lo_centroids, "lower")
    teeth: list[dict[str, Any]] = []
    for i in range(1, n_up + 1):
        mask = ulab == i
        teeth.append(
            {
                "instance_id": int(i),
                "semantic": "upper_teeth",
                "semantic_label": int(DentalSegmentatorLabels.UPPER_TEETH),
                "voxel_count": int(mask.sum()),
                "centroid_zyx": [float(x) for x in ndimage.center_of_mass(mask)],
                "fdi": fdi_up.get(i),
                "fdi_note": "Heuristic from image axes; verify clinically.",
            }
        )
    for i in range(1, n_lo + 1):
        mask = llab == i
        teeth.append(
            {
                "instance_id": int(100 + i),
                "semantic": "lower_teeth",
                "semantic_label": int(DentalSegmentatorLabels.LOWER_TEETH),
                "voxel_count": int(mask.sum()),
                "centroid_zyx": [float(x) for x in ndimage.center_of_mass(mask)],
                "fdi": fdi_lo.get(i),
                "fdi_note": "Heuristic from image axes; verify clinically.",
            }
        )
    meta = {
        "job_id": job_id,
        "segmentation_file": seg_path.name,
        "spacing_xyz_mm": list(spacing_xyz),
        "label_names": LABEL_NAMES,
        "jaws": {
            "maxilla_proxy": {
                "description": "Upper skull label from DentalSegmentator (includes cranial vault).",
                "nnunet_labels": [int(DentalSegmentatorLabels.UPPER_SKULL)],
            },
            "mandible": {"nnunet_labels": [int(DentalSegmentatorLabels.MANDIBLE)]},
        },
        "semantic_segmentation": {str(k): v for k, v in LABEL_NAMES.items()},
        "teeth_instances": teeth,
        "restoration_classifier": None,
        "pathology_classifier": None,
    }
    return meta


def write_instance_volume(seg_path: Path, out_path: Path) -> None:
    """Encode instances: upper 10+i, lower 200+i (disjoint from semantic 1–5)."""
    img = nib.load(str(seg_path))
    data = img.get_fdata().astype(np.int16)
    upper = (data == int(DentalSegmentatorLabels.UPPER_TEETH)).astype(np.uint8)
    lower = (data == int(DentalSegmentatorLabels.LOWER_TEETH)).astype(np.uint8)
    ulab, _ = ndimage.label(upper)
    llab, _ = ndimage.label(lower)
    out = np.zeros_like(data, dtype=np.int16)
    for lab in (1, 2, 5):
        out[data == lab] = lab
    for i in range(1, int(ulab.max()) + 1):
        out[ulab == i] = int(10 + i)
    for i in range(1, int(llab.max()) + 1):
        out[llab == i] = int(200 + i)
    nib.save(nib.Nifti1Image(out, img.affine, img.header), str(out_path))


def save_postprocess(job_dir: Path, job_id: str, seg_path: Path) -> Path:
    pp = job_dir / "postprocess"
    pp.mkdir(parents=True, exist_ok=True)
    meta = build_postprocess_metadata(seg_path, job_id)
    meta_path = pp / "metadata.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    inst_path = pp / "instances.nii.gz"
    write_instance_volume(seg_path, inst_path)
    return meta_path
