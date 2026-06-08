import { useEffect, useState } from "react";
import { sliceUrl, volumeInfo } from "../lib/api";

const planes = [
  { id: "axial", label: "轴位", axis: 0 },
  { id: "coronal", label: "冠状位", axis: 1 },
  { id: "sagittal", label: "矢状位", axis: 2 },
];

export default function SliceViewer({ jobId }) {
  const [shape, setShape] = useState(null);
  const [plane, setPlane] = useState("axial");
  const [index, setIndex] = useState(0);
  const [renderIndex, setRenderIndex] = useState(0);
  const [overlay, setOverlay] = useState(true);
  const [imageError, setImageError] = useState("");

  useEffect(() => {
    if (!jobId) {
      setShape(null);
      return;
    }
    volumeInfo(jobId)
      .then((info) => {
        setShape(info.shape_zyx);
        const mid = Math.floor((info.shape_zyx?.[0] ?? 0) / 2);
        setIndex(mid);
        setRenderIndex(mid);
      })
      .catch(() => setShape(null));
  }, [jobId]);

  useEffect(() => {
    if (!shape) return;
    const p = planes.find((x) => x.id === plane);
    const max = shape[p.axis] - 1;
    setIndex((i) => Math.min(Math.max(i, 0), Math.max(max, 0)));
  }, [plane, shape]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setRenderIndex(index);
      setImageError("");
    }, 160);
    return () => window.clearTimeout(timer);
  }, [index]);

  const maxIdx = shape ? Math.max(shape[planes.find((x) => x.id === plane).axis] - 1, 0) : 0;
  const safeRenderIndex = Math.min(renderIndex, maxIdx);
  const src = jobId && shape ? `${sliceUrl(jobId, plane, safeRenderIndex, overlay)}&t=${jobId}-${plane}-${safeRenderIndex}-${overlay}` : "";

  if (!jobId) {
    return <div className="flex h-full items-center justify-center text-sm text-slate-400">请先上传或加载一个任务</div>;
  }

  if (!shape) {
    return <div className="flex h-full items-center justify-center text-sm text-slate-400">该任务还没有预处理切片</div>;
  }

  return (
    <div className="grid h-full grid-rows-[auto_auto_1fr] gap-3 p-3">
      <div className="flex items-center gap-2">
        {planes.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => setPlane(p.id)}
            className={`rounded-md px-3 py-1.5 text-sm font-medium ${
              plane === p.id ? "bg-blue-600 text-white" : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            {p.label}
          </button>
        ))}
        <label className="ml-auto flex cursor-pointer items-center gap-2 text-sm text-slate-600">
          <input type="checkbox" checked={overlay} onChange={(e) => setOverlay(e.target.checked)} />
          分割叠加
        </label>
      </div>

      <div className="grid grid-cols-[1fr_auto] items-center gap-3">
        <input
          type="range"
          min={0}
          max={maxIdx}
          value={Math.min(index, maxIdx)}
          onChange={(e) => setIndex(Number(e.target.value))}
          className="w-full accent-blue-600"
        />
        <span className="w-24 text-right text-xs text-slate-500">
          {Math.min(index, maxIdx) + 1} / {maxIdx + 1}
        </span>
      </div>

      <div className="relative min-h-0 overflow-hidden rounded-md bg-black [container-type:size]">
        {imageError ? (
          <div className="flex h-full items-center justify-center bg-white text-sm text-red-600">{imageError}</div>
        ) : (
          <img
            key={src}
            src={src}
            alt={`${plane} 切片`}
            className="absolute left-1/2 top-1/2 max-h-[100cqw] max-w-[100cqh] -translate-x-1/2 -translate-y-1/2 -rotate-90 object-contain"
            onError={() => setImageError("切片加载失败，请稍后重试")}
          />
        )}
      </div>
    </div>
  );
}
