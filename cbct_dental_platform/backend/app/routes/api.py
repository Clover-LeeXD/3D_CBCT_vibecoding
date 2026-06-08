import json
import logging
import shutil
import uuid
from io import BytesIO
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file

from app.services.export_bundle import build_export_bundle
from app.services.job_store import JobStore
from app.services.nnunet_inference import run_nnunet_predict
from app.services.preprocessing import preprocess_job_volume
from app.services.slice_server import render_slice_png
from app.services.volume_io import ingest_upload

log = logging.getLogger(__name__)

api_bp = Blueprint("api", __name__)


def _store() -> JobStore:
    return JobStore(Path(current_app.config["STORAGE_ROOT"]))


@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@api_bp.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files and "files" not in request.files:
        return jsonify({"error": "Missing file(s)"}), 400
    files = request.files.getlist("files") if request.files.getlist("files") else [request.files["file"]]
    job_id = str(uuid.uuid4())
    root = _store().job_root(job_id)
    raw_dir = root / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    saved = ingest_upload(files, raw_dir, current_app.config["ALLOWED_EXTENSIONS"])
    meta = {"job_id": job_id, "uploaded": saved}
    _store().write_meta(job_id, {"status": "uploaded", **meta})
    return jsonify(meta), 201


@api_bp.route("/jobs", methods=["GET"])
def list_jobs():
    store = _store()
    jobs_dir = store.storage_root / "jobs"
    jobs = []
    if jobs_dir.exists():
        for root in jobs_dir.iterdir():
            if not root.is_dir():
                continue
            meta = store.read_meta(root.name) or {"job_id": root.name, "status": "unknown"}
            mesh_dir = root / "export" / "meshes"
            jobs.append(
                {
                    "job_id": root.name,
                    "status": meta.get("status", "unknown"),
                    "uploaded": meta.get("uploaded", []),
                    "updated_at": root.stat().st_mtime,
                    "has_metadata": bool(store.metadata_path(root.name)),
                    "has_segmentation": bool(store.segmentation_path(root.name)),
                    "mesh_count": sum(1 for _ in mesh_dir.glob("*.stl")) if mesh_dir.exists() else 0,
                }
            )
    jobs.sort(key=lambda x: x.get("updated_at", 0), reverse=True)
    return jsonify({"jobs": jobs})


@api_bp.route("/jobs/<job_id>/preprocess", methods=["POST"])
def preprocess(job_id: str):
    store = _store()
    if not store.job_root(job_id).exists():
        return jsonify({"error": "Unknown job"}), 404
    try:
        out = preprocess_job_volume(job_id, store, current_app.config)
        return jsonify(out)
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 400
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@api_bp.route("/jobs/<job_id>/infer", methods=["POST"])
def infer(job_id: str):
    store = _store()
    if not store.job_root(job_id).exists():
        return jsonify({"error": "Unknown job"}), 404
    try:
        out = run_nnunet_predict(job_id, store, current_app.config)
        return jsonify(out)
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 400
    except RuntimeError as e:
        log.exception("Inference failed")
        return jsonify({"error": str(e)}), 500


@api_bp.route("/jobs/<job_id>/status", methods=["GET"])
def status(job_id: str):
    store = _store()
    meta = store.read_meta(job_id)
    if meta is None:
        return jsonify({"error": "Unknown job"}), 404
    return jsonify(meta)


@api_bp.route("/jobs/<job_id>/segmentation", methods=["GET"])
def segmentation_nii(job_id: str):
    store = _store()
    path = store.segmentation_path(job_id)
    if path is None or not path.exists():
        return jsonify({"error": "Segmentation not available"}), 404
    return send_file(path, as_attachment=True, download_name=f"{job_id}_segmentation.nii.gz")


@api_bp.route("/jobs/<job_id>/metadata", methods=["GET"])
def metadata(job_id: str):
    store = _store()
    p = store.metadata_path(job_id)
    if p is None or not p.exists():
        return jsonify({"error": "Metadata not available"}), 404
    return send_file(p, mimetype="application/json", max_age=0)


@api_bp.route("/jobs/<job_id>/export", methods=["POST"])
def export_all(job_id: str):
    store = _store()
    try:
        paths = build_export_bundle(job_id, store, current_app.config)
        store.write_meta(job_id, {"status": "exported"})
        return jsonify({"job_id": job_id, "exports": {k: str(v) for k, v in paths.items()}})
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 400


@api_bp.route("/jobs/<job_id>/pipeline", methods=["POST"])
def full_pipeline(job_id: str):
    store = _store()
    if not store.job_root(job_id).exists():
        return jsonify({"error": "Unknown job"}), 404
    out: dict = {}
    try:
        out["preprocess"] = preprocess_job_volume(job_id, store, current_app.config)
        out["infer"] = run_nnunet_predict(job_id, store, current_app.config)
        out["export"] = {k: str(v) for k, v in build_export_bundle(job_id, store, current_app.config).items()}
        store.write_meta(job_id, {"status": "exported"})
    except (FileNotFoundError, ValueError) as e:
        return jsonify({"error": str(e), "partial": out}), 400
    except RuntimeError as e:
        log.exception("Pipeline inference failed")
        return jsonify({"error": str(e), "partial": out}), 500
    return jsonify(out)


@api_bp.route("/jobs/<job_id>/meshes", methods=["GET"])
def list_meshes(job_id: str):
    store = _store()
    mdir = store.job_root(job_id) / "export" / "meshes"
    if not mdir.exists():
        return jsonify({"meshes": [], "note": "Run POST /export after inference"}), 200
    names = sorted([p.name for p in mdir.iterdir() if p.suffix.lower() in (".stl", ".obj")])
    base = f"/api/jobs/{job_id}/meshes"
    return jsonify({"meshes": [{"name": n, "url": f"{base}/{n}"} for n in names]})


@api_bp.route("/jobs/<job_id>/meshes/<name>", methods=["GET"])
def mesh_file(job_id: str, name: str):
    if ".." in name or "/" in name or "\\" in name:
        return jsonify({"error": "Invalid name"}), 400
    store = _store()
    p = store.job_root(job_id) / "export" / "meshes" / name
    if not p.exists():
        return jsonify({"error": "Mesh not found"}), 404
    suffix = p.suffix.lower()
    mimetype = "model/stl" if suffix == ".stl" else "model/obj"
    return send_file(p, mimetype=mimetype, as_attachment=True, download_name=name, max_age=0, conditional=False)


@api_bp.route("/jobs/<job_id>/slice", methods=["GET"])
def slice_png(job_id: str):
    plane = request.args.get("plane", "axial")
    index = int(request.args.get("index", "0"))
    overlay = request.args.get("overlay", "true").lower() in ("1", "true", "yes")
    try:
        buf = render_slice_png(job_id, _store(), plane, index, overlay=overlay)
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 404
    except IndexError as e:
        return jsonify({"error": str(e)}), 400
    return send_file(BytesIO(buf), mimetype="image/png", max_age=0)


@api_bp.route("/jobs/<job_id>/volume-info", methods=["GET"])
def volume_info(job_id: str):
    store = _store()
    p = store.job_root(job_id) / "preprocessed" / "volume_info.json"
    if not p.exists():
        return jsonify({"error": "Preprocess first"}), 404
    return jsonify(json.loads(p.read_text(encoding="utf-8")))


@api_bp.route("/jobs/<job_id>", methods=["DELETE"])
def delete_job(job_id: str):
    root = _store().job_root(job_id)
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    return jsonify({"deleted": job_id})
