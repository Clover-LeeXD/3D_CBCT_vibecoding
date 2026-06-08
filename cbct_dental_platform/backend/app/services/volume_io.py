import logging
import zipfile
from pathlib import Path

import numpy as np
import SimpleITK as sitk
from werkzeug.datastructures import FileStorage

log = logging.getLogger(__name__)


def ingest_upload(files: list[FileStorage], dest_dir: Path, allowed: set[str]) -> list[str]:
    saved: list[str] = []
    for f in files:
        if not f or not f.filename:
            continue
        name = Path(f.filename).name
        suffix = _suffix_for(name)
        if suffix not in allowed and not name.lower().endswith(".nii.gz"):
            raise ValueError(f"Unsupported file type: {name}")
        target = dest_dir / name
        f.save(str(target))
        saved.append(name)
        if zipfile.is_zipfile(target):
            with zipfile.ZipFile(target, "r") as zf:
                zf.extractall(dest_dir / "extracted")
            saved.append("(extracted zip)")
    if not saved:
        raise ValueError("No files saved")
    return saved


def _suffix_for(name: str) -> str:
    lower = name.lower()
    if lower.endswith(".nii.gz"):
        return ".nii.gz"
    return Path(name).suffix.lower()


def load_volume_to_sitk(raw_dir: Path) -> sitk.Image:
    """Load CBCT from DICOM series, NIfTI, or MetaImage under raw_dir."""
    nii = list(raw_dir.rglob("*.nii")) + list(raw_dir.rglob("*.nii.gz"))
    mha = list(raw_dir.rglob("*.mha")) + list(raw_dir.rglob("*.mhd"))
    if nii:
        path = sorted(nii, key=lambda p: len(str(p)))[0]
        log.info("Loading NIfTI: %s", path)
        return sitk.ReadImage(str(path), sitk.sitkFloat32)
    if mha:
        path = mha[0]
        log.info("Loading MetaImage: %s", path)
        return sitk.ReadImage(str(path), sitk.sitkFloat32)
    dcm = _collect_dicom_paths(raw_dir)
    if not dcm:
        raise FileNotFoundError("No DICOM, NIfTI, or MetaImage found under raw upload")
    log.info("Loading DICOM series (%d files)", len(dcm))
    reader = sitk.ImageSeriesReader()
    reader.SetFileNames(dcm)
    return reader.Execute()


def _collect_dicom_paths(raw_dir: Path) -> list[str]:
    files = [str(p) for p in raw_dir.rglob("*.dcm")] + [str(p) for p in raw_dir.rglob("*.DCM")]
    if not files:
        for p in raw_dir.rglob("*"):
            if p.is_file():
                try:
                    import pydicom

                    ds = pydicom.dcmread(str(p), stop_before_pixels=True, force=True)
                except Exception:
                    continue
                if getattr(ds, "SOPClassUID", None):
                    files.append(str(p))
    return sorted(set(files))
