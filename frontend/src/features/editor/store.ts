import { create } from "zustand";
import {
  addEdge, applyEdgeChanges, applyNodeChanges,
  type Connection, type Edge, type EdgeChange, type Node, type NodeChange,
} from "@xyflow/react";
import { defOf } from "../../api/mocks/catalog";

export type NodeData = {
  type: string;
  params: Record<string, unknown>;
  status: "idle" | "running" | "done" | "error";
};
export type FlowNode = Node<NodeData>;

const defaultParams = (type: string) =>
  Object.fromEntries(defOf(type).params.filter((p) => p.default !== undefined).map((p) => [p.key, p.default]));

const mk = (id: string, type: string, x: number, y: number): FlowNode => ({
  id, type: "base", position: { x, y }, data: { type, params: defaultParams(type), status: "idle" },
});

const TEMPLATE_NODES = [
  mk("n1", "video_input", 0, 120), mk("n2", "detector", 280, 120), mk("n3", "tracker", 560, 120),
  mk("n4", "zone_rule", 840, 120), mk("n5", "alert", 1120, 120),
];
const e = (id: string, s: string, sh: string, t: string, th: string): Edge => ({
  id, source: s, sourceHandle: sh, target: t, targetHandle: th,
});
const TEMPLATE_EDGES = [
  e("e1", "n1", "frames", "n2", "frames"), e("e2", "n2", "detections", "n3", "detections"),
  e("e3", "n3", "tracks", "n4", "tracks"), e("e4", "n4", "events", "n5", "events"),
];

type EditorState = {
  nodes: FlowNode[]; edges: Edge[]; selectedId: string | null;
  onNodesChange: (c: NodeChange<FlowNode>[]) => void;
  onEdgesChange: (c: EdgeChange[]) => void;
  onConnect: (c: Connection) => void;
  select: (id: string | null) => void;
  addNode: (type: string, x: number, y: number) => void;
  setParam: (id: string, key: string, value: unknown) => void;
  clear: () => void;
};

let counter = 100;

export const useEditor = create<EditorState>((set, get) => ({
  nodes: TEMPLATE_NODES, edges: TEMPLATE_EDGES, selectedId: null,
  onNodesChange: (c) => set({ nodes: applyNodeChanges(c, get().nodes) }),
  onEdgesChange: (c) => set({ edges: applyEdgeChanges(c, get().edges) }),
  onConnect: (c) => set({ edges: addEdge(c, get().edges) }),
  select: (id) => set({ selectedId: id }),
  addNode: (type, x, y) => set({ nodes: [...get().nodes, mk(`n${++counter}`, type, x, y)] }),
  setParam: (id, key, value) =>
    set({
      nodes: get().nodes.map((n) =>
        n.id === id ? { ...n, data: { ...n.data, params: { ...n.data.params, [key]: value } } } : n),
    }),
  clear: () => set({ nodes: [], edges: [], selectedId: null }),
}));
