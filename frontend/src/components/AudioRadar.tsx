
import { useEffect, useState } from "react";

import {
  subscribeAudioEvents,
  subscribeAudioMonitorStatus,
} from "./audioEvents";

import type {
  AudioEvent,
  AudioMonitorStatus,
  EventBand,
} from "./audioEvents";

import "./AudioRadar.css";

const demoEvents: AudioEvent[] = [
  {
    id: "demo-1",
    title: "Unusual low-frequency sound",
    category: "Low-frequency activity",
    band: "LOW",
    severity: "MEDIUM",
    time: "14:32:08",
    frequency: "80–250 Hz",
    intensity: 68,
    description:
      "A simulated low-frequency audio event registered for demonstration.",
    x: 30,
    y: 35,
    source: "DEMO",
    createdAt: 5,
  },
  {
    id: "demo-2",
    title: "Sudden sound spike",
    category: "Acoustic intensity spike",
    band: "HIGH",
    severity: "HIGH",
    time: "14:31:42",
    frequency: "2–5 kHz",
    intensity: 91,
    description:
      "A simulated high-intensity audio spike. This is not a confirmed threat.",
    x: 67,
    y: 27,
    source: "DEMO",
    createdAt: 4,
  },
  {
    id: "demo-3",
    title: "Voice-like activity",
    category: "Voice activity",
    band: "MID",
    severity: "LOW",
    time: "14:30:19",
    frequency: "300 Hz–2 kHz",
    intensity: 42,
    description:
      "A simulated speech-like frequency activity event. No speech content is identified.",
    x: 72,
    y: 67,
    source: "DEMO",
    createdAt: 3,
  },
  {
    id: "demo-4",
    title: "High-frequency transient",
    category: "High-frequency activity",
    band: "HIGH",
    severity: "MEDIUM",
    time: "14:28:53",
    frequency: "5–8 kHz",
    intensity: 74,
    description:
      "A simulated short-duration high-frequency event.",
    x: 37,
    y: 73,
    source: "DEMO",
    createdAt: 2,
  },
  {
    id: "demo-5",
    title: "Background audio activity",
    category: "Ambient activity",
    band: "LOW",
    severity: "LOW",
    time: "14:26:11",
    frequency: "100–400 Hz",
    intensity: 28,
    description:
      "A simulated background audio event with relatively low intensity.",
    x: 50,
    y: 50,
    source: "DEMO",
    createdAt: 1,
  },
];

const bandClass: Record<EventBand, string> = {
  LOW: "radar-low",
  MID: "radar-mid",
  HIGH: "radar-high",
};

const severityClass = {
  LOW: "severity-low",
  MEDIUM: "severity-medium",
  HIGH: "severity-high",
};

export default function AudioRadar() {
  const [liveEvents, setLiveEvents] = useState<AudioEvent[]>([]);
  const [monitorStatus, setMonitorStatus] =
    useState<AudioMonitorStatus>("idle");

  const [selectedEvent, setSelectedEvent] =
    useState<AudioEvent>(demoEvents[1]);

  const [activeBand, setActiveBand] =
    useState<"ALL" | EventBand>("ALL");

  useEffect(() => {
    const unsubscribeEvents = subscribeAudioEvents((events) => {
      setLiveEvents(events);

      if (events.length > 0) {
        setSelectedEvent(events[0]);
      }
    });

    const unsubscribeStatus = subscribeAudioMonitorStatus(
      setMonitorStatus
    );

    return () => {
      unsubscribeEvents();
      unsubscribeStatus();
    };
  }, []);

  const allEvents = [...liveEvents, ...demoEvents];

  const filteredEvents = allEvents.filter(
    (event) =>
      activeBand === "ALL" || event.band === activeBand
  );

  const selectedVisibleEvent =
    filteredEvents.find(
      (event) => event.id === selectedEvent.id
    ) ?? filteredEvents[0] ?? selectedEvent;

  const highIntensityCount = allEvents.filter(
    (event) => event.severity === "HIGH"
  ).length;

  const statusLabel =
    monitorStatus === "listening"
      ? "LIVE MICROPHONE"
      : monitorStatus === "playing"
        ? "FILE ANALYSIS"
        : "STANDBY";

  const selectEvent = (event: AudioEvent) => {
    setSelectedEvent(event);
  };

  return (
    <main className="event-radar-page">
      <header className="radar-page-header">
        <div>
          <div className="radar-eyebrow">
            NEXUS VISION / AUDIO MONITORING
          </div>

          <h1>Audio Event Radar</h1>

          <p>
            Acoustic event visualisation and frequency activity monitoring
          </p>
        </div>

        <div className="radar-live-status">
          <span className="radar-status-dot" />
          {statusLabel}
        </div>
      </header>

      <section className="radar-summary">
        <div className="radar-stat-card">
          <span>Total Events</span>

          <strong>
            {allEvents.length.toString().padStart(2, "0")}
          </strong>

          <small>
            {liveEvents.length} live · {demoEvents.length} demo
          </small>
        </div>

        <div className="radar-stat-card">
          <span>High Signal Level</span>

          <strong>
            {highIntensityCount.toString().padStart(2, "0")}
          </strong>

          <small>High-intensity signals</small>
        </div>

        <div className="radar-stat-card">
          <span>Frequency Bands</span>

          <strong>03</strong>

          <small>Low / Mid / High</small>
        </div>

        <div className="radar-stat-card">
          <span>Monitoring Status</span>

          <strong className="standby-text">
            {monitorStatus === "idle"
              ? "STANDBY"
              : "ACTIVE"}
          </strong>

          <small>{statusLabel}</small>
        </div>
      </section>

      <section className="radar-main-grid">
        <div className="radar-panel radar-visual-panel">
          <div className="radar-panel-heading">
            <div>
              <span className="radar-section-label">
                LIVE VISUALISATION
              </span>

              <h2>Acoustic Activity Map</h2>
            </div>

            <span className="demo-tag">
              {liveEvents.length > 0
                ? "LIVE + DEMO DATA"
                : "DEMO DATA"}
            </span>
          </div>

          <div className="radar-stage">
            <div className="radar-circle">
              <div className="radar-ring radar-ring-one" />
              <div className="radar-ring radar-ring-two" />
              <div className="radar-ring radar-ring-three" />

              <div className="radar-crosshair radar-crosshair-horizontal" />
              <div className="radar-crosshair radar-crosshair-vertical" />

              <div className="radar-sweep" />

              <div className="radar-center">
                <span>N</span>
                <small>SCAN</small>
              </div>

              {allEvents.map((event) => (
                <button
                  key={event.id}
                  type="button"
                  title={event.title}
                  aria-label={`Select ${event.title}`}
                  className={`radar-marker ${bandClass[event.band]} ${
                    selectedVisibleEvent.id === event.id
                      ? "marker-selected"
                      : ""
                  }`}
                  style={{
                    left: `${event.x}%`,
                    top: `${event.y}%`,
                  }}
                  onClick={() => selectEvent(event)}
                >
                  <span />
                </button>
              ))}
            </div>

            <span className="radar-axis radar-axis-top">N</span>
            <span className="radar-axis radar-axis-right">E</span>
            <span className="radar-axis radar-axis-bottom">S</span>
            <span className="radar-axis radar-axis-left">W</span>
          </div>

          <div className="radar-legend">
            <span>
              <i className="legend-dot radar-low" />
              Low frequency
            </span>

            <span>
              <i className="legend-dot radar-mid" />
              Mid frequency
            </span>

            <span>
              <i className="legend-dot radar-high" />
              High frequency
            </span>
          </div>

          <p className="radar-disclaimer">
            Marker positions are illustrative, not physical sound
            direction or distance. Live markers represent detected
            acoustic activity, not confirmed incidents.
          </p>
        </div>

        <aside className="radar-panel radar-detail-panel">
          <div className="radar-panel-heading">
            <div>
              <span className="radar-section-label">
                EVENT INSPECTION
              </span>

              <h2>Selected Event</h2>
            </div>

            <span className="event-id">
              #{selectedVisibleEvent.id.slice(-6).toUpperCase()}
            </span>
          </div>

          <div className="selected-event-card">
            <div className="selected-event-top">
              <span
                className={`event-band ${
                  bandClass[selectedVisibleEvent.band]
                }`}
              >
                {selectedVisibleEvent.band} BAND
              </span>

              <span
                className={`event-severity ${
                  severityClass[selectedVisibleEvent.severity]
                }`}
              >
                {selectedVisibleEvent.severity} SIGNAL
              </span>
            </div>

            <h3>{selectedVisibleEvent.title}</h3>

            <p>{selectedVisibleEvent.description}</p>
          </div>

          <div className="event-detail-list">
            <div>
              <span>Category</span>
              <strong>{selectedVisibleEvent.category}</strong>
            </div>

            <div>
              <span>Timestamp</span>
              <strong>{selectedVisibleEvent.time}</strong>
            </div>

            <div>
              <span>Frequency</span>
              <strong>{selectedVisibleEvent.frequency}</strong>
            </div>

            <div>
              <span>Signal Intensity</span>
              <strong>{selectedVisibleEvent.intensity}%</strong>
            </div>

            <div>
              <span>Input Source</span>
              <strong>{selectedVisibleEvent.source}</strong>
            </div>
          </div>

          <div className="intensity-section">
            <div className="intensity-heading">
              <span>Relative Intensity</span>

              <strong>{selectedVisibleEvent.intensity}%</strong>
            </div>

            <div className="intensity-track">
              <div
                style={{
                  width: `${selectedVisibleEvent.intensity}%`,
                }}
              />
            </div>
          </div>

          <div className="radar-review-note">
            <span>OPERATOR REVIEW</span>

            <p>
              Review the associated audio evidence before taking action.
              Signal intensity is not a threat classification.
            </p>
          </div>
        </aside>
      </section>

      <section className="radar-panel radar-timeline-panel">
        <div className="radar-panel-heading timeline-heading">
          <div>
            <span className="radar-section-label">
              RECENT ACTIVITY
            </span>

            <h2>Event Timeline</h2>
          </div>

          <div className="timeline-filters">
            {(["ALL", "LOW", "MID", "HIGH"] as const).map(
              (band) => (
                <button
                  type="button"
                  key={band}
                  className={
                    activeBand === band ? "filter-active" : ""
                  }
                  onClick={() => setActiveBand(band)}
                >
                  {band}
                </button>
              )
            )}
          </div>
        </div>

        <div className="radar-event-list">
          {filteredEvents.map((event) => (
            <button
              type="button"
              key={event.id}
              className={`radar-event-row ${
                selectedVisibleEvent.id === event.id
                  ? "event-row-selected"
                  : ""
              }`}
              onClick={() => selectEvent(event)}
            >
              <span
                className={`timeline-event-dot ${
                  bandClass[event.band]
                }`}
              />

              <span className="timeline-event-info">
                <strong>{event.title}</strong>

                <small>
                  {event.category} · {event.source}
                </small>
              </span>

              <span className="timeline-event-time">
                {event.time}
              </span>

              <span
                className={`timeline-event-severity ${
                  severityClass[event.severity]
                }`}
              >
                {event.severity}
              </span>

              <span className="timeline-event-arrow">›</span>
            </button>
          ))}

          {filteredEvents.length === 0 && (
            <div className="timeline-empty">
              No events in this frequency band.
            </div>
          )}
        </div>
      </section>

      <footer className="radar-footer">
        <span>NEXUS VISION / EVENT RADAR</span>

        <span>
          Live acoustic signal events · Demo records · No threat
          classification
        </span>
      </footer>
    </main>
  );
}
