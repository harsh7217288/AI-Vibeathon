
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "./index.css";
import App from "./App";

import { VideoLibraryProvider } from "./features/video/VideoLibraryContext";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <VideoLibraryProvider>
      <App />
    </VideoLibraryProvider>
  </StrictMode>
);
