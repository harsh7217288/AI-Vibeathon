import { useCallback } from "react";
import {
  Background, Controls, MiniMap, ReactFlow, ReactFlowProvider, useReactFlow,
  type Connection, type Edge,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { defOf } from "../../api/mocks/catalog";
import { BaseNode } from "./BaseNode";
import { Palette } from "./Palette";
import { ParamPanel } from "./ParamPanel";
import { useEditor } from "./store";

const nodeTypes = { base: BaseNode };

function Canvas() {
  const s = useEditor();
  const { screenToFlowPosition } = useReactFlow();

  // A connection is valid only when output and input carry the same data type.
  const isValid = useCallback((c: Edge | Connection) => {
    const src = s.nodes.find((n) => n.id === c.source);
    const tgt = s.nodes.find((n) => n.id === c.target);
    if (!src || !tgt || c.source === c.target) return false;
    const out = defOf(src.data.type).outputs.find((p) => p.id === c.sourceHandle);
    const inp = defOf(tgt.data.type).inputs.find((p) => p.id === c.targetHandle);
    return !!out && !!inp && out.dataType === inp.dataType;
  }, [s.nodes]);

  return (
    <div className="h-full flex-1"
      onDragOver={(e) => { e.preventDefault(); e.dataTransfer.dropEffect = "move"; }}
      onDrop={(e) => {
        const type = e.dataTransfer.getData("application/nexus-node");
        if (!type) return;
        const pos = screenToFlowPosition({ x: e.clientX, y: e.clientY });
        s.addNode(type, pos.x, pos.y);
      }}>
      <ReactFlow colorMode="dark" fitView nodeTypes={nodeTypes}
        nodes={s.nodes} edges={s.edges}
        onNodesChange={s.onNodesChange} onEdgesChange={s.onEdgesChange}
        onConnect={s.onConnect} isValidConnection={isValid}
        onNodeClick={(_, n) => s.select(n.id)} onPaneClick={() => s.select(null)}>
        <Background gap={20} color="#243040" />
        <Controls />
        <MiniMap pannable zoomable nodeColor="#243040" maskColor="rgba(11,15,20,0.7)" />
      </ReactFlow>
    </div>
  );
}

export function EditorPage() {
  return (
    <ReactFlowProvider>
      <div className="flex h-full">
        <Palette />
        <Canvas />
        <ParamPanel />
      </div>
    </ReactFlowProvider>
  );
}
