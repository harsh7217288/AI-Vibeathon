// Mock of GET /api/nodes. Replace with the real fetch once the backend exposes it.
import type { NodeDef, Category } from "../../types/contracts";

export const CATALOG: NodeDef[] = [
  { type: "video_input", label: "Video Input", category: "input",
    description: "Recorded footage or demo camera",
    inputs: [], outputs: [{ id: "frames", dataType: "frames" }],
    params: [{ key: "videoId", label: "Video", type: "video", default: "demo_station" }] },
  { type: "detector", label: "Object Detection", category: "detection",
    description: "YOLO detects people, vehicles, bags",
    inputs: [{ id: "frames", dataType: "frames" }], outputs: [{ id: "detections", dataType: "detections" }],
    params: [
      { key: "conf", label: "Min confidence", type: "number", default: 0.5, min: 0.1, max: 0.95, step: 0.05 },
      { key: "classes", label: "Classes", type: "multiselect", options: ["person", "car", "bag", "bike"], default: ["person", "bag"] },
    ] },
  { type: "tracker", label: "Object Tracking", category: "tracking",
    description: "Keeps one ID per object across frames",
    inputs: [{ id: "detections", dataType: "detections" }], outputs: [{ id: "tracks", dataType: "tracks" }],
    params: [{ key: "max_age", label: "Lost-track patience (frames)", type: "number", default: 30, min: 5, max: 120, step: 5 }] },
  { type: "zone_rule", label: "Restricted Zone", category: "rules",
    description: "Flags objects staying inside a zone",
    inputs: [{ id: "tracks", dataType: "tracks" }], outputs: [{ id: "events", dataType: "events" }],
    params: [
      { key: "polygon", label: "Zone", type: "polygon" },
      { key: "min_seconds", label: "Minimum time inside (s)", type: "number", default: 3, min: 0, max: 60, step: 1 },
      { key: "classes", label: "Applies to", type: "multiselect", options: ["person", "car", "bag"], default: ["person"] },
    ] },
  { type: "unattended_rule", label: "Unattended Object", category: "rules",
    description: "Flags objects left without a person nearby",
    inputs: [{ id: "tracks", dataType: "tracks" }], outputs: [{ id: "events", dataType: "events" }],
    params: [
      { key: "min_seconds", label: "Unattended after (s)", type: "number", default: 20, min: 5, max: 300, step: 5 },
      { key: "radius", label: "Owner radius", type: "number", default: 0.15, min: 0.05, max: 0.5, step: 0.05 },
    ] },
  { type: "alert", label: "Alert for Review", category: "alerts",
    description: "Sends events to an operator. Never acts automatically",
    inputs: [{ id: "events", dataType: "events" }], outputs: [],
    params: [{ key: "severity", label: "Severity", type: "select", options: ["low", "medium", "high"], default: "medium" }] },
];

export const CATEGORY_META: Record<Category, { label: string; color: string }> = {
  input: { label: "Input", color: "#64748b" },
  detection: { label: "Detection", color: "#8b5cf6" },
  tracking: { label: "Tracking", color: "#06b6d4" },
  rules: { label: "Rules", color: "#f59e0b" },
  alerts: { label: "Alerts", color: "#ef4444" },
};

export const PORT_COLOR = { frames: "#64748b", detections: "#8b5cf6", tracks: "#06b6d4", events: "#f59e0b" } as const;

export const defOf = (type: string): NodeDef => {
  const d = CATALOG.find((n) => n.type === type);
  if (!d) throw new Error(`Unknown node type: ${type}`);
  return d;
};

export const MOCK_VIDEOS = ["demo_station", "demo_gate"];
