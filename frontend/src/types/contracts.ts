// Single source of truth shared with backend. All coordinates are normalized 0..1.
import { z } from "zod";

export const DataType = z.enum(["frames", "detections", "tracks", "events"]);
export type DataType = z.infer<typeof DataType>;

export const Category = z.enum(["input", "detection", "tracking", "rules", "alerts"]);
export type Category = z.infer<typeof Category>;

export const PortDef = z.object({ id: z.string(), dataType: DataType });

export const ParamDef = z.object({
  key: z.string(),
  label: z.string(),
  type: z.enum(["number", "text", "select", "multiselect", "polygon", "video"]),
  default: z.unknown().optional(),
  min: z.number().optional(),
  max: z.number().optional(),
  step: z.number().optional(),
  options: z.array(z.string()).optional(),
});

export const NodeDef = z.object({
  type: z.string(),
  label: z.string(),
  description: z.string().optional(),
  category: Category,
  inputs: z.array(PortDef),
  outputs: z.array(PortDef),
  params: z.array(ParamDef),
});
export type NodeDef = z.infer<typeof NodeDef>;
export type ParamDef = z.infer<typeof ParamDef>;

export const WorkflowGraph = z.object({
  id: z.string(),
  name: z.string(),
  version: z.number(),
  nodes: z.array(z.object({
    id: z.string(), type: z.string(),
    position: z.object({ x: z.number(), y: z.number() }),
    params: z.record(z.string(), z.unknown()),
  })),
  edges: z.array(z.object({
    id: z.string(), source: z.string(), sourceHandle: z.string(),
    target: z.string(), targetHandle: z.string(),
  })),
});
export type WorkflowGraph = z.infer<typeof WorkflowGraph>;

export const EventStatus = z.enum(["pending", "confirmed", "dismissed", "escalated"]);

export const EventRecord = z.object({
  id: z.string(), ruleId: z.string(), ruleName: z.string(), type: z.string(),
  t_start: z.number(), t_end: z.number(),
  trackId: z.number(), cls: z.string(), conf: z.number(),
  reason: z.string(), evidenceFrameUrl: z.string(), clipUrl: z.string(),
  status: EventStatus,
});
export type EventRecord = z.infer<typeof EventRecord>;

export const DetectionFrame = z.object({
  t: z.number(),
  objects: z.array(z.object({
    trackId: z.number(), cls: z.string(), conf: z.number(),
    bbox: z.tuple([z.number(), z.number(), z.number(), z.number()]), // x,y,w,h
  })),
});
export type DetectionFrame = z.infer<typeof DetectionFrame>;
