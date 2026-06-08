import json
import logging
from pathlib import Path

import SimpleITK as sitk
import nibabel as nib
import numpy as np

from app.services.job_store import JobStore
from app.services.volume_io import load_volume_to_sitk

log = logging.getLogger(__name__)


def preprocess_job_volume(job_id: str, store: JobStore, config: dict) -> dict:
    from monai.transforms import ScaleIntensityRange

    raw_dir = store.job_root(job_id) / "raw"
    extracted = raw_dir / "extracted"
    search_dir = extracted if extracted.exists() else raw_dir
    image = load_volume_to_sitk(search_dir)
    arr = sitk.GetArrayFromImage(image).astype(np.float32)
    lo, hi = float(np.percentile(arr, 0.5)), float(np.percentile(arr, 99.5))
    scaler = ScaleIntensityRange(a_min=lo, a_max=hi, b_min=0.0, b_max=1.0, clip=True)
    scaled = scaler(arr)
    scaled = (scaled * 1000.0 - 500.0).astype(np.float32)
    out_img = sitk.GetImageFromArray(scaled)
    out_img.SetOrigin(image.GetOrigin())
    out_img.SetSpacing(image.GetSpacing())
    out_img.SetDirection(image.GetDirection())
    pre_dir = store.job_root(job_id) / "preprocessed"
    pre_dir.mkdir(parents=True, exist_ok=True)
    out_path = pre_dir / f"{job_id}_0000.nii.gz"
    sitk.WriteImage(out_img, str(out_path))
    _ = nib.load(str(out_path)).shape
    info = {
        "job_id": job_id,
        "shape_zyx": list(scaled.shape),
        "spacing_xyz": list(image.GetSpacing()),
        "preprocessed_path": str(out_path),
    }
    (pre_dir / "volume_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    store.write_meta(
        job_id,
        {
            "status": "preprocessed",
            "preprocessed_image": str(out_path),
            "volume_info": info,
        },
    )
    log.info("Preprocessed job %s -> %s", job_id, out_path)
    return info
