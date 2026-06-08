import json
import shutil
from pathlib import Path

from app.services.job_store import JobStore
from app.services.mesh_export import export_label_meshes
from app.services.placeholders.pathology_classifier import pathology_stub
from app.services.placeholders.restoration_classifier import restoration_stub
from app.services.postprocessing import save_postprocess


def build_export_bundle(job_id: str, store: JobStore, _config: dict) -> dict[str, Path]:
    seg = store.segmentation_path(job_id)
    if seg is None:
        raise FileNotFoundError("No segmentation; run inference first")
    job_dir = store.job_root(job_id)
    exp = job_dir / "export"
    meshes = exp / "meshes"
    exp.mkdir(parents=True, exist_ok=True)
    shutil.copy2(seg, exp / "segmentation.nii.gz")
    save_postprocess(job_dir, job_id, seg)
    export_label_meshes(seg, meshes)
    pp_meta = json.loads((job_dir / "postprocess" / "metadata.json").read_text(encoding="utf-8"))
    pp_meta["classifiers"] = {
        "restoration": restoration_stub(),
        "pathology": pathology_stub(),
    }
    meta_path = exp / "metadata.json"
    meta_path.write_text(json.dumps(pp_meta, indent=2), encoding="utf-8")
    inst_src = job_dir / "postprocess" / "instances.nii.gz"
    inst_dst = exp / "instances.nii.gz"
    if inst_src.exists():
        shutil.copy2(inst_src, inst_dst)
    return {
        "segmentation_nii": exp / "segmentation.nii.gz",
        "instances_nii": inst_dst if inst_dst.exists() else inst_src,
        "metadata_json": meta_path,
        "meshes_dir": meshes,
    }
