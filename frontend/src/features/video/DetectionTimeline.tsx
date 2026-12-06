
import type { Detection } from "./video.types";

interface Props {
  detections: Detection[];
  duration: number;
  currentTime: number;
  onSeek: (time: number) => void;
}

function formatTime(time: number) {
  const minutes = Math.floor(time / 60);
  const seconds = Math.floor(time % 60);

  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

export default function DetectionTimeline({
  detections,
  duration,
  currentTime,
  onSeek,
}: Props) {
  const totalDuration = Math.max(duration, 1);

  const colors: Record<string, string> = {
    Person: "#22c55e",
    Vehicle: "#38bdf8",
    Bicycle: "#f59e0b",
  };

  return (
    <div className="rounded-xl border border-white/10 bg-[#0b1220] p-4">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-white">
            Detection Timeline
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Click an event to jump to its timestamp
          </p>
        </div>

        <span className="font-mono text-xs text-cyan-400">
          {formatTime(currentTime)} / {formatTime(duration)}
        </span>
      </div>

      <div className="relative mx-1 h-12">
        <div className="absolute left-0 right-0 top-5 h-1 rounded bg-slate-700" />

        <div
          className="absolute left-0 top-5 h-1 rounded bg-cyan-500"
          style={{
            width: `${Math.min((currentTime / totalDuration) * 100, 100)}%`,
          }}
        />

        {detections.map((event) => (
          <button
            key={event.id}
            type="button"
            title={`${event.category} at ${formatTime(event.timestamp)}`}
            onClick={() => onSeek(event.timestamp)}
            className="group absolute top-3 flex h-5 w-4 -translate-x-1/2 items-center justify-center"
            style={{
              left: `${Math.min(
                (event.timestamp / totalDuration) * 100,
                100
              )}%`,
            }}
          >
            <span
              className="h-2.5 w-2.5 rounded-full ring-2 ring-[#0b1220] transition-transform group-hover:scale-150"
              style={{ background: colors[event.category] }}
            />
          </button>
        ))}
      </div>

      <div className="mt-2 flex flex-wrap gap-4 text-[10px] text-slate-400">
        {Object.entries(colors).map(([category, color]) => (
          <div key={category} className="flex items-center gap-2">
            <span
              className="h-2 w-2 rounded-full"
              style={{ background: color }}
            />
            {category}
          </div>
        ))}
      </div>
    </div>
  );
}
