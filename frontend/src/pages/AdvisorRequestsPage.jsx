import { useEffect, useState } from "react";

import {
  cancelAppointment,
  confirmAppointment,
  listAppointments,
  listMyStudents,
  markAppointmentOutcome,
  rejectAppointment,
} from "../api/endpoints.js";
import {
  MAX_REASON_LENGTH,
  MEETING_TYPE_LABEL,
  STATUS_BADGE,
  STATUS_LABEL,
  errorMessage,
  formatSlot,
  hasEnded,
  isCancelLocked,
  sortByStart,
  validateReason,
} from "../utils/appointments.js";

// Screen A2 in docs/ux/advisor-admin-screens.md (FR-27 .. FR-30, US-16, US-17, US-18).
// The API explains a rejected field in details[0].message (for example the https-only rule of the meeting link).
function fieldProblem(err) {
  return Array.isArray(err?.details) && err.details.length > 0 ? err.details[0].message || "" : "";
}

export default function AdvisorRequestsPage() {
  const [reloadKey, setReloadKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [appointments, setAppointments] = useState([]);
  const [students, setStudents] = useState({});
  const [message, setMessage] = useState({ type: "", text: "" });

  // One open inline form at a time: { id, kind: "reject" | "cancel" | "approve" }
  const [openForm, setOpenForm] = useState(null);
  const [formText, setFormText] = useState("");
  const [formError, setFormError] = useState("");
  const [busyId, setBusyId] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setLoadError("");
      try {
        const [list, myStudents] = await Promise.all([
          listAppointments(undefined, controller.signal),
          listMyStudents(controller.signal),
        ]);
        if (controller.signal.aborted) return;
        setAppointments(Array.isArray(list) ? list : []);
        setStudents(Object.fromEntries((Array.isArray(myStudents) ? myStudents : []).map((s) => [s.studentId, s])));
      } catch (err) {
        if (controller.signal.aborted) return;
        setLoadError(errorMessage(err, "Could not load appointments."));
      }
      if (!controller.signal.aborted) setLoading(false);
    }

    void load();
    return () => controller.abort();
  }, [reloadKey]);

  const incoming = sortByStart(appointments.filter((item) => item.status === "REQUESTED"));
  const scheduled = sortByStart(appointments.filter((item) => item.status === "CONFIRMED"));
  const past = sortByStart(
    appointments.filter((item) => !["REQUESTED", "CONFIRMED"].includes(item.status)),
    -1,
  );

  function open(id, kind) {
    setOpenForm({ id, kind });
    setFormText("");
    setFormError("");
  }

  async function run(appointment, action, successText) {
    setBusyId(appointment.id);
    setFormError("");
    setMessage({ type: "", text: "" });
    try {
      await action();
      setOpenForm(null);
      setMessage({ type: "success", text: successText });
      setReloadKey((key) => key + 1);
    } catch (err) {
      const text = fieldProblem(err) || errorMessage(err, "The action could not be completed.");
      if (openForm?.id === appointment.id) setFormError(text);
      else setMessage({ type: "error", text });
    } finally {
      setBusyId(null);
    }
  }

  function approve(appointment, meetingLink) {
    return run(appointment, () => confirmAppointment(appointment.id, meetingLink || undefined), "Appointment approved.");
  }

  function submitReason(event, appointment) {
    event.preventDefault();
    const problem = validateReason(formText);
    if (problem) {
      setFormError(problem);
      return;
    }
    const reason = formText.trim();
    if (openForm.kind === "reject") {
      void run(appointment, () => rejectAppointment(appointment.id, reason), "Request rejected.");
    } else {
      void run(appointment, () => cancelAppointment(appointment.id, reason), "Appointment cancelled.");
    }
  }

  function submitLink(event, appointment) {
    event.preventDefault();
    const link = formText.trim();
    if (link && !/^https:\/\/\S+$/i.test(link)) {
      setFormError("Enter a full link that starts with https://");
      return;
    }
    void approve(appointment, link);
  }

  function studentHeader(appointment) {
    const student = students[appointment.studentId];
    const interest = student?.interests?.[0]?.name;
    return (
      <>
        <span className="row-card__title">{student?.fullName || "Student"}</span>
        {interest && <span className="interest-pill">{interest}</span>}
      </>
    );
  }

  function inlineForm(appointment) {
    if (openForm?.id !== appointment.id) return null;
    const isLink = openForm.kind === "approve";
    const label = isLink
      ? "Meeting link (https://, leave empty only if Google Calendar is connected)"
      : openForm.kind === "reject"
        ? "Reason for rejection (required)"
        : "Reason for cancellation (required)";
    return (
      <form
        className="form"
        onSubmit={(event) => (isLink ? submitLink(event, appointment) : submitReason(event, appointment))}
        noValidate
      >
        <div className="field">
          <label htmlFor={`form-${appointment.id}`} className="field__label">
            {label}
          </label>
          <input
            id={`form-${appointment.id}`}
            className={formError ? "field__input field__input--error" : "field__input"}
            maxLength={isLink ? 500 : MAX_REASON_LENGTH}
            placeholder={isLink ? "https://meet.google.com/..." : ""}
            value={formText}
            onChange={(event) => setFormText(event.target.value)}
          />
          {formError && <span className="field__error">{formError}</span>}
        </div>
        <div className="button-row">
          <button
            type="submit"
            className={isLink ? "button button--small button--primary" : "button button--small button--solid-danger"}
            disabled={busyId === appointment.id}
          >
            {isLink ? "Approve" : openForm.kind === "reject" ? "Reject request" : "Cancel appointment"}
          </button>
          <button type="button" className="button button--small" onClick={() => setOpenForm(null)}>
            Back
          </button>
        </div>
      </form>
    );
  }

  function renderIncoming(appointment) {
    const busy = busyId === appointment.id;
    const formOpen = openForm?.id === appointment.id;
    return (
      <div key={appointment.id} className="row-card">
        <div className="row-card__head">
          <div className="button-row" style={{ alignItems: "center" }}>
            {studentHeader(appointment)}
          </div>
          <span>
            {formatSlot(appointment.startAt, appointment.endAt)} ({MEETING_TYPE_LABEL[appointment.meetingType]})
          </span>
          {!formOpen && (
            <div className="row-card__actions">
              <button
                type="button"
                className="button button--small button--primary"
                disabled={busy}
                onClick={() => (appointment.meetingType === "online" ? open(appointment.id, "approve") : approve(appointment))}
              >
                Approve
              </button>
              <button
                type="button"
                className="button button--small button--solid-danger"
                disabled={busy}
                onClick={() => open(appointment.id, "reject")}
              >
                Reject
              </button>
            </div>
          )}
        </div>
        {appointment.note && <p className="row-card__meta">Student note: {appointment.note}</p>}
        {inlineForm(appointment)}
      </div>
    );
  }

  function renderScheduled(appointment) {
    const busy = busyId === appointment.id;
    const ended = hasEnded(appointment);
    const locked = isCancelLocked(appointment);
    const formOpen = openForm?.id === appointment.id;
    return (
      <div key={appointment.id} className="row-card">
        <div className="row-card__head">
          <div className="button-row" style={{ alignItems: "center" }}>
            {studentHeader(appointment)}
          </div>
          <span>{formatSlot(appointment.startAt, appointment.endAt)}</span>
          {appointment.meetingType === "online" ? (
            appointment.meetingLink ? (
              <a href={appointment.meetingLink} target="_blank" rel="noreferrer">
                Join meeting
              </a>
            ) : (
              <span className="muted">Online</span>
            )
          ) : (
            <span>In-person{appointment.location ? ` (${appointment.location})` : ""}</span>
          )}
          {!formOpen && (
            <div className="row-card__actions">
              <button
                type="button"
                className={ended ? "button button--small button--primary" : "button button--small button--locked"}
                disabled={!ended || busy}
                title={ended ? undefined : "Available after the meeting ends"}
                onClick={() =>
                  run(appointment, () => markAppointmentOutcome(appointment.id, "COMPLETED"), "Marked as completed.")
                }
              >
                Completed
              </button>
              <button
                type="button"
                className={ended ? "button button--small" : "button button--small button--locked"}
                disabled={!ended || busy}
                title={ended ? undefined : "Available after the meeting ends"}
                onClick={() => run(appointment, () => markAppointmentOutcome(appointment.id, "NO_SHOW"), "Marked as no-show.")}
              >
                No-Show
              </button>
              {locked ? (
                <button type="button" className="button button--small button--locked" disabled>
                  Cancel locked (&lt; 30 min)
                </button>
              ) : (
                <button
                  type="button"
                  className="button button--small button--solid-danger"
                  disabled={busy}
                  onClick={() => open(appointment.id, "cancel")}
                >
                  Cancel
                </button>
              )}
            </div>
          )}
        </div>
        {inlineForm(appointment)}
      </div>
    );
  }

  function renderPast(appointment) {
    const student = students[appointment.studentId];
    return (
      <div key={appointment.id} className="row-card">
        <div className="row-card__head">
          <span>
            <strong>{student?.fullName || "Student"}</strong> • {formatSlot(appointment.startAt, appointment.endAt)}
          </span>
          <span className={`badge ${STATUS_BADGE[appointment.status] || "badge--neutral"}`}>
            {STATUS_LABEL[appointment.status] || appointment.status}
          </span>
        </div>
        {appointment.cancellationReason && (
          <p className="row-card__meta">
            Cancelled by {appointment.cancelledBy || "-"}: {appointment.cancellationReason}
          </p>
        )}
        {appointment.rejectionReason && <p className="row-card__meta">Rejected: {appointment.rejectionReason}</p>}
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

  return (
    <section className="card card--wide">
      {loadError && (
        <div className="alert alert--error" role="alert">
          <p>{loadError}</p>
        </div>
      )}
      {message.text && (
        <div className={`alert alert--${message.type}`} role="status">
          <p>{message.text}</p>
        </div>
      )}

      <h1 className="section-title">Incoming Requests</h1>
      <div className="list">
        {incoming.length === 0 ? <p className="muted">No new requests.</p> : incoming.map(renderIncoming)}
      </div>

      <h2 className="section-title section-title--spaced">Scheduled Appointments</h2>
      <div className="list">
        {scheduled.length === 0 ? <p className="muted">No confirmed appointments.</p> : scheduled.map(renderScheduled)}
      </div>

      {past.length > 0 && (
        <>
          <h2 className="section-title section-title--spaced">Past Appointments</h2>
          <div className="list">{past.map(renderPast)}</div>
        </>
      )}
    </section>
  );
}
