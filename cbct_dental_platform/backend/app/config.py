import os
from pathlib import Path


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024 * 1024  # 2 GB
    BASE_DIR = Path(__file__).resolve().parent.parent
    STORAGE_ROOT = os.environ.get("STORAGE_ROOT", str(BASE_DIR / "storage"))
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", str(Path(STORAGE_ROOT) / "uploads"))
    # Zenodo DentalSegmentator nnU-Net v2 weights live under this tree by default
    # Default: sibling of `cbct_dental_platform` (workspace root) / Dataset112_...
    _workspace_root = BASE_DIR.parent.parent
    NNUNET_RESULTS_FOLDER = os.environ.get(
        "NNUNET_RESULTS_FOLDER",
        str(_workspace_root / "Dataset112_DentalSegmentator_v100"),
    )
    NNUNET_DATASET_ID = os.environ.get("NNUNET_DATASET_ID", "Dataset112_DentalSegmentator_v100")
    NNUNET_CONFIGURATION = os.environ.get("NNUNET_CONFIGURATION", "3d_fullres")
    NNUNET_FOLDS = os.environ.get("NNUNET_FOLDS", "0")  # comma-separated, e.g. "0,1,2,3,4"
    ALLOWED_EXTENSIONS = {".dcm", ".zip", ".nii", ".gz", ".nii.gz", ".mha", ".mhd"}
