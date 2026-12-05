import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ApiError } from "../api/client.js";
import {
  cancelAppointment,
  downloadAppointmentCalendar,
  getMyAdvisor,
  listAppointments,
  listAvailableSlots,
  requestAppointment,
} from "../api/endpoints.js";
import {
  MAX_REASON_LENGTH,
  MEETING_TYPE_LABEL,
  STATUS_BADGE,
  STATUS_LABEL,
  downloadBlob,
  errorMessage,
  formatSlot,
  isActive,
  isCancelLocked,
  sortByStart,
  validateReason,
} from "../utils/appointments.js";

const slotKey = (slot) => `${slot.officeHourId}|${slot.startAt}`;

// Screen 4 in docs/ux/student-screens.md (FR-23 .. FR-29, US-15, US-17).
export default function StudentAppointmentsPage() {
  const [reloadKey, setReloadKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [advisor, setAdvisor] = useState(null);
  const [slots, setSlots] = useState([]);
  const [appointments, setAppointments] = useState([]);

  const [selectedSlot, setSelectedSlot] = useState("");
  const [meetingType, setMeetingType] = useState("in_person");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [message, setMessage] = useState("");

  const [cancelId, setCancelId] = useState(null);
  const [cancelReason, setCancelReason] = useState("");
  const [cancelError, setCancelError] = useState("");
  const [busyId, setBusyId] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setLoadError("");
      try {
        let assigned = null;
        try {
          assigned = (await getMyAdvisor(controller.signal))?.advisor || null;
        } catch (err) {
          if (!(err instanceof ApiError && err.status === 404)) throw err;
        }
        const [slotList, appointmentList] = await Promise.all([
          assigned ? listAvailableSlots(assigned.id, undefined, controller.signal) : [],
          listAppointments(undefined, controller.signal),
        ]);
        if (controller.signal.aborted) return;
        const freeSlots = Array.isArray(slotList) ? slotList : [];
        setAdvisor(assigned);
        setSlots(freeSlots);
        setSelectedSlot((current) =>
          freeSlots.some((slot) => slotKey(slot) === current) ? current : freeSlots[0] ? slotKey(freeSlots[0]) : "",
        );
        setMeetingType((current) => (assigned?.offersOnline ? current : "in_person"));
        setAppointments(Array.isArray(appointmentList) ? appointmentList : []);
      } catch (err) {
        if (controller.signal.aborted) return;
        setLoadError(errorMessage(err, "Could not load your appointments."));
      }
      if (!controller.signal.aborted) setLoading(false);
    }

    load();
    return () => controller.abort();
  }, [reloadKey]);

  const reload = () => setReloadKey((key) => key + 1);

  const hasActive = appointments.some(isActive);
  const active = sortByStart(appointments.filter(isActive));
  const past = sortByStart(appointments.filter((item) => !isActive(item)), -1);
  const slot = slots.find((item) => slotKey(item) === selectedSlot) || null;
  const canSubmit = Boolean(advisor && slot) && !hasActive && !submitting;

  async function handleRequest(event) {
    event.preventDefault();
    if (!canSubmit) return;
    setSubmitting(true);
    setFormError("");
    setMessage("");
    try {
      const body = { officeHourId: slot.officeHourId, startAt: slot.startAt, meetingType };
      if (note.trim()) body.note = note.trim();
      await requestAppointment(body);
      setNote("");
      setMessage("Your request was sent. Your advisor will approve or reject it.");
      reload();
    } catch (err) {
      setFormError(errorMessage(err, "The request could not be sent."));
      if (err instanceof ApiError && err.status === 409) reload(); // slot taken or active appointment
    } finally {
      setSubmitting(false);
    }
  }

  function openCancel(id) {
    setCancelId(id);
    setCancelReason("");
    setCancelError("");
  }

  async function handleCancel(event, appointment) {
    event.preventDefault();
    const problem = validateReason(cancelReason);
    if (problem) {
      setCancelError(problem);
      return;
    }
    setBusyId(appointment.id);
    setCancelError("");
    try {
      await cancelAppointment(appointment.id, cancelReason.trim());
      setCancelId(null);
      setMessage("The appointment was cancelled.");
      reload();
    } catch (err) {
      setCancelError(errorMessage(err, "The appointment could not be cancelled."));
    } finally {
      setBusyId(null);
    }
  }

  async function handleCalendar(appointment) {
    setMessage("");
    try {
      const file = await downloadAppointmentCalendar(appointment.id);
      if (file) downloadBlob(file, `appointment-${appointment.id}.ics`);
    } catch (err) {
      setFormError(errorMessage(err, "The calendar file could not be downloaded."));
    }
  }

  function renderAppointment(appointment) {
    const locked = isCancelLocked(appointment);
    const cancelling = cancelId === appointment.id;
    const mode = MEETING_TYPE_LABEL[appointment.meetingType] || appointment.meetingType;

    return (
      <div key={appointment.id} className="row-card">
        <div className="row-card__head">
          <span>
            {formatSlot(appointment.startAt, appointment.endAt)} ({mode})
          </span>
          <span className={`badge ${STATUS_BADGE[appointment.status] || "badge--neutral"}`}>
            {STATUS_LABEL[appointment.status] || appointment.status}
          </span>
        </div>

        {appointment.location && <p className="row-card__meta">Location: {appointment.location}</p>}
        {appointment.meetingLink && (
          <p className="row-card__meta">
            <a href={appointment.meetingLink} target="_blank" rel="noreferrer">
              Join meeting
            </a>
          </p>
        )}
        {appointment.status === "CANCELLED" && (
          <p className="row-card__meta">
            Cancelled by {appointment.cancelledBy || "-"}
            {appointment.cancellationReason ? `: ${appointment.cancellationReason}` : ""}
          </p>
        )}
        {appointment.status === "REJECTED" && appointment.rejectionReason && (
          <p className="row-card__meta">Rejected: {appointment.rejectionReason}</p>
        )}

        {isActive(appointment) && !cancelling && (
          <div className="button-row">
            {appointment.status === "CONFIRMED" && (
              <button type="button" className="button button--small" onClick={() => handleCalendar(appointment)}>
                Add to calendar (.ics)
              </button>
            )}
            {locked ? (
              <button type="button" className="button button--small button--locked" disabled>
                Cancel locked (&lt; 30 mins)
              </button>
            ) : (
              <button
                type="button"
                className="button button--small button--solid-danger"
                onClick={() => openCancel(appointment.id)}
              >
                Cancel
              </button>
            )}
          </div>
        )}

        {cancelling && (
          <form className="form" onSubmit={(event) => handleCancel(event, appointment)} noValidate>
            <div className="field">
              <label htmlFor={`cancel-${appointment.id}`} className="field__label">
                Reason for cancellation (required)
              </label>
              <input
                id={`cancel-${appointment.id}`}
                className={cancelError ? "field__input field__input--error" : "field__input"}
                maxLength={MAX_REASON_LENGTH}
                value={cancelReason}
                onChange={(event) => setCancelReason(event.target.value)}
              />
              {cancelError && <span className="field__error">{cancelError}</span>}
            </div>
            <div className="button-row">
              <button type="submit" className="button button--small button--solid-danger" disabled={busyId === appointment.id}>
                {busyId === appointment.id ? "Cancelling..." : "Confirm cancellation"}
              </button>
              <button type="button" className="button button--small" onClick={() => setCancelId(null)}>
                Keep appointment
              </button>
            </div>
          </form>
        )}
      </div>
    );
  }

  if (loading) {
    return (
      <section className="card card--wide">
        <p className="muted">Loading appointments...</p>
      </section>
    );
  }

  if (loadError) {
    return (
      <section className="card card--wide">
        <div className="alert alert--error" role="alert">
          <p>{loadError}</p>
        </div>
        <button type="button" className="button" onClick={reload}>
          Try again
        </button>
      </section>
    );
  }

  return (
    <div className="page-grid">
      <section className="card">
        <h1 className="profile-card__title">Request Appointment</h1>

        {!advisor ? (
          <div className="alert alert--info">
            <p>
              You can request an appointment after you are matched with an advisor. See{" "}
              <Link to="/student/advisor">My Advisor</Link>.
            </p>
          </div>
        ) : (
          <form className="form" onSubmit={handleRequest} noValidate>
            <p className="muted">Advisor: {advisor.fullName}</p>

            <div className="field">
              <label htmlFor="slot" className="field__label">
                Select Office Hour Slot
              </label>
              {slots.length === 0 ? (
                <p className="field__hint">No free 30-minute slots in the next 14 days.</p>
              ) : (
                <select
                  id="slot"
                  className="field__input"
                  value={selectedSlot}
                  onChange={(event) => setSelectedSlot(event.target.value)}
                  disabled={hasActive}
                >
                  {slots.map((item) => (
                    <option key={slotKey(item)} value={slotKey(item)}>
                      {formatSlot(item.startAt, item.endAt)}
                      {item.location ? ` (${item.location})` : ""}
                    </option>
                  ))}
                </select>
              )}
            </div>

            <div className="field">
              <span className="field__label">Meeting Mode</span>
              <div className="toggle-group" role="group" aria-label="Meeting mode">
                <button
                  type="button"
                  className={meetingType === "online" ? "button toggle--active" : "button"}
                  onClick={() => setMeetingType("online")}
                  disabled={!advisor.offersOnline || hasActive}
                  aria-pressed={meetingType === "online"}
                >
                  Online
                </button>
                <button
                  type="button"
                  className={meetingType === "in_person" ? "button toggle--active" : "button"}
                  onClick={() => setMeetingType("in_person")}
                  disabled={hasActive}
                  aria-pressed={meetingType === "in_person"}
                >
                  In-person
                </button>
              </div>
              {!advisor.offersOnline && (
                <span className="field__hint">Your advisor offers in-person meetings only.</span>
              )}
            </div>

            <div className="field">
              <label htmlFor="note" className="field__label">
                Note (optional)
              </label>
              <textarea
                id="note"
                rows={3}
                maxLength={500}
                className="field__input"
                placeholder="What would you like to talk about?"
                value={note}
                onChange={(event) => setNote(event.target.value)}
                disabled={hasActive}
              />
            </div>

            {formError && (
              <div className="alert alert--error" role="alert">
                <p>{formError}</p>
              </div>
            )}
            {message && (
              <div className="alert alert--success" role="status">
                <p>{message}</p>
              </div>
            )}

            <div className="field">
              {hasActive && (
                <span className="field__hint field__hint--right">You already have an active appointment.</span>
              )}
              <button
                type="submit"
                className={canSubmit ? "button button--primary button--full" : "button button--full button--locked"}
                disabled={!canSubmit}
              >
                {submitting ? "Sending..." : "Submit Request"}
              </button>
            </div>
          </form>
        )}
      </section>

      <section className="card">
        <h2 className="profile-card__title">My Appointments</h2>
        {appointments.length === 0 ? (
          <p className="muted">You have no appointments yet.</p>
        ) : (
          <div className="list">{[...active, ...past].map(renderAppointment)}</div>
        )}
      </section>
    </div>
  );
}
