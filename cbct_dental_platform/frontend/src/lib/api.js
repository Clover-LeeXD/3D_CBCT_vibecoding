const API = "/api";

export async function health() {
  const r = await fetch(`${API}/health`);
  return r.json();
}

export async function uploadFiles(files) {
  const fd = new FormData();
  for (const f of files) fd.append("files", f);
  const r = await fetch(`${API}/upload`, { method: "POST", body: fd });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function listJobs() {
  const r = await fetch(`${API}/jobs`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function preprocess(jobId) {
  const r = await fetch(`${API}/jobs/${jobId}/preprocess`, { method: "POST" });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function infer(jobId) {
  const r = await fetch(`${API}/jobs/${jobId}/infer`, { method: "POST" });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function runPipeline(jobId) {
  const r = await fetch(`${API}/jobs/${jobId}/pipeline`, { method: "POST" });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function exportBundle(jobId) {
  const r = await fetch(`${API}/jobs/${jobId}/export`, { method: "POST" });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function volumeInfo(jobId) {
  const r = await fetch(`${API}/jobs/${jobId}/volume-info`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function jobStatus(jobId) {
  const r = await fetch(`${API}/jobs/${jobId}/status`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function listMeshes(jobId) {
  const r = await fetch(`${API}/jobs/${jobId}/meshes`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function fetchMetadata(jobId) {
  const r = await fetch(`${API}/jobs/${jobId}/metadata`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export function sliceUrl(jobId, plane, index, overlay = true) {
  const o = overlay ? "true" : "false";
  return `${API}/jobs/${jobId}/slice?plane=${plane}&index=${index}&overlay=${o}`;
}

export function meshUrl(jobId, name) {
  return `${API}/jobs/${jobId}/meshes/${encodeURIComponent(name)}`;
}
