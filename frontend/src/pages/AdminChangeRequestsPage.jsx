import { useEffect, useState } from "react";

import { decideAdvisorChangeRequest, listAdvisorChangeRequests, listAdvisors } from "../api/endpoints.js";
import { MAX_REASON_LENGTH, MIN_REASON_LENGTH, errorMessage } from "../utils/appointments.js";

const REASON_LABEL = {
  time_conflict: "Time conflict",
  field_mismatch: "Field mismatch",
  communication_issue: "Communication issue",
  year_change: "Year change",
  other: "Other",
};
const STATUS_BADGE = { PENDING: "badge--warning", APPROVED: "badge--success", REJECTED: "badge--danger" };
const OUTCOME_LABEL = {
  reassigned: "Re-matched with a new advisor",
  kept_current_advisor: "No free quota: kept the current advisor",
};

function shortDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "Europe/Istanbul" });
}

// Screen B2 in docs/ux/advisor-admin-screens.md (FR-38, FR-40, US-26, D-21).
// On approval the student is re-matched without the previous advisor; a rejection needs a written note.
export default function AdminChangeRequestsPage() {
  const [reloadKey, setReloadKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [requests, setRequests] = useState([]);
  const [advisorNames, setAdvisorNames] = useState({});

  const [notes, setNotes] = useState({});
  const [errors, setErrors] = useState({});
  const [busyId, setBusyId] = useState(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setLoadError("");
      try {
        const [list, advisors] = await Promise.all([
          listAdvisorChangeRequests(undefined, controller.signal),
          listAdvisors(controller.signal),
        ]);
        if (controller.signal.aborted) return;
        setRequests(Array.isArray(list) ? list : []);
        setAdvisorNames(Object.fromEntries((Array.isArray(advisors) ? advisors : []).map((a) => [a.id, a.fullName])));
      } catch (err) {
        if (controller.signal.aborted) return;
        setLoadError(errorMessage(err, "Could not load the change requests."));
      }
      if (!controller.signal.aborted) setLoading(false);
    }

    void load();
    return () => controller.abort();
  }, [reloadKey]);

  const pending = requests.filter((item) => item.status === "PENDING")
    .sort((a, b) => new Date(a.createdAt) - new Date(b.createdAt));
  const decided = requests.filter((item) => item.status !== "PENDING")
    .sort((a, b) => new Date(b.decidedAt || b.createdAt) - new Date(a.decidedAt || a.createdAt));

  async function decide(request, decision) {
    const note = (notes[request.id] || "").trim();
    let problem = "";
    if (decision === "REJECTED" && note.length < MIN_REASON_LENGTH) {
      problem = `A rejection needs a note of at least ${MIN_REASON_LENGTH} characters.`;
    } else if (note && note.length < MIN_REASON_LENGTH) {
      problem = `Write at least ${MIN_REASON_LENGTH} characters or leave the note empty.`;
    }
    setErrors((prev) => ({ ...prev, [request.id]: problem }));
    if (problem) return;

    setBusyId(request.id);
    setMessage("");
    try {
      const body = note ? { decision, decisionNote: note } : { decision };
      const result = await decideAdvisorChangeRequest(request.id, body);
      setMessage(
        decision === "APPROVED"
          ? result?.outcome === "kept_current_advisor"
            ? "Approved, but no other advisor had free quota, so the student keeps the current advisor."
            : "Approved. The student was re-matched and future appointments with the previous advisor were cancelled."
          : "Request rejected. The student keeps the current advisor.",
      );
      setReloadKey((key) => key + 1);
    } catch (err) {
      setErrors((prev) => ({ ...prev, [request.id]: errorMessage(err, "The decision could not be saved.") }));
    } finally {
      setBusyId(null);
    }
  }

  function header(request) {
    return (
      <div className="row-card__head">
        <span>
          <span className="muted">Student:</span> <strong>{request.studentName || "Student"}</strong>
        </span>
        <span>
          <span className="muted">Current Advisor:</span>{" "}
          <strong>{request.currentAdvisorName || advisorNames[request.currentAdvisorId] || "-"}</strong>
        </span>
        <span className={`badge ${STATUS_BADGE[request.status] || "badge--neutral"}`}>
          {request.status === "PENDING" ? "Pending" : request.status}
        </span>
      </div>
    );
  }

  return (
    <section className="card card--wide">
      <h1 className="profile-card__title">Advisor Change Requests</h1>

      {loading && <p className="muted">Loading...</p>}
      {loadError && (
        <div className="alert alert--error" role="alert">
          <p>{loadError}</p>
        </div>
      )}
      {message && (
        <div className="alert alert--success" role="status">
          <p>{message}</p>
        </div>
      )}

      {!loading && !loadError && pending.length === 0 && <p className="muted">No pending requests.</p>}

      <div className="list">
        {pending.map((request) => (
          <div key={request.id} className="list">
            <div className="row-card">{header(request)}</div>
            <div className="row-card">
              <p style={{ margin: 0 }}>
                <span className="muted">Date:</span> <strong>{shortDate(request.createdAt)}</strong>
              </p>
              <hr style={{ width: "100%", border: 0, borderTop: "1px solid var(--line)", margin: "4px 0" }} />
              <p style={{ margin: 0 }}>
                <span className="muted">Reason:</span> <strong>{REASON_LABEL[request.reason] || request.reason}</strong>
                <br />
                <span className="muted">Explanation:</span> {request.explanation}
              </p>
              <div className="field">
                <label htmlFor={`note-${request.id}`} className="field__label">
                  Admin Note:
                </label>
                <textarea
                  id={`note-${request.id}`}
                  rows={2}
                  maxLength={MAX_REASON_LENGTH}
                  className={errors[request.id] ? "field__input field__input--error" : "field__input"}
                  placeholder="Enter optional note for student and advisor... (required when rejecting)"
                  value={notes[request.id] || ""}
                  onChange={(event) => setNotes((prev) => ({ ...prev, [request.id]: event.target.value }))}
                />
                {errors[request.id] && <span className="field__error">{errors[request.id]}</span>}
              </div>
              <div className="toggle-group">
                <button
                  type="button"
                  className="button button--primary"
                  onClick={() => decide(request, "APPROVED")}
                  disabled={busyId === request.id}
                >
                  Approve
                </button>
                <button
                  type="button"
                  className="button button--solid-danger"
                  onClick={() => decide(request, "REJECTED")}
                  disabled={busyId === request.id}
                >
                  Reject
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>

      {decided.length > 0 && (
        <>
          <h2 className="section-title section-title--spaced">Decided Requests</h2>
          <div className="list">
            {decided.map((request) => (
              <div key={request.id} className="row-card">
                {header(request)}
                <p className="row-card__meta">
                  {REASON_LABEL[request.reason] || request.reason} • Sent {shortDate(request.createdAt)}
                  {request.decidedAt ? ` • Decided ${shortDate(request.decidedAt)}` : ""}
                </p>
                {request.outcome && <p className="row-card__meta">{OUTCOME_LABEL[request.outcome] || request.outcome}</p>}
                {request.decisionNote && <p className="row-card__meta">Note: {request.decisionNote}</p>}
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
