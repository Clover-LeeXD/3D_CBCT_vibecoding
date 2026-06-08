import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

from app.services.job_store import JobStore

log = logging.getLogger(__name__)


def _cuda_available() -> bool:
    try:
        import torch

        return bool(torch.cuda.is_available())
    except Exception:
        return False


def _predict_executable() -> list[str]:
    import shutil
    from pathlib import Path

    for name in ("nnUNetv2_predict", "nnUNetv2_predict.exe"):
        p = shutil.which(name)
        if p:
            return [p]
    wrapper = Path(__file__).resolve().parent / "nnunet_predict_wrapper.py"
    return [sys.executable, str(wrapper)]


def run_nnunet_predict(job_id: str, store: JobStore, config: dict) -> dict:
    img_path = store.preprocessed_image_path(job_id)
    if img_path is None:
        raise FileNotFoundError("Preprocessed volume missing; run preprocess first")
    results_root = Path(config["NNUNET_RESULTS_FOLDER"]).resolve()
    dataset_id = config["NNUNET_DATASET_ID"]
    configuration = config["NNUNET_CONFIGURATION"]
    folds = [f.strip() for f in str(config["NNUNET_FOLDS"]).split(",") if f.strip()]
    trainer_dir = results_root / dataset_id
    if not trainer_dir.exists():
        raise FileNotFoundError(
            f"nnU-Net results not found under {results_root}. "
            "Download Dataset112_DentalSegmentator_v100 from Zenodo (https://zenodo.org/records/10829675) "
            "and point NNUNET_RESULTS_FOLDER at the folder that contains the Dataset112_DentalSegmentator_v100 subfolder."
        )
    fold_dir = trainer_dir / f"nnUNetTrainer__nnUNetPlans__{configuration}"
    if not fold_dir.exists():
        raise FileNotFoundError(f"Expected trainer folder missing: {fold_dir}")
    has_ckpt = any(fold_dir.glob("fold_*/*.pth")) or any(fold_dir.rglob("checkpoint_final.pth"))
    if not has_ckpt:
        raise FileNotFoundError(
            f"No checkpoint (*.pth) under {fold_dir}. "
            "Extract Zenodo weights so fold_*/checkpoint_final.pth exists."
        )
    job_dir = store.job_root(job_id)
    in_dir = job_dir / "nnunet_in"
    out_dir = job_dir / "nnunet_output"
    shutil.rmtree(in_dir, ignore_errors=True)
    shutil.rmtree(out_dir, ignore_errors=True)
    in_dir.mkdir(parents=True)
    out_dir.mkdir(parents=True)
    link_name = in_dir / f"{job_id}_0000.nii.gz"
    if link_name.exists() or link_name.is_symlink():
        link_name.unlink()
    try:
        link_name.symlink_to(img_path.resolve())
    except OSError:
        shutil.copy2(img_path, link_name)
    env = os.environ.copy()
    env["nnUNet_results"] = str(results_root)
    env["NNUNET_RESULTS_FOLDER"] = str(results_root)
    device = "cuda" if _cuda_available() else "cpu"
    base = _predict_executable()
    if not folds:
        folds = ["0"]
    fold_args = [str(int(f)) if f.isdigit() else f for f in folds]
    cmd = (
        base
        + [
            "-i",
            str(in_dir),
            "-o",
            str(out_dir),
            "-d",
            str(dataset_id),
            "-c",
            str(configuration),
            "-device",
            device,
            "-npp",
            "1",
            "-nps",
            "1",
            "--disable_tta",
            "-f",
            *fold_args,
        ]
    )
    log.info("Running nnU-Net: %s", " ".join(cmd))
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        log.error("nnU-Net stderr: %s", proc.stderr)
        raise RuntimeError(proc.stderr or proc.stdout or "nnU-Net failed")
    seg = store.segmentation_path(job_id)
    store.write_meta(
        job_id,
        {
            "status": "inferred",
            "nnunet_output_dir": str(out_dir),
            "segmentation_path": str(seg) if seg else None,
            "inference_device": device,
        },
    )
    return {"segmentation_path": str(seg) if seg else None, "stdout_tail": (proc.stdout or "")[-2000:]}
