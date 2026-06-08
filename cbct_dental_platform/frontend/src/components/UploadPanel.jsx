import { useRef, useState } from "react";
import { uploadFiles } from "../lib/api";

export default function UploadPanel({ onJob }) {
  const inputRef = useRef(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const onFiles = async (files) => {
    if (!files?.length) return;
    setBusy(true);
    setErr("");
    try {
      const res = await uploadFiles(files);
      await onJob(res.job_id);
    } catch (e) {
      setErr(e.message || String(e));
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  return (
    <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-4 text-center">
      <input
        ref={inputRef}
        type="file"
        multiple
        className="hidden"
        accept=".dcm,.zip,.nii,.gz,.nii.gz,.mha,.mhd"
        onChange={(e) => onFiles(e.target.files)}
      />
      <p className="text-xs leading-5 text-slate-500">支持 DICOM、多文件、.zip、.nii.gz、.mha / .mhd</p>
      <button
        type="button"
        disabled={busy}
        onClick={() => inputRef.current?.click()}
        className="mt-3 w-full rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {busy ? "上传中..." : "选择 CBCT 文件"}
      </button>
      {err && <p className="mt-2 text-xs text-red-600">上传失败：{err}</p>}
    </div>
  );
}
