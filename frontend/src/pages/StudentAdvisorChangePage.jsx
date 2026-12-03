import { useEffect, useState } from "react";

import {
  createAdvisorChangeRequest,
  listAdvisorChangeRequests,
} from "../api/endpoints.js";

const REASON_OPTIONS = [
  { value: "time_conflict", label: "Saat çakışması (time_conflict)" },
  { value: "field_mismatch", label: "İlgi alanı / uzmanlık uyuşmazlığı (field_mismatch)" },
  { value: "communication_issue", label: "İletişim sorunu (communication_issue)" },
  { value: "year_change", label: "Sınıf değişikliği (year_change)" },
  { value: "other", label: "Diğer (other)" },
];

const STATUS_LABELS = {
  PENDING: "Beklemede (PENDING)",
  APPROVED: "Onaylandı (APPROVED)",
  REJECTED: "Reddedildi (REJECTED)",
};

const OUTCOME_LABELS = {
  reassigned: "Yeni danışmana atandı (reassigned)",
  kept_current_advisor: "Mevcut danışmanda kalındı (kept_current_advisor)",
};

function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("tr-TR", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export default function StudentAdvisorChangePage() {
  const [requests, setRequests] = useState([]);
  const [reason, setReason] = useState("field_mismatch");
  const [explanation, setExplanation] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState(null);

  async function loadRequests(signal) {
    setLoading(true);
    try {
      const list = await listAdvisorChangeRequests(undefined, signal);
      setRequests(Array.isArray(list) ? list : []);
    } catch (err) {
      if (err?.name === "AbortError") return;
      setRequests([]);
      setFeedback({
        type: "error",
        text: err?.message || "Danışman değişiklik talepleri yüklenemedi.",
      });
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }

 useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();

    async function init() {
      await loadRequests(controller.signal);
      if (cancelled) return;
    }

    init();

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, []);

  const hasPendingRequest = requests.some((req) => req.status === "PENDING");

  async function handleSubmit(e) {
    e.preventDefault();
    const trimmed = explanation.trim();
    if (trimmed.length < 20) {
      setFeedback({
        type: "error",
        text: "Açıklama en az 20 karakter olmalıdır.",
      });
      return;
    }

    setSubmitting(true);
    setFeedback(null);
    try {
      await createAdvisorChangeRequest({
        reason,
        explanation: trimmed,
      });
      setExplanation("");
      setFeedback({
        type: "success",
        text: "Danışman değişiklik talebin oluşturuldu.",
      });
      await loadRequests();
    } catch (err) {
      setFeedback({
        type: "error",
        text: err?.message || "Talep gönderilemedi.",
      });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="card">
      <div className="profile-header">
        <div>
          <span className="eyebrow">Student · #95</span>
          <h1>Advisor Change</h1>
          <p className="muted">
            Aynı anda yalnızca 1 beklemede (PENDING) talep bulunabilir.
          </p>
        </div>
        <button type="button" className="button" onClick={() => loadRequests()}>
          Yenile
        </button>
      </div>

      {feedback && (
        <div
          className={`alert ${
            feedback.type === "error"
              ? "alert--error"
              : feedback.type === "success"
                ? "alert--success"
                : "alert--info"
          }`}
          role="alert"
        >
          <p>{feedback.text}</p>
        </div>
      )}

      {loading ? (
        <p className="muted">Talepler yükleniyor...</p>
      ) : (
        <div className="profile-layout">
          <div className="cv-box">
            <h2>Yeni Değişiklik Talebi Oluştur</h2>
            {hasPendingRequest ? (
              <div className="alert alert--info" style={{ marginBottom: 0 }}>
                <p>
                  Zaten beklemede (PENDING) bir danışman değişiklik talebin var. Sonuçlanana kadar yeni talep açamazsın.
                </p>
              </div>
            ) : (
              <form className="form" onSubmit={handleSubmit}>
                <div className="field">
                  <label htmlFor="change-reason" className="field__label">
                    Gerekçe (Reason)
                  </label>
                  <select
                    id="change-reason"
                    className="field__input"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                  >
                    {REASON_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="change-explanation" className="field__label">
                    Açıklama (20 - 1000 karakter)
                  </label>
                  <textarea
                    id="change-explanation"
                    rows={5}
                    minLength={20}
                    maxLength={1000}
                    required
                    className="field__input"
                    placeholder="Danışman değişikliği isteme nedenini en az 20 karakterle açıkla..."
                    value={explanation}
                    onChange={(e) => setExplanation(e.target.value)}
                  />
                  <span className="field__hint">{explanation.trim().length} / 1000 karakter</span>
                </div>

                <button
                  type="submit"
                  className="button button--primary"
                  disabled={submitting}
                >
                  {submitting ? "Gönderiliyor..." : "Talep Gönder"}
                </button>
              </form>
            )}
          </div>

          <div className="cv-box">
            <h2>Taleplerim</h2>
            {requests.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>Henüz danışman değişiklik talebin yok.</p>
            ) : (
              <div className="form">
                {requests.map((req) => {
                  const badgeClass =
                    req.status === "APPROVED" ? "badge--matched" : "badge--waiting";
                  return (
                    <div key={req.id} className="cv-box">
                      <div className="profile-header">
                        <div className="cv-box__meta">
                          <strong>{req.reason}</strong>
                          <span className="muted">
                            Oluşturulma: {formatDateTime(req.createdAt)}
                          </span>
                        </div>
                        <span className={`badge ${badgeClass}`}>
                          {STATUS_LABELS[req.status] || req.status}
                        </span>
                      </div>

                      {req.explanation && (
                        <p className="muted" style={{ margin: 0 }}>
                          Açıklama: {req.explanation}
                        </p>
                      )}

                      {req.outcome && (
                        <p className="muted" style={{ margin: 0 }}>
                          Sonuç: {OUTCOME_LABELS[req.outcome] || req.outcome}
                        </p>
                      )}

                      {req.decisionNote && (
                        <p className="muted" style={{ margin: 0 }}>
                          Yönetici notu: {req.decisionNote}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}