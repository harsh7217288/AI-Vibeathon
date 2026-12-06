
import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";

import type { VideoAsset } from "./video.types";

interface VideoLibraryContextType {
  videos: VideoAsset[];
  selectedVideoId: string | null;
  selectedVideo: VideoAsset | null;
  addVideo: (file: File) => void;
  removeVideo: (id: string) => void;
  selectVideo: (id: string | null) => void;
  updateDuration: (id: string, duration: number) => void;
}

const VideoLibraryContext =
  createContext<VideoLibraryContextType | undefined>(undefined);

export function VideoLibraryProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [videos, setVideos] = useState<VideoAsset[]>([]);
  const [selectedVideoId, setSelectedVideoId] =
    useState<string | null>(null);

  const videosRef = useRef<VideoAsset[]>([]);
  videosRef.current = videos;

  const selectedVideo =
    videos.find((video) => video.id === selectedVideoId) ?? null;

  const addVideo = (file: File) => {
    const url = URL.createObjectURL(file);

    const newVideo: VideoAsset = {
      id: crypto.randomUUID(),
      name: file.name,
      file,
      url,
      size: file.size,
      format: file.name.split(".").pop()?.toUpperCase() || "VIDEO",
      duration: 0,
      createdAt: Date.now(),
    };

    setVideos((previous) => [...previous, newVideo]);
    setSelectedVideoId(newVideo.id);
  };

  const removeVideo = (id: string) => {
    const video = videosRef.current.find((item) => item.id === id);

    if (video) {
      URL.revokeObjectURL(video.url);
    }

    setVideos((previous) =>
      previous.filter((item) => item.id !== id)
    );

    setSelectedVideoId((current) =>
      current === id ? null : current
    );
  };

  const selectVideo = (id: string | null) => {
    setSelectedVideoId(id);
  };

  const updateDuration = (id: string, duration: number) => {
    setVideos((previous) =>
      previous.map((video) =>
        video.id === id ? { ...video, duration } : video
      )
    );
  };

  useEffect(() => {
    return () => {
      videosRef.current.forEach((video) => {
        URL.revokeObjectURL(video.url);
      });
    };
  }, []);

  return (
    <VideoLibraryContext.Provider
      value={{
        videos,
        selectedVideoId,
        selectedVideo,
        addVideo,
        removeVideo,
        selectVideo,
        updateDuration,
      }}
    >
      {children}
    </VideoLibraryContext.Provider>
  );
}

export function useVideoLibrary() {
  const context = useContext(VideoLibraryContext);

  if (!context) {
    throw new Error(
      "useVideoLibrary must be used inside VideoLibraryProvider"
    );
  }

  return context;
}
