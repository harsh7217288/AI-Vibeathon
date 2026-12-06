
import type { Detection } from "./video.types";

interface Props {
  detections: Detection[];
}

export default function DetectionOverlay({ detections }: Props) {
  const colors: Record<string, string> = {
    Person: "#22c55e",
    Vehicle: "#38bdf8",
    Bicycle: "#f59e0b",
  };

  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none">
      {detections.map((detection) => {
        const color = colors[detection.category];

        return (
          <div
            key={detection.id}
            className="absolute transition-all duration-200"
            style={{
              left: `${detection.x}%`,
              top: `${detection.y}%`,
              width: `${detection.width}%`,
              height: `${detection.height}%`,
              border: `2px solid ${color}`,
              boxShadow: `0 0 12px ${color}55`,
            }}
          >
            <div
              className="absolute -top-6 left-0 whitespace-nowrap rounded-sm px-2 py-1 text-[10px] font-bold"
              style={{
                background: color,
                color: "#07111d",
              }}
            >
              {detection.category.toUpperCase()} · {detection.confidence}%
            </div>

            <div
              className="absolute -bottom-5 left-0 px-1 text-[9px] font-mono"
              style={{
                background: "#07111ddd",
                color,
              }}
            >
              ID: {detection.trackingId}
            </div>
          </div>
        );
      })}
    </div>
  );
}
