
export type DetectionCategory = "Person" | "Vehicle" | "Bicycle";

export interface VideoAsset {
  id: string;
  name: string;
  file: File;
  url: string;
  size: number;
  format: string;
  duration: number;
  createdAt: number;
}

export interface Detection {
  id: string;
  timestamp: number;
  category: DetectionCategory;
  label: string;
  confidence: number;
  trackingId: string;
  x: number;
  y: number;
  width: number;
  height: number;
}
