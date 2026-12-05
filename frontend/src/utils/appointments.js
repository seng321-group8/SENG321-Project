// Shared appointment helpers for the student (#95) and advisor (#96) screens.
// Rules follow docs/srs.md: one active appointment (FR-26) and the 30-minute cancellation lock (FR-29, D-18).

export const ACTIVE_STATUSES = ["REQUESTED", "CONFIRMED"];
export const CANCEL_LOCK_MINUTES = 30;
export const MIN_REASON_LENGTH = 5; // openapi.yaml ReasonInput.minLength
export const MAX_REASON_LENGTH = 500;

export const STATUS_LABEL = {
  REQUESTED: "REQUESTED",
  CONFIRMED: "CONFIRMED",
  REJECTED: "REJECTED",
  CANCELLED: "CANCELLED",
  COMPLETED: "COMPLETED",
  NO_SHOW: "NO-SHOW",
};

// Badge colours from the shared palette in frontend/README.md.
export const STATUS_BADGE = {
  REQUESTED: "badge--warning",
  CONFIRMED: "badge--success",
  REJECTED: "badge--danger",
  CANCELLED: "badge--danger",
  COMPLETED: "badge--neutral",
  NO_SHOW: "badge--neutral",
};

export const MEETING_TYPE_LABEL = { online: "Online", in_person: "In-person" };

export const WEEKDAYS = [
  { value: 1, label: "Monday", short: "Mon" },
  { value: 2, label: "Tuesday", short: "Tue" },
  { value: 3, label: "Wednesday", short: "Wed" },
  { value: 4, label: "Thursday", short: "Thu" },
  { value: 5, label: "Friday", short: "Fri" },
  { value: 6, label: "Saturday", short: "Sat" },
  { value: 7, label: "Sunday", short: "Sun" },
];

const TIME_ZONE = "Europe/Istanbul";

function toDate(value) {
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function dayKey(date) {
  return date.toLocaleDateString("en-CA", { timeZone: TIME_ZONE });
}

export function formatTime(value) {
  const date = toDate(value);
  if (!date) return "-";
  return date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: TIME_ZONE });
}

export function formatDay(value, now = new Date()) {
  const date = toDate(value);
  if (!date) return "-";
  if (dayKey(date) === dayKey(now)) return "Today";
  return date.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: TIME_ZONE });
}

// "Wed, Nov 25 • 14:00 - 14:30"
export function formatSlot(startAt, endAt, now = new Date()) {
  return `${formatDay(startAt, now)} • ${formatTime(startAt)} - ${formatTime(endAt)}`;
}

// "Sunday, 23 November, 22:00"
export function formatLongDateTime(value) {
  const date = toDate(value);
  if (!date) return "-";
  const day = date.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: TIME_ZONE });
  return `${day}, ${formatTime(date)}`;
}

export function isActive(appointment) {
  return ACTIVE_STATUSES.includes(appointment?.status);
}

// True when the appointment starts in 30 minutes or less: neither side can cancel (FR-29, QM-03).
export function isCancelLocked(appointment, now = Date.now()) {
  const start = toDate(appointment?.startAt);
  if (!start) return false;
  return start.getTime() - now <= CANCEL_LOCK_MINUTES * 60 * 1000;
}

// Outcome (COMPLETED / NO_SHOW) can be marked only after the meeting has ended.
export function hasEnded(appointment, now = Date.now()) {
  const end = toDate(appointment?.endAt);
  return Boolean(end) && end.getTime() <= now;
}

export function sortByStart(list, direction = 1) {
  return [...list].sort((a, b) => direction * (new Date(a.startAt) - new Date(b.startAt)));
}

export function validateReason(value) {
  const text = (value || "").trim();
  if (text.length < MIN_REASON_LENGTH) return `Please write at least ${MIN_REASON_LENGTH} characters.`;
  if (text.length > MAX_REASON_LENGTH) return `Please write at most ${MAX_REASON_LENGTH} characters.`;
  return "";
}

export function errorMessage(err, fallback) {
  if (err?.name === "AbortError") return "";
  return err?.message || fallback;
}

export function downloadBlob(blob, fileName) {
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

function minutes(time) {
  const [h, m] = (time || "").split(":").map(Number);
  return Number.isInteger(h) && Number.isInteger(m) ? h * 60 + m : NaN;
}

// Office hours are weekly rules in 30-minute steps (D-15, FR-23, openapi OfficeHourInput).
export function validateOfficeHour({ startTime, endTime }) {
  const start = minutes(startTime);
  const end = minutes(endTime);
  if (Number.isNaN(start) || Number.isNaN(end)) return "Enter a start and an end time.";
  if (start % 30 !== 0 || end % 30 !== 0) return "Times must start on the hour or half hour (for example 14:00 or 14:30).";
  if (end <= start) return "The end time must be after the start time.";
  return "";
}
