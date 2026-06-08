const SEMANTIC_LABELS = {
  upper_teeth: "上牙",
  lower_teeth: "下牙",
};

export default function ToothTable({ teeth }) {
  if (!teeth?.length) {
    return <div className="rounded-md border border-slate-200 p-3 text-sm text-slate-400">导出结果后显示 FDI 牙位标签</div>;
  }

  return (
    <div className="h-full overflow-auto rounded-md border border-slate-200">
      <table className="w-full text-left text-sm">
        <thead className="sticky top-0 bg-slate-50 text-xs text-slate-500">
          <tr>
            <th className="px-3 py-2 font-medium">FDI</th>
            <th className="px-3 py-2 font-medium">牙弓</th>
            <th className="px-3 py-2 text-right font-medium">体素数</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {teeth.map((t) => (
            <tr key={t.instance_id}>
              <td className="px-3 py-2 font-mono font-semibold text-blue-700">{t.fdi ?? "-"}</td>
              <td className="px-3 py-2 text-slate-700">{SEMANTIC_LABELS[t.semantic] ?? t.semantic}</td>
              <td className="px-3 py-2 text-right text-slate-500">{Number(t.voxel_count).toLocaleString("zh-CN")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
