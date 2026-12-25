import { useEffect, useState } from "react";

import {
  listAdvisors,
  listMatchingRuns,
  listWaitingStudents,
  runMatchingNow,
  updateAdvisorQuota,
} from "../api/endpoints.js";
import { errorMessage, formatLongDateTime } from "../utils/appointments.js";

const TRIGGER_LABEL = { scheduled: "Weekly", manual: "Manual", change_request: "Change request" };
const RUN_BADGE = { RUNNING: "badge--warning", COMPLETED: "badge--success", FAILED: "badge--danger" };
// Same columns on every row so "students / quota" and the button line up.
const QUOTA_GRID = { display: "grid", gridTemplateColumns: "minmax(0, 1fr) 90px auto", alignItems: "center", gap: 12 };

// Screen B1 in docs/ux/advisor-admin-screens.md (FR-08, FR-14, FR-20, FR-22, US-05, US-11, US-13).
// Matching is automatic; there is no manual assignment of a student to an advisor (FR-16).
export default function AdminMatchingPage() {
  const [reloadKey, setReloadKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [advisors, setAdvisors] = useState([]);
  const [waiting, setWaiting] = useState([]);
  const [runs, setRuns] = useState([]);

  const [editId, setEditId] = useState(null);
  const [quota, setQuota] = useState("");
  const [quotaError, setQuotaError] = useState("");
  const [savingQuota, setSavingQuota] = useState(false);

  const [running, setRunning] = useState(false);
  const [runMessage, setRunMessage] = useState({ type: "", text: "" });

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setLoadError("");
      try {
        const [advisorList, waitingList, runList] = await Promise.all([
          listAdvisors(controller.signal),
          listWaitingStudents(controller.signal),
          listMatchingRuns({ limit: 5 }, controller.signal),
        ]);
        if (controller.signal.aborted) return;
        setAdvisors((Array.isArray(advisorList) ? advisorList : []).sort((a, b) => a.fullName.localeCompare(b.fullName)));
        setWaiting(Array.isArray(waitingList) ? waitingList : []);
        setRuns(Array.isArray(runList) ? runList : []);
      } catch (err) {
        if (controller.signal.aborted) return;
        setLoadError(errorMessage(err, "Could not load the matching data."));
      }
      if (!controller.signal.aborted) setLoading(false);
    }

    void load();
    return () => controller.abort();
  }, [reloadKey]);

  const runInProgress = runs.some((run) => run.status === "RUNNING");
  const selected = advisors.find((item) => item.id === editId) || null;

  function startEdit(advisor) {
    setEditId(advisor.id);
    setQuota(String(advisor.quota));
    setQuotaError("");
  }

  async function saveQuota(event, advisor) {
    event.preventDefault();
    const value = Number(quota);
    if (!Number.isInteger(value) || value < 1 || value > 500) {
      setQuotaError("Enter a whole number between 1 and 500.");
      return;
    }
    if (value < advisor.studentCount) {
      setQuotaError(`The quota cannot be lower than the current ${advisor.studentCount} students.`);
      return;
    }
    setSavingQuota(true);
    try {
      const updated = await updateAdvisorQuota(advisor.id, value);
      setAdvisors((prev) => prev.map((item) => (item.id === advisor.id ? { ...item, ...(updated || { quota: value }) } : item)));
      setEditId(null);
    } catch (err) {
      setQuotaError(errorMessage(err, "The quota could not be saved.")); // 409 QUOTA_BELOW_STUDENT_COUNT
    } finally {
      setSavingQuota(false);
    }
  }

  async function handleRun() {
    setRunning(true);
    setRunMessage({ type: "", text: "" });
    try {
      await runMatchingNow();
      setRunMessage({ type: "success", text: "Matching started. The lists update when it finishes." });
      setReloadKey((key) => key + 1);
    } catch (err) {
      setRunMessage({ type: "error", text: errorMessage(err, "Matching could not be started.") }); // 409 in progress
    } finally {
      setRunning(false);
    }
  }

  if (loading) {
    return (
      <section className="card card--wide">
        <p className="muted">Loading...</p>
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

      <h1 className="section-title">Advisor Quotas</h1>
      <div className="list">
        {advisors.length === 0 && <p className="muted">No advisors yet.</p>}
        {advisors.map((advisor) => (
          <div key={advisor.id} className="row-card">
            <div style={QUOTA_GRID}>
              <span>
                <strong>{advisor.fullName}</strong> <span className="muted">{advisor.department?.name}</span>
              </span>
              <span style={{ textAlign: "center" }}>
                {advisor.studentCount} / {advisor.quota}
              </span>
              <button type="button" className="button button--small button--primary" onClick={() => startEdit(advisor)}>
                Edit Quota
              </button>
            </div>
          </div>
        ))}
      </div>

      <h2 className="section-title section-title--spaced">Waiting Students</h2>
      <div className="list">
        {waiting.length === 0 && <p className="muted">No students are waiting.</p>}
        {waiting.map((student) => (
          <div key={student.studentId} className="row-card">
            <div className="row-card__head">
              <span className="row-card__title">{student.fullName}</span>
              <div className="interest-row">
                {(student.interests || []).slice(0, 2).map((interest) => (
                  <span key={interest.id} className="interest-pill">
                    {interest.name}
                  </span>
                ))}
              </div>
              <span className="badge badge--warning">Waiting</span>
            </div>
          </div>
        ))}
      </div>

      <h2 className="section-title section-title--spaced">Matching Controls</h2>
      <div className="form">
        <div className="info-box">
          Automatically assign waiting students based on interest area and available advisor quota.
        </div>
        {runMessage.text && (
          <div className={`alert alert--${runMessage.type}`} role="status">
            <p>{runMessage.text}</p>
          </div>
        )}
        <div className="field">
          <button
            type="button"
            className={runInProgress ? "button button--full button--locked" : "button button--primary button--full"}
            onClick={handleRun}
            disabled={running || runInProgress}
          >
            {runInProgress ? "Matching in progress..." : running ? "Starting..." : "Run Matching Now"}
          </button>
          <span className="field__hint field__hint--right">Next scheduled run: Sunday 22:00</span>
        </div>
      </div>


      {selected && (
        <>
          <h2 className="section-title section-title--spaced">Selected Advisor Information</h2>
          <form className="form" onSubmit={(event) => saveQuota(event, selected)} noValidate>
            <div className="row-card">
              <p className="row-card__title">Selected Advisor Details</p>
              <p className="row-card__meta">Name: {selected.fullName}</p>
              <p className="row-card__meta">Department: {selected.department?.name || "-"}</p>
              <p className="row-card__meta">
                Active Advisees: {selected.studentCount} / {selected.quota}
              </p>
              <div className="inline-form">
                <label htmlFor="quota" className="field__label" style={{ flex: "0 0 auto" }}>
                  Max Quota Limit
                </label>
                <input
                  id="quota"
                  type="number"
                  min={Math.max(1, selected.studentCount)}
                  max={500}
                  style={{ maxWidth: 100 }}
                  className={quotaError ? "field__input field__input--error" : "field__input"}
                  value={quota}
                  onChange={(event) => setQuota(event.target.value)}
                />
              </div>
              {quotaError && <span className="field__error">{quotaError}</span>}
            </div>
            <div className="toggle-group">
              <button type="button" className="button button--locked" onClick={() => setEditId(null)}>
                Close
              </button>
              <button type="submit" className="button button--primary" disabled={savingQuota}>
                {savingQuota ? "Saving..." : "Save Quota"}
              </button>
            </div>
          </form>
        </>
      )}

      {runs.length > 0 && (
        <>
          <h2 className="section-title section-title--spaced">Recent Runs</h2>
          <div className="list">
            {runs.map((run) => (
              <div key={run.id} className="row-card">
                <div className="row-card__head">
                  <span>
                    <strong>{TRIGGER_LABEL[run.trigger] || run.trigger}</strong> • {formatLongDateTime(run.startedAt)}
                  </span>
                  <span className={`badge ${RUN_BADGE[run.status] || "badge--neutral"}`}>{run.status}</span>
                </div>
                {run.status === "COMPLETED" && (
                  <p className="row-card__meta">
                    Processed {run.processedCount ?? 0} • Assigned {run.assignedCount ?? 0} • Still waiting{" "}
                    {run.waitingCount ?? 0}
                  </p>
                )}
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
