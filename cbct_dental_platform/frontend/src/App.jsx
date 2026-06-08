import { useCallback, useEffect, useMemo, useState } from "react";
import {
  exportBundle,
  fetchMetadata,
  infer,
  jobStatus,
  listJobs,
  listMeshes,
  preprocess,
  runPipeline,
} from "./lib/api";
import MeshScene3D from "./components/MeshScene3D.jsx";
import SliceViewer from "./components/SliceViewer.jsx";
import ToothTable from "./components/ToothTable.jsx";
import UploadPanel from "./components/UploadPanel.jsx";

const STATUS_LABELS = {
  uploaded: "已上传",
  preprocessed: "已预处理",
  inferred: "已分割",
  exported: "已导出",
  unknown: "未知",
};

function formatTime(seconds) {
  if (!seconds) return "";
  return new Date(seconds * 1000).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function shortId(id) {
  return id ? `${id.slice(0, 8)}...${id.slice(-4)}` : "未选择";
}

function Panel({ title, action, children, className = "" }) {
  return (
    <section className={`min-h-0 rounded-lg border border-slate-200 bg-white shadow-sm ${className}`}>
      <div className="flex h-11 items-center justify-between border-b border-slate-200 px-4">
        <h2 className="text-sm font-semibold text-slate-800">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export default function App() {
  const [jobId, setJobId] = useState("");
  const [log, setLog] = useState("");
  const [meta, setMeta] = useState(null);
  const [meshNames, setMeshNames] = useState([]);
  const [status, setStatus] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [jobsError, setJobsError] = useState("");

  const refreshJobs = useCallback(async () => {
    try {
      const res = await listJobs();
      setJobs(res.jobs ?? []);
      setJobsError("");
    } catch (e) {
      setJobsError(e.message || String(e));
    }
  }, []);

  const refresh = useCallback(async () => {
    if (!jobId) return;
    try {
      setStatus(await jobStatus(jobId));
    } catch {
      setStatus(null);
    }
  }, [jobId]);

  const loadMetaMeshes = useCallback(async () => {
    if (!jobId) return;
    try {
      setMeta(await fetchMetadata(jobId));
    } catch {
      setMeta(null);
    }
    try {
      const { meshes } = await listMeshes(jobId);
      setMeshNames(meshes?.map((x) => x.name).filter((n) => n.endsWith(".stl")) ?? []);
    } catch {
      setMeshNames([]);
    }
  }, [jobId]);

  useEffect(() => {
    refreshJobs();
  }, [refreshJobs]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    loadMetaMeshes();
  }, [loadMetaMeshes, status?.status]);

  const runStep = async (fn, label) => {
    if (!jobId) return;
    setLog(`${label}中...`);
    try {
      await fn(jobId);
      setLog(`${label}完成`);
      await refresh();
      await loadMetaMeshes();
      await refreshJobs();
    } catch (e) {
      setLog(`${label}失败：${e.message || e}`);
    }
  };

  const currentStatus = useMemo(() => STATUS_LABELS[status?.status] ?? status?.status ?? "未选择", [status]);
  const volume = status?.volume_info;

  return (
    <div className="h-screen overflow-hidden bg-slate-100 text-slate-900">
      <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-5">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-md bg-blue-600 text-sm font-bold text-white">
            CB
          </div>
          <div>
            <h1 className="text-base font-semibold leading-5 text-slate-950">CBCT 牙科分割工作台</h1>
            <p className="text-xs text-slate-500">DentalSegmentator nnU-Net · 切片、牙位与三维模型复核</p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="rounded-md border border-slate-200 bg-slate-50 px-3 py-1.5 font-mono text-slate-700">
            {shortId(jobId)}
          </span>
          <span className="rounded-md bg-blue-50 px-3 py-1.5 font-medium text-blue-700">{currentStatus}</span>
        </div>
      </header>

      <main className="grid h-[calc(100vh-56px)] grid-cols-[300px_minmax(360px,1fr)_minmax(360px,1fr)_320px] gap-3 p-3">
        <aside className="grid min-h-0 grid-rows-[auto_minmax(0,1fr)_auto] gap-3">
          <Panel title="上传数据">
            <div className="p-3">
              <UploadPanel
                onJob={async (id) => {
                  setJobId(id);
                  setLog(`上传完成：${id}`);
                  await refreshJobs();
                }}
              />
            </div>
          </Panel>

          <Panel
            title="历史结果"
            action={
              <button type="button" onClick={refreshJobs} className="text-xs font-medium text-blue-600 hover:text-blue-700">
                刷新
              </button>
            }
          >
            <div className="h-full overflow-auto p-2">
              {jobs.length ? (
                <div className="space-y-2">
                  {jobs.map((job) => (
                    <button
                      key={job.job_id}
                      type="button"
                      onClick={() => {
                        setJobId(job.job_id);
                        setLog(`已加载历史任务：${job.job_id}`);
                      }}
                      className={`w-full rounded-md border px-3 py-2 text-left transition ${
                        job.job_id === jobId
                          ? "border-blue-300 bg-blue-50"
                          : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs text-slate-800">{shortId(job.job_id)}</span>
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                          {STATUS_LABELS[job.status] ?? job.status}
                        </span>
                      </div>
                      <div className="mt-1 truncate text-xs text-slate-500">{job.uploaded?.join(", ") || "无文件名"}</div>
                      <div className="mt-1 flex justify-between text-[11px] text-slate-400">
                        <span>{job.mesh_count ?? 0} 个模型</span>
                        <span>{formatTime(job.updated_at)}</span>
                      </div>
                    </button>
                  ))}
                </div>
              ) : (
                <p className="p-3 text-sm text-slate-500">{jobsError || "暂无历史任务"}</p>
              )}
            </div>
          </Panel>

          <Panel title="处理流程">
            <div className="space-y-2 p-3">
              <button className="w-full rounded-md border border-slate-200 px-3 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-40" disabled={!jobId} onClick={() => runStep(preprocess, "预处理")}>
                预处理
              </button>
              <button className="w-full rounded-md border border-slate-200 px-3 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-40" disabled={!jobId} onClick={() => runStep(infer, "AI 分割")}>
                AI 分割
              </button>
              <button className="w-full rounded-md border border-slate-200 px-3 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-40" disabled={!jobId} onClick={() => runStep(exportBundle, "导出结果")}>
                导出结果
              </button>
              <button className="w-full rounded-md bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40" disabled={!jobId} onClick={() => runStep(runPipeline, "完整流程")}>
                一键运行
              </button>
              {log && <p className="rounded-md bg-slate-50 p-2 text-xs text-slate-600">{log}</p>}
            </div>
          </Panel>
        </aside>

        <Panel title="切片查看" className="min-h-0">
          <SliceViewer jobId={jobId} />
        </Panel>

        <Panel title="三维模型" className="min-h-0">
          <MeshScene3D jobId={jobId} meshNames={meshNames} />
        </Panel>

        <Panel title="病例概览" className="min-h-0">
          <div className="grid h-full grid-rows-[auto_minmax(0,1fr)_auto] gap-2 p-3">
            <div className="divide-y divide-slate-100 rounded-md border border-slate-200">
              {[
                ["体素尺寸", volume?.shape_zyx ? volume.shape_zyx.join(" × ") : "-"],
                ["体素间距", volume?.spacing_xyz ? `${volume.spacing_xyz.map((x) => Number(x).toFixed(2)).join(" / ")} mm` : "-"],
                ["牙位实例", meta?.teeth_instances?.length ?? 0],
                ["三维结构", meshNames.length],
                ["推理设备", status?.inference_device ?? "-"],
              ].map(([label, value]) => (
                <div key={label} className="grid grid-cols-[76px_1fr] gap-2 px-3 py-2 text-sm">
                  <span className="text-xs text-slate-500">{label}</span>
                  <span className="truncate text-right font-medium text-slate-800">{value}</span>
                </div>
              ))}
            </div>

            <div className="grid min-h-0 grid-rows-[auto_1fr]">
              <h3 className="mb-2 text-xs font-semibold text-slate-500">牙位标签</h3>
              <ToothTable teeth={meta?.teeth_instances} />
            </div>

            <div className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-500">
              分类器仍为占位模块，结果请以分割和人工复核为准。
            </div>
          </div>
        </Panel>
      </main>
    </div>
  );
}
