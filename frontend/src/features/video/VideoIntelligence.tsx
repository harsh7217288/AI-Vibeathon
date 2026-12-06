
import { useEffect, useMemo, useRef, useState } from "react";
import {
  Play,
  Pause,
  SkipBack,
  SkipForward,
  Maximize,
  Video,
  Users,
  Car,
  Bike,
  Activity,
  Crosshair,
  ShieldCheck,
  AlertTriangle,
} from "lucide-react";

import { useVideoLibrary } from "./VideoLibraryContext";
import type { Detection, DetectionCategory } from "./video.types";
import DetectionOverlay from "./DetectionOverlay";
import DetectionTimeline from "./DetectionTimeline";

const mockDetections: Detection[] = [
  {
    id: "event-1",
    timestamp: 2,
    category: "Person",
    label: "Person detected",
    confidence: 97,
    trackingId: "TRK-001",
    x: 12,
    y: 15,
    width: 13,
    height: 48,
  },
  {
    id: "event-2",
    timestamp: 5,
    category: "Vehicle",
    label: "Vehicle detected",
    confidence: 94,
    trackingId: "TRK-002",
    x: 55,
    y: 35,
    width: 24,
    height: 28,
  },
  {
    id: "event-3",
    timestamp: 8,
    category: "Person",
    label: "Person detected",
    confidence: 91,
    trackingId: "TRK-003",
    x: 34,
    y: 18,
    width: 12,
    height: 44,
  },
  {
    id: "event-4",
    timestamp: 12,
    category: "Bicycle",
    label: "Bicycle detected",
    confidence: 89,
    trackingId: "TRK-004",
    x: 72,
    y: 50,
    width: 15,
    height: 22,
  },
  {
    id: "event-5",
    timestamp: 16,
    category: "Person",
    label: "Person detected",
    confidence: 96,
    trackingId: "TRK-001",
    x: 20,
    y: 15,
    width: 13,
    height: 48,
  },
  {
    id: "event-6",
    timestamp: 21,
    category: "Vehicle",
    label: "Vehicle detected",
    confidence: 92,
    trackingId: "TRK-005",
    x: 60,
    y: 34,
    width: 24,
    height: 28,
  },
  {
    id: "event-7",
    timestamp: 27,
    category: "Person",
    label: "Person detected",
    confidence: 95,
    trackingId: "TRK-003",
    x: 43,
    y: 18,
    width: 12,
    height: 44,
  },
];

function formatTime(time: number) {
  const minutes = Math.floor(time / 60);
  const seconds = Math.floor(time % 60);

  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

export default function VideoIntelligence() {
  const {
    videos,
    selectedVideo,
    selectedVideoId,
    selectVideo,
    updateDuration,
  } = useVideoLibrary();

  const videoRef = useRef<HTMLVideoElement>(null);

  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [speed, setSpeed] = useState(1);

  const [activeFilter, setActiveFilter] = useState<
    "All" | DetectionCategory
  >("All");

  const filteredDetections = useMemo(
    () =>
      activeFilter === "All"
        ? mockDetections
        : mockDetections.filter(
            (item) => item.category === activeFilter
          ),
    [activeFilter]
  );

  const activeDetections = useMemo(
    () =>
      filteredDetections.filter(
        (item) => Math.abs(item.timestamp - currentTime) <= 1.5
      ),
    [filteredDetections, currentTime]
  );

  useEffect(() => {
    setCurrentTime(0);
    setDuration(0);
    setIsPlaying(false);

    if (videoRef.current) {
      videoRef.current.pause();
      videoRef.current.currentTime = 0;
    }
  }, [selectedVideoId]);

  const togglePlayback = async () => {
    const video = videoRef.current;

    if (!video) return;

    if (video.paused) {
      try {
        await video.play();
        setIsPlaying(true);
      } catch {
        setIsPlaying(false);
      }
    } else {
      video.pause();
      setIsPlaying(false);
    }
  };

  const seek = (time: number) => {
    const video = videoRef.current;

    if (!video) return;

    const target = Math.max(
      0,
      Math.min(time, video.duration || time)
    );

    video.currentTime = target;
    setCurrentTime(target);
  };

  const changeSpeed = (value: number) => {
    setSpeed(value);

    if (videoRef.current) {
      videoRef.current.playbackRate = value;
    }
  };

  const stepFrame = (direction: number) => {
    const video = videoRef.current;

    if (!video) return;

    video.pause();
    setIsPlaying(false);
    seek(video.currentTime + direction / 30);
  };

  const openFullscreen = () => {
    const player = videoRef.current?.parentElement;

    if (player?.requestFullscreen) {
      void player.requestFullscreen();
    }
  };

  const handleLoadedMetadata = () => {
    const video = videoRef.current;

    if (!video || !selectedVideo) return;

    const actualDuration = Number.isFinite(video.duration)
      ? video.duration
      : 0;

    setDuration(actualDuration);
    updateDuration(selectedVideo.id, actualDuration);
  };

  const personCount = mockDetections.filter(
    (item) => item.category === "Person"
  ).length;

  const vehicleCount = mockDetections.filter(
    (item) => item.category === "Vehicle"
  ).length;

  const bicycleCount = mockDetections.filter(
    (item) => item.category === "Bicycle"
  ).length;

  if (videos.length === 0) {
    return (
      <div className="flex min-h-[70vh] flex-col items-center justify-center rounded-2xl border border-white/10 bg-[#0b1220] p-8 text-center">
        <div className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-cyan-500/10">
          <Video className="h-8 w-8 text-cyan-400" />
        </div>

        <h2 className="text-xl font-semibold text-white">
          No video sources available
        </h2>

        <p className="mt-2 max-w-md text-sm text-slate-400">
          Upload a video in Video Sources first. It will automatically
          appear here for intelligence analysis.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6 p-4 text-white md:p-7">
      {/* HEADER */}
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.2em] text-cyan-400">
            <Activity size={14} />
            Video Intelligence
          </div>

          <h1 className="mt-2 text-2xl font-bold">
            Video Analysis Studio
          </h1>

          <p className="mt-1 text-sm text-slate-400">
            Inspect objects, tracking activity and detection events.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-amber-400" />
          <span className="text-xs text-amber-400">
            SIMULATION MODE
          </span>
        </div>
      </div>

      {/* SOURCE SELECTOR */}
      <div className="flex flex-col gap-3 rounded-xl border border-white/10 bg-[#0b1220] p-4 sm:flex-row sm:items-center">
        <div className="flex-1">
          <p className="mb-1 text-xs text-slate-500">
            ACTIVE VIDEO SOURCE
          </p>

          <select
            value={selectedVideoId ?? ""}
            onChange={(event) => selectVideo(event.target.value || null)}
            className="w-full rounded-lg border border-white/10 bg-[#111c2d] px-3 py-2.5 text-sm text-white outline-none focus:border-cyan-500"
          >
            {videos.map((video) => (
              <option key={video.id} value={video.id}>
                {video.name}
              </option>
            ))}
          </select>
        </div>

        <div className="text-xs text-slate-400">
          {selectedVideo?.format ?? "VIDEO"} SOURCE
        </div>
      </div>

      {/* STATISTICS */}
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {[
          {
            label: "Person Events",
            value: personCount,
            icon: Users,
            color: "text-green-400",
          },
          {
            label: "Vehicle Events",
            value: vehicleCount,
            icon: Car,
            color: "text-sky-400",
          },
          {
            label: "Bicycle Events",
            value: bicycleCount,
            icon: Bike,
            color: "text-amber-400",
          },
          {
            label: "Detection Events",
            value: mockDetections.length,
            icon: Crosshair,
            color: "text-cyan-400",
          },
        ].map((stat) => {
          const Icon = stat.icon;

          return (
            <div
              key={stat.label}
              className="rounded-xl border border-white/10 bg-[#0b1220] p-4"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">
                  {stat.label}
                </span>
                <Icon className={`h-4 w-4 ${stat.color}`} />
              </div>

              <p className="mt-3 text-2xl font-bold">{stat.value}</p>
            </div>
          );
        })}
      </div>

      {/* PLAYER AND SIDE PANEL */}
      <div className="grid min-w-0 grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_300px]">
        <div className="min-w-0 space-y-4">
          {/* VIDEO PLAYER */}
          <div className="overflow-hidden rounded-xl border border-white/10 bg-black">
            <div className="relative aspect-video bg-black">
              {selectedVideo && (
                <>
                  <video
                    key={selectedVideo.id}
                    ref={videoRef}
                    src={selectedVideo.url}
                    className="h-full w-full object-contain"
                    onLoadedMetadata={handleLoadedMetadata}
                    onTimeUpdate={(event) => {
                      setCurrentTime(event.currentTarget.currentTime);
                    }}
                    onPlay={() => setIsPlaying(true)}
                    onPause={() => setIsPlaying(false)}
                    onEnded={() => setIsPlaying(false)}
                    onError={() => setIsPlaying(false)}
                    playsInline
                  />

                  <DetectionOverlay detections={activeDetections} />

                  <div className="absolute left-3 top-3 rounded-md border border-white/10 bg-black/70 px-3 py-1.5 font-mono text-[10px] text-cyan-300">
                    NEXUS VISION / ANALYSIS
                  </div>

                  <div className="absolute right-3 top-3 rounded-md border border-amber-500/30 bg-amber-500/15 px-2 py-1 text-[9px] font-bold text-amber-300">
                    MOCK DETECTIONS
                  </div>
                </>
              )}
            </div>

            {/* CONTROLS */}
            <div className="space-y-3 bg-[#0b1220] p-4">
              <input
                type="range"
                min={0}
                max={duration || 1}
                step={0.1}
                value={Math.min(currentTime, duration || 1)}
                onChange={(event) => seek(Number(event.target.value))}
                className="w-full cursor-pointer accent-cyan-400"
              />

              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <button
                    onClick={() => stepFrame(-1)}
                    className="text-slate-400 hover:text-white"
                    title="Previous frame"
                  >
                    <SkipBack size={18} />
                  </button>

                  <button
                    onClick={togglePlayback}
                    className="flex h-10 w-10 items-center justify-center rounded-full bg-cyan-500 text-black hover:bg-cyan-400"
                    title={isPlaying ? "Pause" : "Play"}
                  >
                    {isPlaying ? (
                      <Pause size={18} />
                    ) : (
                      <Play size={18} />
                    )}
                  </button>

                  <button
                    onClick={() => stepFrame(1)}
                    className="text-slate-400 hover:text-white"
                    title="Next frame"
                  >
                    <SkipForward size={18} />
                  </button>

                  <span className="font-mono text-xs text-slate-400">
                    {formatTime(currentTime)} / {formatTime(duration)}
                  </span>
                </div>

                <div className="flex items-center gap-3">
                  <select
                    value={speed}
                    onChange={(event) =>
                      changeSpeed(Number(event.target.value))
                    }
                    className="rounded-md border border-white/10 bg-[#111c2d] px-2 py-1.5 text-xs text-white"
                  >
                    <option value={0.5}>0.5x</option>
                    <option value={1}>1x</option>
                    <option value={1.5}>1.5x</option>
                    <option value={2}>2x</option>
                  </select>

                  <button
                    onClick={openFullscreen}
                    className="text-slate-400 hover:text-white"
                    title="Fullscreen"
                  >
                    <Maximize size={18} />
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* TIMELINE */}
          <DetectionTimeline
            detections={filteredDetections}
            duration={duration}
            currentTime={currentTime}
            onSeek={seek}
          />
        </div>

        {/* RIGHT PANEL */}
        <div className="space-y-4">
          {/* FILTERS */}
          <div className="rounded-xl border border-white/10 bg-[#0b1220] p-4">
            <h3 className="text-sm font-semibold">Detection Filters</h3>

            <div className="mt-4 grid grid-cols-2 gap-2 xl:grid-cols-1">
              {(["All", "Person", "Vehicle", "Bicycle"] as const).map(
                (filter) => (
                  <button
                    key={filter}
                    onClick={() => setActiveFilter(filter)}
                    className={`rounded-lg border px-3 py-2.5 text-left text-xs transition ${
                      activeFilter === filter
                        ? "border-cyan-500/40 bg-cyan-500/10 text-cyan-300"
                        : "border-white/5 bg-[#111c2d] text-slate-400 hover:text-white"
                    }`}
                  >
                    {filter}
                  </button>
                )
              )}
            </div>
          </div>

          {/* LIVE DETECTIONS */}
          <div className="rounded-xl border border-white/10 bg-[#0b1220] p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Live Detections</h3>
              <span className="text-[10px] text-green-400">
                {activeDetections.length} ACTIVE
              </span>
            </div>

            <div className="mt-4 space-y-3">
              {activeDetections.length === 0 ? (
                <p className="py-4 text-center text-xs text-slate-500">
                  No simulated detection at this timestamp.
                </p>
              ) : (
                activeDetections.map((detection) => (
                  <div
                    key={detection.id}
                    className="rounded-lg border border-white/5 bg-[#111c2d] p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold">
                        {detection.category}
                      </span>

                      <span className="text-[10px] text-green-400">
                        {detection.confidence}% confidence
                      </span>
                    </div>

                    <div className="mt-2 flex items-center justify-between text-[10px] text-slate-500">
                      <span>{detection.trackingId}</span>
                      <span>{formatTime(detection.timestamp)}</span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* SIMULATION NOTICE */}
          <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
            <div className="flex items-center gap-2 text-amber-400">
              <AlertTriangle size={16} />
              <span className="text-xs font-semibold">
                Simulation Notice
              </span>
            </div>

            <p className="mt-2 text-[11px] leading-relaxed text-slate-400">
              Detection events and tracking IDs are sample data.
              They are not generated by a computer vision model.
            </p>
          </div>

          {/* STATUS */}
          <div className="rounded-xl border border-white/10 bg-[#0b1220] p-4">
            <div className="flex items-center gap-2 text-cyan-400">
              <ShieldCheck size={16} />
              <span className="text-xs font-semibold">
                Analysis Status
              </span>
            </div>

            <p className="mt-2 text-xs text-slate-400">
              Browser playback active. AI processing is not connected yet.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
