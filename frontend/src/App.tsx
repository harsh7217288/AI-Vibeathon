
import { useState } from "react";

import {
  Activity,
  AudioWaveform,
  Bell,
  ChevronDown,
  CircleHelp,
  ClipboardList,
  Clock3,
  LayoutDashboard,
  Menu,
  Search,
  Settings,
  Shield,
  ShieldCheck,
  Workflow,
  X,
  Users,
  Video,
  CheckCircle2,
  Play,
  Save,
  RotateCcw,
  Radar,
} from "lucide-react";

import { EditorPage } from "./features/editor/EditorPage";
import AudioAnalyzer from "./components/AudioAnalyzer";
import AudioRadar from "./components/AudioRadar";
import VideoSources from "./features/video/VideoSources";
import VideoIntelligence from "./features/video/VideoIntelligence";
import LiveMonitoring from "./features/monitoring/LiveMonitoring";

const navigation = [
  {
    title: "WORKSPACE",
    items: [
      { label: "Overview", icon: LayoutDashboard },
      { label: "Workflow Studio", icon: Workflow },
      { label: "Video Sources", icon: Video },
      { label: "Video Intelligence", icon: Activity },
      { label: "Audio Intelligence", icon: AudioWaveform },
      { label: "Event Radar", icon: Radar },
      { label: "Live Monitoring", icon: Activity },
      { label: "Alerts & Incidents", icon: Bell, badge: "4" },
    ],
  },
  {
    title: "MANAGEMENT",
    items: [
      { label: "Workflow History", icon: Clock3 },
      { label: "Audit Logs", icon: ClipboardList },
      { label: "User Management", icon: Users },
    ],
  },
];

export default function App() {
  const [activePage, setActivePage] = useState("Workflow Studio");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden bg-[#090D14] text-slate-100">

      {/* MOBILE OVERLAY */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* SIDEBAR */}
      <aside
        className={`
          fixed inset-y-0 left-0 z-50 flex w-[250px] flex-col
          border-r border-white/[0.07] bg-[#0D131D]
          transition-transform duration-200
          lg:static lg:translate-x-0
          ${sidebarOpen ? "translate-x-0" : "-translate-x-full"}
        `}
      >

        {/* BRAND */}
        <div className="flex h-[72px] items-center justify-between border-b border-white/[0.07] px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600/15 text-blue-400">
              <ShieldCheck size={23} />
            </div>

            <div>
              <h1 className="text-[17px] font-bold tracking-tight">
                NEXUS <span className="text-blue-400">Vision</span>
              </h1>

              <p className="text-[10px] tracking-[2px] text-slate-500">
                VIDEO INTELLIGENCE
              </p>
            </div>
          </div>

          <button
            className="text-slate-400 lg:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={19} />
          </button>
        </div>

        {/* WORKSPACE SELECTOR */}
        <div className="px-4 pt-5">
          <button className="flex w-full items-center gap-3 rounded-xl border border-white/[0.08] bg-white/[0.03] p-3 text-left hover:bg-white/[0.06]">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400">
              <Shield size={19} />
            </div>

            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold">
                Police Operations
              </p>

              <p className="mt-1 text-[10px] text-slate-500">
                Primary workspace
              </p>
            </div>

            <ChevronDown size={15} className="text-slate-500" />
          </button>
        </div>

        {/* NAVIGATION */}
        <nav className="flex-1 space-y-7 overflow-y-auto px-3 py-7">
          {navigation.map((group) => (
            <div key={group.title}>
              <p className="mb-3 px-3 text-[10px] font-bold tracking-[1.7px] text-slate-600">
                {group.title}
              </p>

              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = activePage === item.label;

                  return (
                    <button
                      key={item.label}
                      onClick={() => {
                        setActivePage(item.label);
                        setSidebarOpen(false);
                      }}
                      className={`
                        group flex w-full items-center gap-3 rounded-lg
                        px-3 py-2.5 text-left text-[12px] font-medium
                        transition-all
                        ${
                          active
                            ? "border border-blue-500/20 bg-blue-500/10 text-blue-400"
                            : "text-slate-400 hover:bg-white/[0.04] hover:text-white"
                        }
                      `}
                    >
                      <Icon size={17} />

                      <span className="flex-1">{item.label}</span>

                      {"badge" in item && item.badge && (
                        <span className="rounded-md bg-red-500/15 px-2 py-0.5 text-[10px] text-red-400">
                          {item.badge}
                        </span>
                      )}

                      {active && (
                        <span className="h-1.5 w-1.5 rounded-full bg-blue-400" />
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* SYSTEM STATUS */}
        <div className="mx-4 mb-4 rounded-xl border border-emerald-500/15 bg-emerald-500/[0.05] p-3">
          <div className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-emerald-400" />

            <span className="text-xs font-medium text-emerald-400">
              System operational
            </span>
          </div>

          <p className="mt-2 text-[10px] text-slate-500">
            Local analytics workspace
          </p>
        </div>

        {/* PROFILE */}
        <div className="border-t border-white/[0.07] p-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-blue-500 to-indigo-600 text-xs font-bold">
              AD
            </div>

            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold">
                Administrator
              </p>

              <p className="mt-1 text-[10px] text-slate-500">
                System administrator
              </p>
            </div>

            <Settings size={16} className="text-slate-500" />
          </div>
        </div>
      </aside>

      {/* MAIN APPLICATION */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">

        {/* TOP HEADER */}
        <header className="flex h-[65px] shrink-0 items-center justify-between border-b border-white/[0.07] bg-[#0D131D] px-4 md:px-7">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="text-slate-400 lg:hidden"
            >
              <Menu size={21} />
            </button>

            <div>
              <p className="text-[11px] text-slate-500">
                NEXUS Vision / Workspace
              </p>

              <h2 className="mt-1 text-sm font-semibold">
                {activePage}
              </h2>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden items-center gap-2 rounded-lg border border-white/[0.07] bg-white/[0.02] px-3 py-2 md:flex">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />

              <span className="text-[10px] text-slate-400">
                Backend status not connected
              </span>
            </div>

            <button className="rounded-lg p-2 text-slate-400 hover:bg-white/[0.05]">
              <CircleHelp size={17} />
            </button>

            <button className="rounded-lg p-2 text-slate-400 hover:bg-white/[0.05]">
              <Search size={17} />
            </button>
          </div>
        </header>

        {/* WORKFLOW TOOLBAR */}
        {activePage === "Workflow Studio" && (
          <div className="flex min-h-[65px] shrink-0 flex-wrap items-center justify-between gap-3 border-b border-white/[0.07] bg-[#101722] px-4 py-3 md:px-7">
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-500/10 text-blue-400">
                <Workflow size={19} />
              </div>

              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <h3 className="truncate text-sm font-semibold">
                    Unattended Object Detection
                  </h3>

                  <span className="hidden rounded border border-white/10 px-1.5 py-0.5 text-[9px] text-slate-500 sm:block">
                    v1.0
                  </span>
                </div>

                <p className="mt-1 text-[10px] text-slate-500">
                  Visual workflow builder
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <div className="hidden items-center gap-1.5 text-[10px] text-emerald-400 sm:flex">
                <CheckCircle2 size={13} />
                Ready to configure
              </div>

              <button className="flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-[11px] font-medium text-slate-300 hover:bg-white/[0.05]">
                <RotateCcw size={14} />
                <span className="hidden sm:inline">Validate</span>
              </button>

              <button className="flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-[11px] font-medium text-slate-300 hover:bg-white/[0.05]">
                <Save size={14} />
                <span className="hidden sm:inline">Save</span>
              </button>

              <button className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-[11px] font-semibold text-white shadow-lg shadow-blue-600/15 hover:bg-blue-500">
                <Play size={13} fill="currentColor" />
                Run
              </button>
            </div>
          </div>
        )}

        {/* PAGE CONTENT */}
        <main
          className={`min-h-0 flex-1 ${
            activePage === "Workflow Studio"
              ? "overflow-hidden"
              : "overflow-y-auto"
          }`}
        >
          {/* AUDIO ANALYZER */}
          <div
            className={
              activePage === "Audio Intelligence"
                ? "block"
                : "hidden"
            }
          >
            <AudioAnalyzer />
          </div>

          {/* WORKFLOW STUDIO */}
          {activePage === "Workflow Studio" && (
            <EditorPage />
          )}

          {/* EVENT RADAR */}
          {activePage === "Event Radar" && (
            <AudioRadar />
          )}

          {/* VIDEO SOURCES */}
          {activePage === "Video Sources" && (
            <VideoSources />
          )}

          {/* VIDEO INTELLIGENCE */}
          {activePage === "Video Intelligence" && (
            <VideoIntelligence />
          )}

          {/* LIVE MONITORING */}
          {activePage === "Live Monitoring" && (
            <LiveMonitoring />
          )}

          {/* OTHER PAGES */}
          {![
            "Workflow Studio",
            "Audio Intelligence",
            "Event Radar",
            "Video Sources",
            "Video Intelligence",
            "Live Monitoring",
          ].includes(activePage) && (
            <div className="flex h-full items-center justify-center p-6">
              <div className="max-w-sm text-center">
                <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-500/10 text-blue-400">
                  <Workflow size={25} />
                </div>

                <h3 className="text-lg font-semibold">
                  {activePage}
                </h3>

                <p className="mt-2 text-sm text-slate-500">
                  This module will be implemented in the next development step.
                </p>

                <button
                  onClick={() => setActivePage("Workflow Studio")}
                  className="mt-5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500"
                >
                  Return to Workflow Studio
                </button>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
