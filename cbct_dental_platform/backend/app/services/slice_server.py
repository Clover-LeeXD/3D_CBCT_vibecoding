"""PNG slice rendering for orthogonal viewers."""
from __future__ import annotations

import io
import logging
from functools import lru_cache
from pathlib import Path

import nibabel as nib
import numpy as np
from PIL import Image

from app.services.job_store import JobStore

log = logging.getLogger(__name__)

LABEL_COLORS = np.array(
    [
        [0, 0, 0, 0],
        [180, 180, 180, 120],
        [210, 180, 140, 140],
        [255, 255, 255, 160],
        [255, 250, 205, 160],
        [255, 80, 80, 180],
    ],
    dtype=np.uint8,
)


@lru_cache(maxsize=2)
def _load_vol_seg_cached(
    pre_path: str,
    pre_mtime: float,
    seg_path: str,
    seg_mtime: float,
) -> tuple[np.ndarray, np.ndarray | None]:
    _ = (pre_mtime, seg_mtime)
    vimg = nib.load(pre_path)
    vol = np.asanyarray(vimg.dataobj).astype(np.float32).squeeze()
    if seg_path:
        simg = nib.load(seg_path)
        seg = np.asanyarray(simg.dataobj).astype(np.uint8).squeeze()
        if seg.shape != vol.shape:
            log.warning("Seg shape %s != vol %s; overlay disabled for mismatch", seg.shape, vol.shape)
            return vol, None
        return vol, seg
    return vol, None


def _load_vol_seg(job_id: str, store: JobStore) -> tuple[np.ndarray, np.ndarray | None]:
    pre = store.preprocessed_image_path(job_id)
    if pre is None:
        raise FileNotFoundError("Missing preprocessed volume")
    seg = store.segmentation_path(job_id)
    seg_path = str(seg) if seg and seg.exists() else ""
    seg_mtime = Path(seg_path).stat().st_mtime if seg_path else 0.0
    return _load_vol_seg_cached(str(pre), pre.stat().st_mtime, seg_path, seg_mtime)


def render_slice_png(
    job_id: str,
    store: JobStore,
    plane: str,
    index: int,
    *,
    overlay: bool = True,
) -> bytes:
    vol, seg = _load_vol_seg(job_id, store)
    plane_l = plane.lower()
    if plane_l == "axial":
        if index < 0 or index >= vol.shape[0]:
            raise IndexError("axial index out of range")
        sl = vol[index, :, :]
        seg_sl = seg[index, :, :] if seg is not None and overlay else None
    elif plane_l == "coronal":
        if index < 0 or index >= vol.shape[1]:
            raise IndexError("coronal index out of range")
        sl = vol[:, index, :]
        seg_sl = seg[:, index, :] if seg is not None and overlay else None
    elif plane_l == "sagittal":
        if index < 0 or index >= vol.shape[2]:
            raise IndexError("sagittal index out of range")
        sl = vol[:, :, index]
        seg_sl = seg[:, :, index] if seg is not None and overlay else None
    else:
        raise ValueError("Invalid plane")
    lo, hi = np.percentile(sl, (1, 99))
    g = np.clip((sl - lo) / (hi - lo + 1e-6), 0, 1)
    rgb = (np.stack([g, g, g], axis=-1) * 255).astype(np.uint8)
    if seg_sl is not None:
        for lab in range(1, LABEL_COLORS.shape[0]):
            m = seg_sl == lab
            if not m.any():
                continue
            c = LABEL_COLORS[lab]
            alpha = c[3] / 255.0
            for ch in range(3):
                rgb[..., ch][m] = (alpha * c[ch] + (1 - alpha) * rgb[..., ch][m]).astype(np.uint8)
    img = Image.fromarray(rgb, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
