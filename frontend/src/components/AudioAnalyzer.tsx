
import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

import type { ChangeEvent } from "react";
import {
  publishAudioEvent,
  setAudioMonitorStatus,
} from "./audioEvents";

import "./AudioAnalyzer.css";

type AudioStatus = "idle" | "listening" | "playing" | "error";

export default function AudioAnalyzer() {
  const waveformRef = useRef<HTMLCanvasElement>(null);
  const spectrumRef = useRef<HTMLCanvasElement>(null);

  const contextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const sourceRef = useRef<AudioNode | null>(null);
  const animationRef = useRef<number>(0);
  const audioRef = useRef<HTMLAudioElement>(null);
  const fileUrlRef = useRef<string | null>(null);

  const inputTypeRef = useRef<"LIVE" | "FILE">("LIVE");
  const wasAboveThresholdRef = useRef(false);
  const lastEventTimeRef = useRef(0);

  const [status, setStatus] = useState<AudioStatus>("idle");
  const [error, setError] = useState("");
  const [fileName, setFileName] = useState("");
  const [volume, setVolume] = useState(0);
  const [dominantFrequency, setDominantFrequency] = useState(0);

  const stopAudio = useCallback(() => {
    cancelAnimationFrame(animationRef.current);

    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;

    sourceRef.current?.disconnect();
    sourceRef.current = null;

    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.removeAttribute("src");
      audioRef.current.load();
    }

    if (contextRef.current) {
      void contextRef.current.close();
    }

    contextRef.current = null;
    analyserRef.current = null;

    if (fileUrlRef.current) {
      URL.revokeObjectURL(fileUrlRef.current);
      fileUrlRef.current = null;
    }

    wasAboveThresholdRef.current = false;

    setStatus("idle");
    setAudioMonitorStatus("idle");
    setVolume(0);
    setDominantFrequency(0);
  }, []);

  const drawVisualizations = useCallback(() => {
    const analyser = analyserRef.current;
    const waveformCanvas = waveformRef.current;
    const spectrumCanvas = spectrumRef.current;

    if (!analyser || !waveformCanvas || !spectrumCanvas) return;

    const waveCtx = waveformCanvas.getContext("2d");
    const spectrumCtx = spectrumCanvas.getContext("2d");

    if (!waveCtx || !spectrumCtx) return;

    const bufferLength = analyser.fftSize;
    const timeData = new Uint8Array(bufferLength);
    const frequencyData = new Uint8Array(analyser.frequencyBinCount);

    const draw = () => {
      animationRef.current = requestAnimationFrame(draw);

      analyser.getByteTimeDomainData(timeData);
      analyser.getByteFrequencyData(frequencyData);

      // WAVEFORM
      const waveWidth = waveformCanvas.width;
      const waveHeight = waveformCanvas.height;

      waveCtx.clearRect(0, 0, waveWidth, waveHeight);

      waveCtx.strokeStyle = "#23344b";
      waveCtx.lineWidth = 1;

      for (let y = 0; y < waveHeight; y += 35) {
        waveCtx.beginPath();
        waveCtx.moveTo(0, y);
        waveCtx.lineTo(waveWidth, y);
        waveCtx.stroke();
      }

      waveCtx.beginPath();
      waveCtx.lineWidth = 2;
      waveCtx.strokeStyle = "#38bdf8";

      const sliceWidth = waveWidth / bufferLength;
      let x = 0;

      let sumSquares = 0;
      let peakAmplitude = 0;

      for (let i = 0; i < bufferLength; i++) {
        const normalized = (timeData[i] - 128) / 128;
        const y = ((normalized + 1) * waveHeight) / 2;

        sumSquares += normalized * normalized;
        peakAmplitude = Math.max(peakAmplitude, Math.abs(normalized));

        if (i === 0) waveCtx.moveTo(x, y);
        else waveCtx.lineTo(x, y);

        x += sliceWidth;
      }

      waveCtx.stroke();

      // MEASURE SIGNAL INTENSITY
      const rms = Math.sqrt(sumSquares / bufferLength);
      const currentVolume = Math.min(100, Math.round(rms * 100));
      const peakPercent = Math.min(100, Math.round(peakAmplitude * 100));

      setVolume((previous) =>
        previous === currentVolume ? previous : currentVolume
      );

      // FREQUENCY SPECTRUM
      const spectrumWidth = spectrumCanvas.width;
      const spectrumHeight = spectrumCanvas.height;

      spectrumCtx.clearRect(0, 0, spectrumWidth, spectrumHeight);

      const bars = 72;
      const step = Math.max(1, Math.floor(frequencyData.length / bars));

      const barGap = 3;
      const barWidth = spectrumWidth / bars - barGap;

      let maxValue = 0;
      let maxIndex = 0;

      for (let i = 1; i < frequencyData.length; i++) {
        const value = frequencyData[i];

        if (value > maxValue) {
          maxValue = value;
          maxIndex = i;
        }
      }

      const sampleRate = contextRef.current?.sampleRate ?? 44100;

      const frequency = Math.round(
        (maxIndex * sampleRate) / analyser.fftSize
      );

      setDominantFrequency((previous) =>
        previous === frequency ? previous : frequency
      );

      const gradient = spectrumCtx.createLinearGradient(
        0,
        spectrumHeight,
        0,
        0
      );

      gradient.addColorStop(0, "#2563eb");
      gradient.addColorStop(0.55, "#06b6d4");
      gradient.addColorStop(1, "#2dd4bf");

      for (let i = 0; i < bars; i++) {
        const dataIndex = i * step;
        const value = frequencyData[dataIndex] ?? 0;

        const barHeight = (value / 255) * spectrumHeight;
        const xPosition = i * (barWidth + barGap);
        const yPosition = spectrumHeight - barHeight;

        spectrumCtx.fillStyle = gradient;
        spectrumCtx.beginPath();

        spectrumCtx.roundRect(
          xPosition,
          yPosition,
          Math.max(1, barWidth),
          Math.max(2, barHeight),
          3
        );

        spectrumCtx.fill();
      }

      // ACOUSTIC TRANSIENT DETECTION
      // These are signal-level events, not semantic sound recognition.
      const isTransient = currentVolume >= 8 && peakPercent >= 25;

      if (isTransient && !wasAboveThresholdRef.current) {
        const now = Date.now();

        // Prevent repeated events from one continuous loud sound.
        if (now - lastEventTimeRef.current >= 1200) {
          const band =
            frequency < 300
              ? "LOW"
              : frequency < 2000
                ? "MID"
                : "HIGH";

          const severity =
            peakPercent >= 70
              ? "HIGH"
              : peakPercent >= 45
                ? "MEDIUM"
                : "LOW";

          publishAudioEvent({
            title: "Acoustic intensity spike",
            category: "Acoustic transient",
            band,
            severity,
            time: new Date().toLocaleTimeString(),
            frequency: `${frequency} Hz`,
            intensity: peakPercent,
            description:
              "A short-duration acoustic intensity spike was measured. " +
              "This signal does not identify the sound source or establish a threat.",
            source: inputTypeRef.current,
          });

          lastEventTimeRef.current = now;
        }
      }

      wasAboveThresholdRef.current = isTransient;
    };

    draw();
  }, []);

  const startMicrophone = async () => {
    try {
      stopAudio();

      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error(
          "Microphone access is unavailable in this browser."
        );
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: false,
        },
      });

      streamRef.current = stream;
      inputTypeRef.current = "LIVE";

      const audioContext = new AudioContext();
      const analyser = audioContext.createAnalyser();

      analyser.fftSize = 2048;
      analyser.smoothingTimeConstant = 0.8;

      const source = audioContext.createMediaStreamSource(stream);

      source.connect(analyser);

      contextRef.current = audioContext;
      analyserRef.current = analyser;
      sourceRef.current = source;

      await audioContext.resume();

      setStatus("listening");
      setAudioMonitorStatus("listening");
      setError("");

      drawVisualizations();
    } catch (err) {
      setStatus("error");
      setAudioMonitorStatus("idle");

      setError(
        err instanceof Error
          ? err.message
          : "Microphone access failed."
      );
    }
  };

  const handleFileUpload = (
    event: ChangeEvent<HTMLInputElement>
  ) => {
    const file = event.target.files?.[0];

    if (!file) return;

    if (!file.type.startsWith("audio/")) {
      setError("Please select a valid audio file.");
      return;
    }

    stopAudio();

    const url = URL.createObjectURL(file);

    fileUrlRef.current = url;
    setFileName(file.name);
    setError("");

    if (audioRef.current) {
      audioRef.current.src = url;
    }

    event.target.value = "";
  };

  const playUploadedAudio = async () => {
    if (!audioRef.current || !fileUrlRef.current) return;

    try {
      if (!contextRef.current) {
        const audioContext = new AudioContext();
        const analyser = audioContext.createAnalyser();

        analyser.fftSize = 2048;
        analyser.smoothingTimeConstant = 0.8;

        const source = audioContext.createMediaElementSource(
          audioRef.current
        );

        source.connect(analyser);
        analyser.connect(audioContext.destination);

        contextRef.current = audioContext;
        analyserRef.current = analyser;
        sourceRef.current = source;
      }

      inputTypeRef.current = "FILE";
      wasAboveThresholdRef.current = false;

      await contextRef.current.resume();
      await audioRef.current.play();

      setStatus("playing");
      setAudioMonitorStatus("playing");
      setError("");

      drawVisualizations();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to play audio."
      );
    }
  };

  useEffect(() => {
    const audio = audioRef.current;

    const handleEnded = () => {
      cancelAnimationFrame(animationRef.current);
      setStatus("idle");
      setAudioMonitorStatus("idle");
      setVolume(0);
      setDominantFrequency(0);
    };

    audio?.addEventListener("ended", handleEnded);

    return () => {
      audio?.removeEventListener("ended", handleEnded);

      cancelAnimationFrame(animationRef.current);

      streamRef.current?.getTracks().forEach((track) => {
        track.stop();
      });

      if (contextRef.current) {
        void contextRef.current.close();
      }

      if (fileUrlRef.current) {
        URL.revokeObjectURL(fileUrlRef.current);
      }

      setAudioMonitorStatus("idle");
    };
  }, []);

  return (
    <section className="audio-intelligence">
      <div className="audio-heading">
        <div>
          <span className="audio-eyebrow">
            NEXUS VISION / ANALYTICS
          </span>

          <h2>Audio Intelligence</h2>

          <p>
            Live acoustic signal monitoring and frequency analysis
          </p>
        </div>

        <div className={`audio-status ${status}`}>
          <span className="status-dot" />

          {status === "listening"
            ? "Microphone Active"
            : status === "playing"
              ? "Audio Processing"
              : status === "error"
                ? "Input Error"
                : "Standby"}
        </div>
      </div>

      <div className="audio-input-panel">
        <div>
          <span className="panel-label">
            AUDIO INPUT SOURCE
          </span>

          <h3>Choose an input source</h3>

          <p>
            Use an authorised microphone or upload a recording.
          </p>
        </div>

        <div className="audio-actions">
          <button
            className="audio-primary"
            onClick={startMicrophone}
          >
            ● Start Microphone
          </button>

          <label className="audio-upload">
            + Upload Audio

            <input
              type="file"
              accept="audio/*"
              onChange={handleFileUpload}
              hidden
            />
          </label>

          <button
            className="audio-stop"
            onClick={stopAudio}
          >
            ■ Stop
          </button>
        </div>

        {fileName && (
          <div className="audio-file">
            <span>♫ {fileName}</span>

            <button onClick={playUploadedAudio}>
              ▶ Play & Analyse
            </button>
          </div>
        )}

        <audio
          ref={audioRef}
          controls
          className="audio-player"
        />
      </div>

      {error && (
        <div className="audio-error">
          {error}
        </div>
      )}

      <div className="audio-metrics">
        <div className="audio-metric">
          <span>Signal Intensity</span>

          <strong>{volume}%</strong>

          <div className="metric-track">
            <div style={{ width: `${volume}%` }} />
          </div>
        </div>

        <div className="audio-metric">
          <span>Dominant Frequency</span>

          <strong>
            {dominantFrequency} <small>Hz</small>
          </strong>
        </div>

        <div className="audio-metric">
          <span>Analysis Mode</span>

          <strong>
            {status === "listening"
              ? "LIVE"
              : status === "playing"
                ? "FILE"
                : "IDLE"}
          </strong>
        </div>
      </div>

      <div className="audio-visual-card">
        <div className="visual-header">
          <div>
            <span className="panel-label">
              01 / TIME DOMAIN
            </span>

            <h3>Live Audio Waveform</h3>
          </div>

          <span className="visual-unit">
            AMPLITUDE
          </span>
        </div>

        <canvas
          ref={waveformRef}
          width={1000}
          height={180}
          className="audio-canvas"
        />

        <div className="visual-footer">
          <span>LOW AMPLITUDE</span>
          <span>TIME →</span>
          <span>HIGH AMPLITUDE</span>
        </div>
      </div>

      <div className="audio-visual-card">
        <div className="visual-header">
          <div>
            <span className="panel-label">
              02 / FREQUENCY DOMAIN
            </span>

            <h3>Frequency Spectrum</h3>
          </div>

          <span className="visual-unit">
            FFT ANALYSIS
          </span>
        </div>

        <canvas
          ref={spectrumRef}
          width={1000}
          height={230}
          className="audio-canvas"
        />

        <div className="frequency-labels">
          <span>LOW FREQUENCY</span>
          <span>MID FREQUENCY</span>
          <span>HIGH FREQUENCY</span>
        </div>
      </div>

      <div className="audio-disclaimer">
        <span>ⓘ</span>

        Acoustic intensity spikes are based on signal amplitude.
        They do not independently identify sounds, speakers,
        words, emotions or threats.
      </div>
    </section>
  );
}
