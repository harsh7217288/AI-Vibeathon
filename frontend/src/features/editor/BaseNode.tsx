import { Handle, Position, type NodeProps } from "@xyflow/react";
import { CATEGORY_META, PORT_COLOR, defOf } from "../../api/mocks/catalog";
import type { FlowNode } from "./store";

const STATUS: Record<string, string> = {
  idle: "border-line", running: "border-accent animate-pulse", done: "border-ok", error: "border-danger",
};

// One generic node. Everything it shows comes from the node definition.
export function BaseNode({ data, selected }: NodeProps<FlowNode>) {
  const def = defOf(data.type);
  const color = CATEGORY_META[def.category].color;
  const summary = def.params
    .filter((p) => p.type !== "polygon" && data.params[p.key] !== undefined)
    .slice(0, 3);

  return (
    <div
      className={`min-w-[210px] rounded-md border bg-raised text-sm ${STATUS[data.status]} ${
        selected ? "ring-2 ring-accent" : ""}`}
      style={{ borderLeft: `3px solid ${color}` }}
    >
      {def.inputs.map((p, i) => (
        <Handle key={p.id} id={p.id} type="target" position={Position.Left}
          style={{ background: PORT_COLOR[p.dataType], top: 24 + i * 16, width: 10, height: 10 }} />
      ))}
      <div className="px-3 py-2">
        <div className="font-medium">{def.label}</div>
        <div className="text-xs text-mute">{def.description}</div>
      </div>
      {summary.length > 0 && (
        <dl className="border-t border-line px-3 py-2 font-mono text-xs text-sub">
          {summary.map((p) => (
            <div key={p.key} className="flex justify-between gap-3">
              <dt className="text-mute">{p.key}</dt>
              <dd className="truncate">{String(data.params[p.key])}</dd>
            </div>
          ))}
        </dl>
      )}
      {def.outputs.map((p, i) => (
        <Handle key={p.id} id={p.id} type="source" position={Position.Right}
          style={{ background: PORT_COLOR[p.dataType], top: 24 + i * 16, width: 10, height: 10 }} />
      ))}
    </div>
  );
}
