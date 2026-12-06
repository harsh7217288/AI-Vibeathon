
import { useRef, useState, type DragEvent } from "react";
import {
  Upload,
  Video,
  FileVideo,
  Trash2,
  Play,
  Clock3,
  HardDrive,
  Film,
  X,
  CheckCircle2,
} from "lucide-react";

import { useVideoLibrary } from "./VideoLibraryContext";

const MAX_SIZE = 500 * 1024 * 1024;
const ALLOWED_FORMATS = ["mp4", "mov", "webm"];

function formatSize(bytes: number) {
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDuration(seconds: number) {
  if (!seconds || !Number.isFinite(seconds)) return "Duration pending";

  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = Math.floor(seconds % 60);

  return `${minutes}:${String(remainingSeconds).padStart(2, "0")}`;
}

export default function VideoSources() {
  const {
    videos,
    selectedVideo,
    selectedVideoId,
    addVideo,
    removeVideo,
    selectVideo,
    updateDuration,
  } = useVideoLibrary();

  const fileInputRef = useRef<HTMLInputElement>(null);

  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [previewPlaying, setPreviewPlaying] = useState(false);

  const handleFiles = (files: FileList | File[]) => {
    setError("");

    Array.from(files).forEach((file) => {
      const extension = file.name.split(".").pop()?.toLowerCase();

      if (!extension || !ALLOWED_FORMATS.includes(extension)) {
        setError(`${file.name}: Unsupported format. Use MP4, MOV or WEBM.`);
        return;
      }

      if (file.size > MAX_SIZE) {
        setError(`${file.name}: File exceeds the 500 MB limit.`);
        return;
      }

      addVideo(file);
    });

    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);

    if (event.dataTransfer.files.length) {
      handleFiles(event.dataTransfer.files);
    }
  };

  const handleDelete = (id: string) => {
    removeVideo(id);
    setPreviewPlaying(false);
  };

  return (
    <div className="space-y-6 p-4 md:p-7 text-white">
      {/* HEADER */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-blue-400 text-xs font-semibold uppercase tracking-[0.2em]">
            <Video size={15} />
            Video Management
          </div>

          <h1 className="text-2xl font-bold mt-2">Video Sources</h1>

          <p className="text-sm text-slate-400 mt-1">
            Upload and manage video footage for intelligence analysis.
          </p>
        </div>

        <button
          onClick={() => fileInputRef.current?.click()}
          className="flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-xs font-semibold hover:bg-blue-500"
        >
          <Upload size={15} />
          Upload Video
        </button>
      </div>

      {/* SUMMARY */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="rounded-xl border border-white/10 bg-[#0D1522] p-4">
          <div className="flex justify-between items-center">
            <span className="text-xs text-slate-400">Total Videos</span>
            <Film size={17} className="text-blue-400" />
          </div>
          <p className="text-2xl font-bold mt-3">{videos.length}</p>
        </div>

        <div className="rounded-xl border border-white/10 bg-[#0D1522] p-4">
          <div className="flex justify-between items-center">
            <span className="text-xs text-slate-400">Total Storage</span>
            <HardDrive size={17} className="text-purple-400" />
          </div>
          <p className="text-2xl font-bold mt-3">
            {formatSize(videos.reduce((sum, video) => sum + video.size, 0))}
          </p>
        </div>

        <div className="rounded-xl border border-white/10 bg-[#0D1522] p-4">
          <div className="flex justify-between items-center">
            <span className="text-xs text-slate-400">Active Selection</span>
            <CheckCircle2 size={17} className="text-emerald-400" />
          </div>
          <p className="text-2xl font-bold mt-3">
            {selectedVideo ? "1" : "0"}
          </p>
        </div>
      </div>

      {/* UPLOAD AREA */}
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget as Node)) {
            setDragging(false);
          }
        }}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`cursor-pointer rounded-2xl border-2 border-dashed p-8 md:p-12 text-center transition ${
          dragging
            ? "border-blue-400 bg-blue-500/10"
            : "border-white/10 bg-[#0D1522] hover:border-blue-500/40"
        }`}
      >
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-500/10 text-blue-400">
          <Upload size={26} />
        </div>

        <h3 className="mt-5 text-base font-semibold">
          Drag and drop video files here
        </h3>

        <p className="mt-2 text-xs text-slate-500">
          or click to browse files from your device
        </p>

        <div className="mt-5 flex flex-wrap justify-center gap-2">
          {["MP4", "MOV", "WEBM"].map((format) => (
            <span
              key={format}
              className="rounded-md border border-white/10 bg-white/[0.03] px-3 py-1 text-[10px] text-slate-400"
            >
              {format}
            </span>
          ))}
        </div>

        <p className="mt-4 text-[10px] text-slate-600">
          Maximum file size: 500 MB
        </p>

        <input
          ref={fileInputRef}
          type="file"
          accept="video/mp4,video/quicktime,video/webm"
          multiple
          className="hidden"
          onChange={(event) => {
            if (event.target.files) handleFiles(event.target.files);
          }}
        />
      </div>

      {error && (
        <div className="flex items-start justify-between gap-3 rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-xs text-red-300">
          <span>{error}</span>
          <button onClick={() => setError("")}>
            <X size={15} />
          </button>
        </div>
      )}

      {/* VIDEO LIBRARY */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-base font-semibold">Video Library</h2>
            <p className="text-xs text-slate-500 mt-1">
              {videos.length} video{videos.length === 1 ? "" : "s"} available
            </p>
          </div>
        </div>

        {videos.length === 0 ? (
          <div className="rounded-xl border border-white/10 bg-[#0D1522] p-10 text-center">
            <FileVideo size={30} className="mx-auto text-slate-600" />
            <p className="mt-3 text-sm font-medium text-slate-300">
              No videos uploaded yet
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Upload your first video to begin analysis.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {videos.map((video) => (
              <div
                key={video.id}
                className={`overflow-hidden rounded-xl border transition ${
                  selectedVideoId === video.id
                    ? "border-blue-500/50 bg-blue-500/[0.04]"
                    : "border-white/10 bg-[#0D1522]"
                }`}
              >
                <div className="relative aspect-video bg-black">
                  <video
                    src={video.url}
                    className="h-full w-full object-contain"
                    preload="metadata"
                    onLoadedMetadata={(event) => {
                      const actualDuration = event.currentTarget.duration;
                      if (Number.isFinite(actualDuration)) {
                        updateDuration(video.id, actualDuration);
                      }
                    }}
                  />

                  {selectedVideoId === video.id && (
                    <span className="absolute top-3 left-3 rounded-md bg-blue-500 px-2 py-1 text-[9px] font-bold text-white">
                      SELECTED
                    </span>
                  )}

                  <span className="absolute bottom-3 right-3 rounded bg-black/70 px-2 py-1 text-[10px]">
                    {formatDuration(video.duration)}
                  </span>
                </div>

                <div className="p-4">
                  <h3 className="truncate text-sm font-semibold">
                    {video.name}
                  </h3>

                  <div className="mt-3 flex items-center justify-between text-[10px] text-slate-500">
                    <span>{video.format}</span>
                    <span>{formatSize(video.size)}</span>
                  </div>

                  <div className="mt-4 flex gap-2">
                    <button
                      onClick={() => {
                        selectVideo(video.id);
                        setPreviewPlaying(false);
                      }}
                      className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-blue-600/15 px-3 py-2 text-xs font-semibold text-blue-400 hover:bg-blue-600/25"
                    >
                      <Play size={13} />
                      Select Video
                    </button>

                    <button
                      onClick={() => handleDelete(video.id)}
                      className="rounded-lg border border-white/10 px-3 py-2 text-slate-400 hover:border-red-500/30 hover:text-red-400"
                      title="Delete video"
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* SELECTED VIDEO PREVIEW */}
      {selectedVideo && (
        <div className="rounded-xl border border-white/10 bg-[#0D1522] p-4">
          <div className="flex items-center justify-between gap-3 mb-4">
            <div className="min-w-0">
              <h3 className="text-sm font-semibold">Selected Video Preview</h3>
              <p className="text-xs text-slate-500 mt-1 truncate">
                {selectedVideo.name}
              </p>
            </div>
            <button
              onClick={() => selectVideo(null)}
              className="text-slate-500 hover:text-white"
              title="Clear selection"
            >
              <X size={17} />
            </button>
          </div>

          <video
            key={selectedVideo.id}
            src={selectedVideo.url}
            controls
            className="max-h-[450px] w-full rounded-lg bg-black"
            onPlay={() => setPreviewPlaying(true)}
            onPause={() => setPreviewPlaying(false)}
            onLoadedMetadata={(event) => {
              const actualDuration = event.currentTarget.duration;
              if (Number.isFinite(actualDuration)) {
                updateDuration(selectedVideo.id, actualDuration);
              }
            }}
          />

          <div className="mt-3 flex flex-wrap items-center gap-4 text-[10px] text-slate-500">
            <span className="flex items-center gap-1.5">
              <Clock3 size={12} />
              {formatDuration(selectedVideo.duration)}
            </span>
            <span className="flex items-center gap-1.5">
              <HardDrive size={12} />
              {formatSize(selectedVideo.size)}
            </span>
            <span className="flex items-center gap-1.5">
              <Video size={12} />
              {selectedVideo.format}
            </span>
            {previewPlaying && (
              <span className="text-emerald-400">Preview playing</span>
            )}
          </div>
        </div>
      )}

      <p className="text-[10px] text-slate-600">
        Videos are currently stored in browser memory for this session.
        Refreshing the page will clear the uploaded video library.
      </p>
    </div>
  );
}
