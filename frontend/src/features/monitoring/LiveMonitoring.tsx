
import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Camera,
  CheckCircle2,
  CircleDot,
  Clock3,
  Maximize2,
  MoreVertical,
  Pause,
  Play,
  Radio,
  RefreshCw,
  Search,
  ShieldAlert,
  Signal,
  Video,
  Wifi,
  WifiOff,
  Zap,
} from "lucide-react";

type CameraStatus = "Online" | "Warning" | "Offline";
type EventSeverity = "Critical" | "Warning" | "Info";

type CameraSource = {
  id: string;
  name: string;
  location: string;
  status: CameraStatus;
  zone: string;
  people: number;
  vehicles: number;
};

type MonitoringEvent = {
  id: number;
  camera: string;
  title: string;
  description: string;
  time: string;
  severity: EventSeverity;
};

const initialCameras: CameraSource[] = [
  { id: "CAM-001", name: "Main Entrance", location: "Building A · Gate 01", status: "Online", zone: "Entry Zone", people: 2, vehicles: 1 },
  { id: "CAM-002", name: "Parking Area", location: "North Wing · P1", status: "Online", zone: "Parking Zone", people: 4, vehicles: 3 },
  { id: "CAM-003", name: "Reception", location: "Building A · Ground Floor", status: "Online", zone: "Public Zone", people: 3, vehicles: 0 },
  { id: "CAM-004", name: "Server Room", location: "Building B · Floor 2", status: "Warning", zone: "Restricted Zone", people: 0, vehicles: 0 },
  { id: "CAM-005", name: "Warehouse", location: "Building C · Storage", status: "Online", zone: "Storage Zone", people: 2, vehicles: 1 },
  { id: "CAM-006", name: "Loading Bay", location: "Building C · Rear", status: "Online", zone: "Delivery Zone", people: 1, vehicles: 2 },
  { id: "CAM-007", name: "Corridor A", location: "Building A · Floor 1", status: "Offline", zone: "Internal Zone", people: 0, vehicles: 0 },
  { id: "CAM-008", name: "Emergency Exit", location: "Building B · Rear", status: "Online", zone: "Exit Zone", people: 1, vehicles: 0 },
  { id: "CAM-009", name: "Perimeter", location: "Outer Boundary · East", status: "Online", zone: "Perimeter Zone", people: 0, vehicles: 1 },
];

const initialEvents: MonitoringEvent[] = [
  { id: 1, camera: "CAM-004", title: "Restricted zone activity", description: "Movement detected near the server room", time: "Just now", severity: "Critical" },
  { id: 2, camera: "CAM-002", title: "Vehicle detected", description: "Vehicle entered the parking area", time: "1 min ago", severity: "Info" },
  { id: 3, camera: "CAM-005", title: "Person detected", description: "Person detected in the warehouse", time: "3 min ago", severity: "Warning" },
  { id: 4, camera: "CAM-007", title: "Camera connection lost", description: "No signal received from Corridor A", time: "5 min ago", severity: "Warning" },
];

const eventTemplates = [
  { title: "Person detected", description: "A person was detected in the monitored area", severity: "Info" as EventSeverity },
  { title: "Vehicle detected", description: "A vehicle entered the camera's field of view", severity: "Info" as EventSeverity },
  { title: "Zone activity", description: "Movement detected near a monitored zone", severity: "Warning" as EventSeverity },
  { title: "Unusual activity", description: "Unusual movement detected for operator review", severity: "Warning" as EventSeverity },
];

function StatusIndicator({ status }: { status: CameraStatus }) {
  const colors: Record<CameraStatus, string> = {
    Online: "bg-emerald-400",
    Warning: "bg-amber-400",
    Offline: "bg-red-400",
  };

  return (
    <span className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300">
      <span className={`h-2 w-2 rounded-full ${colors[status]} ${status === "Online" ? "shadow-[0_0_8px_#34d399]" : ""}`} />
      {status}
    </span>
  );
}

function CameraScene({ camera, paused }: { camera: CameraSource; paused: boolean }) {
  if (camera.status === "Offline") {
    return (
      <div className="absolute inset-0 flex flex-col items-center justify-center bg-[#080c12] text-slate-500">
        <WifiOff size={28} className="mb-2" />
        <p className="text-xs font-semibold">NO SIGNAL</p>
        <p className="mt-1 text-[10px]">Camera connection unavailable</p>
      </div>
    );
  }

  const backgrounds: Record<string, string> = {
    "CAM-002": "linear-gradient(160deg,#35434a 0%,#1c3037 48%,#101c23 100%)",
    "CAM-004": "linear-gradient(160deg,#3a414b 0%,#202a35 50%,#111923 100%)",
    "CAM-005": "linear-gradient(160deg,#554b3e 0%,#302c27 50%,#171b1d 100%)",
  };

  return (
    <div className={`absolute inset-0 overflow-hidden ${paused ? "saturate-50" : ""}`} style={{ background: backgrounds[camera.id] || "linear-gradient(160deg,#34454a 0%,#203239 50%,#101b20 100%)" }}>
      <div className="absolute inset-0 opacity-20" style={{ backgroundImage: "linear-gradient(rgba(255,255,255,.12) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.12) 1px,transparent 1px)", backgroundSize: "32px 32px" }} />
      <div className="absolute inset-x-0 bottom-0 h-[32%] bg-black/30" />
      <div className="absolute bottom-[25%] left-[8%] h-[42%] w-[23%] border border-white/15 bg-black/20">
        <div className="absolute inset-x-0 top-[15%] h-px bg-white/20" />
        <div className="absolute inset-x-0 top-[50%] h-px bg-white/20" />
      </div>
      <div className="absolute bottom-[25%] right-[8%] h-[50%] w-[25%] border border-white/15 bg-black/15">
        <div className="absolute inset-x-0 top-[30%] h-px bg-white/20" />
        <div className="absolute inset-x-0 top-[65%] h-px bg-white/20" />
      </div>

      {camera.people > 0 && (
        <div className="absolute bottom-[25%] left-[48%] flex flex-col items-center">
          <div className="h-3 w-3 rounded-full bg-slate-300/80" />
          <div className="h-8 w-5 rounded-t-md bg-slate-300/60" />
        </div>
      )}

      {camera.vehicles > 0 && (
        <div className="absolute bottom-[13%] left-[62%] h-5 w-14 rounded-md border border-slate-300/30 bg-slate-800/80">
          <div className="absolute -bottom-1 left-2 h-2 w-2 rounded-full bg-black" />
          <div className="absolute -bottom-1 right-2 h-2 w-2 rounded-full bg-black" />
        </div>
      )}

      {camera.status === "Warning" && (
        <div className="absolute left-[42%] top-[25%] h-[42%] w-[24%] border-2 border-amber-400/90 shadow-[0_0_12px_#f59e0b66]">
          <span className="absolute -top-5 left-0 whitespace-nowrap bg-amber-400 px-1.5 py-0.5 text-[8px] font-bold text-black">
            ACTIVITY DETECTED
          </span>
        </div>
      )}

      <div className="absolute inset-0 bg-gradient-to-t from-black/50 via-transparent to-black/10" />

      {paused && (
        <div className="absolute inset-0 flex items-center justify-center bg-black/35">
          <Pause size={28} className="text-white" />
        </div>
      )}
    </div>
  );
}

function EventSeverityIcon({ severity }: { severity: EventSeverity }) {
  if (severity === "Critical") return <ShieldAlert size={15} className="text-red-400" />;
  if (severity === "Warning") return <AlertTriangle size={15} className="text-amber-400" />;
  return <Activity size={15} className="text-sky-400" />;
}

export default function LiveMonitoring() {
  const [cameras, setCameras] = useState(initialCameras);
  const [events, setEvents] = useState(initialEvents);
  const [layout, setLayout] = useState<4 | 9>(4);
  const [selectedCameraId, setSelectedCameraId] = useState("CAM-001");
  const [simulationRunning, setSimulationRunning] = useState(true);
  const [eventFilter, setEventFilter] = useState("All");
  const [search, setSearch] = useState("");
  const [showAllEvents, setShowAllEvents] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(new Date());

  const selectedCamera = cameras.find((camera) => camera.id === selectedCameraId);

  const onlineCount = cameras.filter((camera) => camera.status === "Online").length;
  const warningCount = cameras.filter((camera) => camera.status === "Warning").length;
  const offlineCount = cameras.filter((camera) => camera.status === "Offline").length;

  const visibleCameras = useMemo(() => {
    return cameras
      .filter((camera) => `${camera.name} ${camera.id} ${camera.location}`.toLowerCase().includes(search.toLowerCase()))
      .slice(0, layout);
  }, [cameras, layout, search]);

  const filteredEvents = events.filter((event) => {
    const matchesFilter = eventFilter === "All" || event.severity === eventFilter;
    const matchesSearch = `${event.title} ${event.description} ${event.camera}`.toLowerCase().includes(search.toLowerCase());
    return matchesFilter && matchesSearch;
  });

  useEffect(() => {
    if (!simulationRunning) return;

    const interval = window.setInterval(() => {
      setLastUpdated(new Date());

      if (Math.random() > 0.55) {
        const activeCameras = cameras.filter((camera) => camera.status === "Online");
        if (activeCameras.length === 0) return;

        const camera = activeCameras[Math.floor(Math.random() * activeCameras.length)];
        const template = eventTemplates[Math.floor(Math.random() * eventTemplates.length)];

        const newEvent: MonitoringEvent = {
          id: Date.now(),
          camera: camera.id,
          title: template.title,
          description: template.description,
          time: "Just now",
          severity: template.severity,
        };

        setEvents((previous) => [newEvent, ...previous].slice(0, 30));
      }
    }, 5000);

    return () => window.clearInterval(interval);
  }, [simulationRunning, cameras]);

  const toggleCameraStatus = (cameraId: string) => {
    setCameras((previous) =>
      previous.map((camera) => {
        if (camera.id !== cameraId) return camera;
        return { ...camera, status: camera.status === "Offline" ? "Online" : "Offline" };
      })
    );
  };

  const openFullscreen = (cameraId: string) => {
    const element = document.getElementById(`camera-feed-${cameraId}`);
    if (element?.requestFullscreen) void element.requestFullscreen();
  };

  const formatClock = (date: Date) =>
    date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

  return (
    <div className="min-h-full space-y-5 bg-[#090e16] p-4 text-slate-200 md:p-6">
      <div className="flex flex-col justify-between gap-4 xl:flex-row xl:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.2em] text-cyan-400">
            <Radio size={13} />
            NEXUS VISION / OPERATIONS
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Live Monitoring</h1>
          <p className="mt-1 text-sm text-slate-400">Monitor camera feeds, review activity and track system status.</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-2 rounded-lg border border-[#263342] bg-[#111a26] px-3 py-2 text-xs text-slate-400">
            <Clock3 size={14} />
            Updated {formatClock(lastUpdated)}
          </div>
          <button
            onClick={() => setSimulationRunning((value) => !value)}
            className={`flex items-center gap-2 rounded-lg px-4 py-2.5 text-xs font-semibold transition ${simulationRunning ? "border border-amber-500/30 bg-amber-500/10 text-amber-300 hover:bg-amber-500/20" : "bg-cyan-500 text-slate-950 hover:bg-cyan-400"}`}
          >
            {simulationRunning ? <Pause size={14} /> : <Play size={14} />}
            {simulationRunning ? "Pause Simulation" : "Resume Simulation"}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {[
          { label: "Total Cameras", value: cameras.length, icon: Camera, color: "text-slate-300", note: "Registered sources" },
          { label: "Online", value: onlineCount, icon: Wifi, color: "text-emerald-400", note: "Active camera feeds" },
          { label: "Warnings", value: warningCount, icon: AlertTriangle, color: "text-amber-400", note: "Require attention" },
          { label: "Offline", value: offlineCount, icon: WifiOff, color: "text-red-400", note: "Connection unavailable" },
        ].map((stat) => {
          const Icon = stat.icon;
          return (
            <div key={stat.label} className="rounded-xl border border-[#202d3b] bg-[#111a26] p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">{stat.label}</span>
                <Icon size={17} className={stat.color} />
              </div>
              <div className={`mt-3 text-2xl font-bold ${stat.color}`}>{String(stat.value).padStart(2, "0")}</div>
              <p className="mt-1 text-[10px] text-slate-500">{stat.note}</p>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-4 2xl:grid-cols-[minmax(0,1fr)_340px]">
        <section className="min-w-0 overflow-hidden rounded-xl border border-[#202d3b] bg-[#111a26]">
          <div className="flex flex-col justify-between gap-3 border-b border-[#202d3b] p-4 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-semibold text-white">Camera Feeds</h2>
                <span className="rounded bg-cyan-500/10 px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider text-cyan-300">Demo</span>
              </div>
              <p className="mt-1 text-[11px] text-slate-500">Select a camera to inspect its status.</p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" />
                <input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search cameras..."
                  className="w-40 rounded-lg border border-[#2a3949] bg-[#0b121c] py-2 pl-8 pr-3 text-xs text-white outline-none placeholder:text-slate-600 focus:border-cyan-500/50"
                />
              </div>
              <div className="flex rounded-lg border border-[#2a3949] bg-[#0b121c] p-1">
                <button onClick={() => setLayout(4)} className={`rounded px-3 py-1.5 text-[10px] font-semibold ${layout === 4 ? "bg-cyan-500 text-slate-950" : "text-slate-400 hover:text-white"}`}>2 × 2</button>
                <button onClick={() => setLayout(9)} className={`rounded px-3 py-1.5 text-[10px] font-semibold ${layout === 9 ? "bg-cyan-500 text-slate-950" : "text-slate-400 hover:text-white"}`}>3 × 3</button>
              </div>
            </div>
          </div>

          <div className={`grid gap-3 p-3 ${layout === 4 ? "grid-cols-1 sm:grid-cols-2" : "grid-cols-1 sm:grid-cols-2 xl:grid-cols-3"}`}>
            {visibleCameras.map((camera) => {
              const selected = selectedCameraId === camera.id;

              return (
                <div key={camera.id} className={`group overflow-hidden rounded-lg border bg-[#080d14] transition ${selected ? "border-cyan-400/70 ring-1 ring-cyan-400/20" : "border-[#263342] hover:border-slate-500"}`}>
                  <button onClick={() => setSelectedCameraId(camera.id)} className="block w-full text-left">
                    <div id={`camera-feed-${camera.id}`} className="relative aspect-video overflow-hidden bg-[#080d14]">
                      <CameraScene camera={camera} paused={!simulationRunning} />

                      <div className="absolute left-2 top-2 flex items-center gap-2 rounded bg-black/65 px-2 py-1">
                        <CircleDot size={10} className={camera.status === "Online" ? "text-red-400" : "text-slate-500"} />
                        <span className="text-[9px] font-bold tracking-wider text-white">{camera.status === "Online" ? "LIVE" : camera.status.toUpperCase()}</span>
                      </div>

                      <div className="absolute right-2 top-2 rounded bg-black/60 px-2 py-1 text-[9px] font-mono text-slate-200">{camera.id}</div>

                      <div className="absolute bottom-2 left-2 flex items-center gap-2 text-[9px] text-white/80">
                        <Signal size={11} />
                        {camera.status === "Online" ? "HD · 30 FPS" : "Signal unavailable"}
                      </div>

                      <span
                        role="button"
                        tabIndex={0}
                        onClick={(event) => {
                          event.stopPropagation();
                          openFullscreen(camera.id);
                        }}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") {
                            event.preventDefault();
                            event.stopPropagation();
                            openFullscreen(camera.id);
                          }
                        }}
                        className="absolute bottom-2 right-2 rounded bg-black/60 p-1.5 text-white opacity-0 transition hover:bg-black/80 group-hover:opacity-100"
                        title="Fullscreen"
                      >
                        <Maximize2 size={13} />
                      </span>
                    </div>

                    <div className="space-y-2 p-3">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-xs font-semibold text-white">{camera.name}</p>
                          <p className="mt-1 truncate text-[10px] text-slate-500">{camera.location}</p>
                        </div>
                        <StatusIndicator status={camera.status} />
                      </div>
                      <div className="flex items-center justify-between border-t border-[#202d3b] pt-2 text-[10px]">
                        <span className="text-slate-500">{camera.zone}</span>
                        <span className="text-slate-300">
                          <span className="text-emerald-400">{camera.people}</span> people ·{" "}
                          <span className="text-sky-400">{camera.vehicles}</span> vehicles
                        </span>
                      </div>
                    </div>
                  </button>

                  <div className="flex items-center justify-between border-t border-[#202d3b] px-3 py-2">
                    <span className="text-[9px] text-slate-500">{selected ? "Selected camera" : "Select to inspect"}</span>
                    <button onClick={() => toggleCameraStatus(camera.id)} className="text-[9px] font-semibold text-slate-400 transition hover:text-cyan-300">
                      {camera.status === "Offline" ? "Reconnect demo" : "Disconnect demo"}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          {visibleCameras.length === 0 && <div className="p-10 text-center text-sm text-slate-500">No cameras match your search.</div>}

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#202d3b] px-4 py-3">
            <div className="flex flex-wrap items-center gap-4 text-[10px] text-slate-500">
              <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-emerald-400" />Online</span>
              <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-amber-400" />Warning</span>
              <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-red-400" />Offline</span>
            </div>
            <span className="text-[10px] text-slate-500">Showing {visibleCameras.length} of {cameras.length} cameras</span>
          </div>
        </section>

        <aside className="space-y-4">
          <section className="rounded-xl border border-[#202d3b] bg-[#111a26] p-4">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Camera Details</h2>
              <MoreVertical size={16} className="text-slate-500" />
            </div>

            {selectedCamera ? (
              <>
                <div className="mb-3 flex items-center gap-3">
                  <div className="rounded-lg border border-cyan-500/20 bg-cyan-500/10 p-3 text-cyan-300"><Video size={20} /></div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-white">{selectedCamera.name}</p>
                    <p className="mt-1 text-[10px] text-slate-500">{selectedCamera.id}</p>
                  </div>
                </div>

                <div className="space-y-3 text-xs">
                  <div className="flex justify-between"><span className="text-slate-500">Connection</span><StatusIndicator status={selectedCamera.status} /></div>
                  <div className="flex justify-between"><span className="text-slate-500">Location</span><span className="max-w-[60%] text-right text-slate-300">{selectedCamera.location}</span></div>
                  <div className="flex justify-between"><span className="text-slate-500">Monitoring zone</span><span className="text-slate-300">{selectedCamera.zone}</span></div>
                  <div className="flex justify-between"><span className="text-slate-500">Detected people</span><span className="font-semibold text-emerald-400">{selectedCamera.people}</span></div>
                  <div className="flex justify-between"><span className="text-slate-500">Detected vehicles</span><span className="font-semibold text-sky-400">{selectedCamera.vehicles}</span></div>
                </div>

                <button onClick={() => toggleCameraStatus(selectedCamera.id)} className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg border border-[#2a3949] bg-[#0b121c] py-2.5 text-xs font-semibold text-slate-300 transition hover:border-cyan-500/50 hover:text-cyan-300">
                  <RefreshCw size={13} />
                  {selectedCamera.status === "Offline" ? "Reconnect Camera (Demo)" : "Disconnect Camera (Demo)"}
                </button>
              </>
            ) : (
              <p className="text-xs text-slate-500">Select a camera to view details.</p>
            )}
          </section>

          <section className="overflow-hidden rounded-xl border border-[#202d3b] bg-[#111a26]">
            <div className="flex items-center justify-between border-b border-[#202d3b] p-4">
              <div>
                <h2 className="text-sm font-semibold text-white">Recent Activity</h2>
                <p className="mt-1 text-[10px] text-slate-500">Simulated monitoring events</p>
              </div>
              <span className="rounded-full bg-cyan-500/10 px-2 py-1 text-[10px] font-bold text-cyan-300">{events.length}</span>
            </div>

            <div className="flex gap-1 border-b border-[#202d3b] p-2">
              {["All", "Critical", "Warning", "Info"].map((filter) => (
                <button key={filter} onClick={() => setEventFilter(filter)} className={`flex-1 rounded-md px-2 py-1.5 text-[9px] font-semibold transition ${eventFilter === filter ? "bg-cyan-500/15 text-cyan-300" : "text-slate-500 hover:bg-white/5 hover:text-slate-300"}`}>
                  {filter}
                </button>
              ))}
            </div>

            <div className="max-h-[420px] divide-y divide-[#202d3b] overflow-y-auto">
              {filteredEvents.slice(0, showAllEvents ? 30 : 6).map((event) => (
                <button key={event.id} onClick={() => setSelectedCameraId(event.camera)} className="flex w-full gap-3 p-3 text-left transition hover:bg-white/[0.03]">
                  <div className="mt-0.5 shrink-0"><EventSeverityIcon severity={event.severity} /></div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-[11px] font-semibold text-slate-200">{event.title}</p>
                      <span className="shrink-0 text-[9px] text-slate-500">{event.time}</span>
                    </div>
                    <p className="mt-1 text-[10px] leading-relaxed text-slate-500">{event.description}</p>
                    <p className="mt-1.5 font-mono text-[9px] text-cyan-400/80">{event.camera}</p>
                  </div>
                </button>
              ))}

              {filteredEvents.length === 0 && <p className="p-6 text-center text-xs text-slate-500">No events match this filter.</p>}
            </div>

            {filteredEvents.length > 6 && (
              <button onClick={() => setShowAllEvents((value) => !value)} className="w-full border-t border-[#202d3b] py-3 text-[10px] font-semibold text-cyan-300 transition hover:bg-white/[0.03]">
                {showAllEvents ? "Show less" : "View all activity"}
              </button>
            )}
          </section>

          <section className="rounded-xl border border-[#202d3b] bg-[#111a26] p-4">
            <div className="mb-3 flex items-center gap-2">
              <CheckCircle2 size={15} className="text-emerald-400" />
              <h2 className="text-xs font-semibold text-white">Monitoring System</h2>
            </div>
            <div className="space-y-2.5 text-[10px]">
              <div className="flex items-center justify-between"><span className="text-slate-500">Event simulation</span><span className={simulationRunning ? "text-emerald-400" : "text-amber-400"}>{simulationRunning ? "Running" : "Paused"}</span></div>
              <div className="flex items-center justify-between"><span className="text-slate-500">Camera monitoring</span><span className="text-emerald-400">Active demo</span></div>
              <div className="flex items-center justify-between"><span className="text-slate-500">AI processing</span><span className="text-amber-400">Simulation only</span></div>
            </div>
          </section>
        </aside>
      </div>

      <div className="flex items-start gap-3 rounded-lg border border-amber-500/20 bg-amber-500/[0.06] p-3">
        <Zap size={15} className="mt-0.5 shrink-0 text-amber-400" />
        <p className="text-[10px] leading-relaxed text-slate-400">
          <span className="font-semibold text-amber-300">Frontend demo:</span>{" "}
          Camera scenes, connection states and activity events are simulated.
          This screen is not connected to physical CCTV cameras and does not
          perform real-time AI detection yet.
        </p>
      </div>
    </div>
  );
}
