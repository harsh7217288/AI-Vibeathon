
export type EventBand = "LOW" | "MID" | "HIGH";
export type EventSeverity = "LOW" | "MEDIUM" | "HIGH";
export type AudioSource = "LIVE" | "FILE" | "DEMO";
export type AudioMonitorStatus = "idle" | "listening" | "playing";

export type AudioEvent = {
  id: string;
  title: string;
  category: string;
  band: EventBand;
  severity: EventSeverity;
  time: string;
  frequency: string;
  intensity: number;
  description: string;
  x: number;
  y: number;
  source: AudioSource;
  createdAt: number;
};

type AudioEventInput = Omit<AudioEvent, "id" | "x" | "y" | "createdAt">;

const MAX_EVENTS = 50;

let events: AudioEvent[] = [];
let monitorStatus: AudioMonitorStatus = "idle";

const eventListeners = new Set<(events: AudioEvent[]) => void>();
const statusListeners = new Set<
  (status: AudioMonitorStatus) => void
>();

export function publishAudioEvent(input: AudioEventInput) {
  const now = Date.now();

  const event: AudioEvent = {
    ...input,
    id: `audio-${now}-${Math.random().toString(36).slice(2, 7)}`,
    createdAt: now,

    // These coordinates are for visual placement only.
    // They do not represent the physical direction of sound.
    x: 20 + ((events.length * 23 + 17) % 60),
    y: 20 + ((events.length * 31 + 29) % 60),
  };

  events = [event, ...events].slice(0, MAX_EVENTS);

  eventListeners.forEach((listener) => {
    listener([...events]);
  });
}

export function subscribeAudioEvents(
  listener: (events: AudioEvent[]) => void
) {
  eventListeners.add(listener);
  listener([...events]);

  return () => {
    eventListeners.delete(listener);
  };
}

export function setAudioMonitorStatus(
  status: AudioMonitorStatus
) {
  monitorStatus = status;

  statusListeners.forEach((listener) => {
    listener(status);
  });
}

export function subscribeAudioMonitorStatus(
  listener: (status: AudioMonitorStatus) => void
) {
  statusListeners.add(listener);
  listener(monitorStatus);

  return () => {
    statusListeners.delete(listener);
  };
}
