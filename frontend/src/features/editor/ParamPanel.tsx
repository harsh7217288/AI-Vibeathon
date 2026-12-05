import { defOf, MOCK_VIDEOS } from "../../api/mocks/catalog";
import type { ParamDef } from "../../types/contracts";
import { useEditor } from "./store";

const field = "w-full rounded border border-line bg-bg px-2 py-1 font-mono text-sm focus:border-accent focus:outline-none";

function Param({ p, value, onChange }: { p: ParamDef; value: unknown; onChange: (v: unknown) => void }) {
  switch (p.type) {
    case "number":
      return (
        <div>
          <input type="range" className="w-full accent-accent" min={p.min} max={p.max} step={p.step ?? 1}
            value={Number(value ?? p.min ?? 0)} onChange={(e) => onChange(Number(e.target.value))} />
          <div className="text-right font-mono text-xs text-sub">{String(value)}</div>
        </div>
      );
    case "select":
    case "video": {
      const opts = p.type === "video" ? MOCK_VIDEOS : p.options ?? [];
      return (
        <select className={field} value={String(value ?? "")} onChange={(e) => onChange(e.target.value)}>
          {opts.map((o) => <option key={o}>{o}</option>)}
        </select>
      );
    }
    case "multiselect": {
      const cur = (value as string[]) ?? [];
      return (
        <div className="flex flex-wrap gap-1">
          {(p.options ?? []).map((o) => {
            const on = cur.includes(o);
            return (
              <button key={o} type="button"
                onClick={() => onChange(on ? cur.filter((x) => x !== o) : [...cur, o])}
                className={`rounded border px-2 py-0.5 text-xs ${on ? "border-accent bg-accent/15 text-fg" : "border-line text-sub"}`}>
                {o}
              </button>
            );
          })}
        </div>
      );
    }
    case "polygon":
      return <div className="rounded border border-dashed border-line p-2 text-xs text-mute">Zone drawing tool goes here. Draw on a video frame.</div>;
    default:
      return <input className={field} value={String(value ?? "")} onChange={(e) => onChange(e.target.value)} />;
  }
}

export function ParamPanel() {
  const { nodes, selectedId, setParam } = useEditor();
  const node = nodes.find((n) => n.id === selectedId);
  return (
    <aside className="w-72 shrink-0 overflow-y-auto border-l border-line bg-surface p-4">
      {!node ? (
        <p className="text-sm text-mute">Select a node to edit its settings.</p>
      ) : (
        <>
          <h2 className="font-semibold">{defOf(node.data.type).label}</h2>
          <p className="mb-4 text-xs text-mute">{defOf(node.data.type).description}</p>
          <div className="space-y-4">
            {defOf(node.data.type).params.map((p) => (
              <label key={p.key} className="block">
                <span className="mb-1 block text-xs text-sub">{p.label}</span>
                <Param p={p} value={node.data.params[p.key]} onChange={(v) => setParam(node.id, p.key, v)} />
              </label>
            ))}
          </div>
        </>
      )}
    </aside>
  );
}
