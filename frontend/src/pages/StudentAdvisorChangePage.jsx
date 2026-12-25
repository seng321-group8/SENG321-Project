import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ApiError } from "../api/client.js";
import { createAdvisorChangeRequest, getMyAdvisor, listAdvisorChangeRequests } from "../api/endpoints.js";
import { errorMessage, formatLongDateTime } from "../utils/appointments.js";

const REASONS = [
  { value: "time_conflict", label: "Time conflict" },
  { value: "field_mismatch", label: "Field mismatch" },
  { value: "communication_issue", label: "Communication issue" },
  { value: "year_change", label: "Year change" },
  { value: "other", label: "Other" },
];
const REASON_LABEL = Object.fromEntries(REASONS.map((item) => [item.value, item.label]));
const MIN_EXPLANATION = 20;
const MAX_EXPLANATION = 1000;

const REQUEST_BADGE = { PENDING: "badge--warning", APPROVED: "badge--success", REJECTED: "badge--danger" };
const OUTCOME_LABEL = {
  reassigned: "You were matched with a new advisor.",
  kept_current_advisor: "No other advisor had a free place, so your current advisor remains.",
};

export default function StudentAdvisorChangePage() {
  const [reloadKey, setReloadKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [advisor, setAdvisor] = useState(null);
  const [requests, setRequests] = useState([]);

  const [reason, setReason] = useState("");
  const [explanation, setExplanation] = useState("");
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);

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
        const list = await listAdvisorChangeRequests(undefined, controller.signal);
        if (controller.signal.aborted) return;
        setAdvisor(assigned);
        setRequests(Array.isArray(list) ? list : []);
      } catch (err) {
        if (controller.signal.aborted) return;
        setLoadError(errorMessage(err, "Could not load your advisor change requests."));
      }
      if (!controller.signal.aborted) setLoading(false);
    }

    void load();
    return () => controller.abort();
  }, [reloadKey]);

  const pending = requests.find((item) => item.status === "PENDING") || null;
  const history = requests.filter((item) => item.status !== "PENDING");
  const shownReason = pending ? pending.reason : reason;
  const shownExplanation = pending ? pending.explanation || "" : explanation;

  function validate() {
    const next = {};
    if (!reason) next.reason = "Select a reason.";
    if (explanation.trim().length < MIN_EXPLANATION) {
      next.explanation = `Write at least ${MIN_EXPLANATION} characters.`;
    }
    return next;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (pending) return;
    const next = validate();
    setErrors(next);
    setSubmitError("");
    if (Object.keys(next).length) return;
    setSubmitting(true);
    try {
      await createAdvisorChangeRequest({ reason, explanation: explanation.trim() });
      setReason("");
      setExplanation("");
      setReloadKey((key) => key + 1);
    } catch (err) {
      setSubmitError(errorMessage(err, "The request could not be sent."));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="profile-center">
        <section className="card profile-card">
          <p className="muted">Loading...</p>
        </section>
      </div>
    );
  }

  return (
    <div className="profile-center">
      <section className="card profile-card profile-card--wide">
        <h1 className="profile-card__title">Request Advisor Change</h1>

        {loadError && (
          <div className="alert alert--error" role="alert">
            <p>{loadError}</p>
          </div>
        )}

        {!loadError && !advisor && !pending && (
          <div className="alert alert--info">
            <p>
              You can request an advisor change after you are matched. See <Link to="/student/advisor">My Advisor</Link>.
            </p>
          </div>
        )}

        {!loadError && (advisor || pending) && (
          <form className="form form--narrow" onSubmit={handleSubmit} noValidate>
            {advisor && (
              <div className="info-box">
                Current Advisor: {advisor.fullName}
                {advisor.department?.name ? ` • ${advisor.department.name}` : ""}
              </div>
            )}

            <div className="field">
              <label htmlFor="reason" className="field__label">
                Reason
              </label>
              <select
                id="reason"
                className={errors.reason ? "field__input field__input--error" : "field__input"}
                value={shownReason}
                onChange={(event) => setReason(event.target.value)}
                disabled={Boolean(pending)}
              >
                <option value="">Select a reason</option>
                {REASONS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
              <span className="field__hint">Options: {REASONS.map((item) => item.label).join(", ")}</span>
              {errors.reason && <span className="field__error">{errors.reason}</span>}
            </div>

            <div className="field">
              <label htmlFor="explanation" className="field__label">
                {pending ? "Reason for Advisor Change" : "Explanation"}
              </label>
              <textarea
                id="explanation"
                rows={4}
                maxLength={MAX_EXPLANATION}
                className={errors.explanation ? "field__input field__input--error" : "field__input"}
                placeholder="Explain why you are requesting an advisor change..."
                value={shownExplanation}
                onChange={(event) => setExplanation(event.target.value)}
                disabled={Boolean(pending)}
              />
              <span className="field__hint field__hint--right">
                Minimum {MIN_EXPLANATION} characters
                {!pending ? ` (${explanation.trim().length}/${MIN_EXPLANATION})` : ""}
              </span>
              {errors.explanation && <span className="field__error">{errors.explanation}</span>}
            </div>

            {submitError && (
              <div className="alert alert--error" role="alert">
                <p>{submitError}</p>
              </div>
            )}

            {pending ? (
              <>
                <button type="button" className="button button--full button--locked" disabled>
                  Request pending
                </button>
                <div className="alert alert--warning" role="status">
                  <p>
                    <strong>Status: Pending Admin Review</strong> — If approved, you will be re-matched (excluding your
                    previous advisor). If rejected, your current advisor remains.
                  </p>
                </div>
              </>
            ) : (
              <button type="submit" className="button button--primary button--full" disabled={submitting}>
                {submitting ? "Sending..." : "Submit Request"}
              </button>
            )}
          </form>
        )}

        {history.length > 0 && (
          <>
            <h2 className="section-title section-title--spaced">Previous Requests</h2>
            <div className="list">
              {history.map((item) => (
                <div key={item.id} className="row-card">
                  <div className="row-card__head">
                    <span>{REASON_LABEL[item.reason] || item.reason}</span>
                    <span className={`badge ${REQUEST_BADGE[item.status] || "badge--neutral"}`}>{item.status}</span>
                  </div>
                  <p className="row-card__meta">Sent: {formatLongDateTime(item.createdAt)}</p>
                  {item.outcome && <p className="row-card__meta">{OUTCOME_LABEL[item.outcome] || item.outcome}</p>}
                  {item.decisionNote && <p className="row-card__meta">Administrator note: {item.decisionNote}</p>}
                </div>
              ))}
            </div>
          </>
        )}
      </section>
    </div>
  );
}
