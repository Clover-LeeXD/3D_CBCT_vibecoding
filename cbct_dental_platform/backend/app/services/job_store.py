import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


class JobStore:
    def __init__(self, storage_root: Path):
        self.storage_root = storage_root
        self.storage_root.mkdir(parents=True, exist_ok=True)

    def job_root(self, job_id: str) -> Path:
        return self.storage_root / "jobs" / job_id

    def meta_path(self, job_id: str) -> Path:
        return self.job_root(job_id) / "job.json"

    def read_meta(self, job_id: str) -> dict[str, Any] | None:
        p = self.meta_path(job_id)
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))

    def write_meta(self, job_id: str, data: dict[str, Any]) -> None:
        root = self.job_root(job_id)
        root.mkdir(parents=True, exist_ok=True)
        p = self.meta_path(job_id)
        prev = self.read_meta(job_id) or {}
        prev.update(data)
        p.write_text(json.dumps(prev, indent=2), encoding="utf-8")

    def segmentation_path(self, job_id: str) -> Path | None:
        out_dir = self.job_root(job_id) / "nnunet_output"
        if not out_dir.exists():
            return None
        for c in sorted(out_dir.glob("*.nii.gz")):
            return c
        return None

    def preprocessed_image_path(self, job_id: str) -> Path | None:
        p = self.job_root(job_id) / "preprocessed" / f"{job_id}_0000.nii.gz"
        if p.exists():
            return p
        p2 = self.job_root(job_id) / "preprocessed" / f"{job_id}.nii.gz"
        if p2.exists():
            return p2
        return None

    def metadata_path(self, job_id: str) -> Path | None:
        p = self.job_root(job_id) / "export" / "metadata.json"
        if p.exists():
            return p
        p2 = self.job_root(job_id) / "postprocess" / "metadata.json"
        if p2.exists():
            return p2
        return None
