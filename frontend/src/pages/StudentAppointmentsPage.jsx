import { useEffect, useState } from "react";

import {
  cancelAppointment,
  downloadAppointmentCalendar,
  getMyAdvisor,
  listAppointments,
  listAvailableSlots,
  requestAppointment,
} from "../api/endpoints.js";

const STATUS_LABELS = {
  REQUESTED: "Onay Bekliyor (REQUESTED)",
  CONFIRMED: "Onaylandı (CONFIRMED)",
  REJECTED: "Reddedildi (REJECTED)",
  CANCELLED: "İptal Edildi (CANCELLED)",
  COMPLETED: "Tamamlandı (COMPLETED)",
  NO_SHOW: "Katılım Sağlanmadı (NO_SHOW)",
};

const STATUS_BADGE = {
  CONFIRMED: "badge--matched",
  COMPLETED: "badge--matched",
  REQUESTED: "badge--waiting",
  REJECTED: "badge--waiting",
  CANCELLED: "badge--waiting",
  NO_SHOW: "badge--waiting",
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

function canStudentCancel(appointment) {
  if (!appointment) return false;
  if (appointment.status !== "REQUESTED" && appointment.status !== "CONFIRMED") return false;
  const startTime = new Date(appointment.startAt).getTime();
  if (Number.isNaN(startTime)) return true;
  const thirtyMinutesMs = 30 * 60 * 1000;
  return startTime - Date.now() > thirtyMinutesMs;
}

export default function StudentAppointmentsPage() {
  const [advisor, setAdvisor] = useState(null);
  const [slots, setSlots] = useState([]);
  const [appointments, setAppointments] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");

  const [selectedSlotKey, setSelectedSlotKey] = useState("");
  const [meetingType, setMeetingType] = useState("in_person");
  const [note, setNote] = useState("");

  const [cancelTargetId, setCancelTargetId] = useState(null);
  const [cancelReason, setCancelReason] = useState("");

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [feedback, setFeedback] = useState(null); // { type: "success" | "error" | "info", text: string }

  async function loadAll(filterValue = statusFilter, signal) {
    setLoading(true);
    setFeedback(null);

    let currentAdvisor = null;
    try {
      const assignment = await getMyAdvisor(signal);
      currentAdvisor = assignment?.advisor || null;
      setAdvisor(currentAdvisor);
      if (currentAdvisor && !currentAdvisor.offersOnline) {
        setMeetingType("in_person");
      }
    } catch (err) {
      if (err?.name === "AbortError") return;
      setAdvisor(null);
    }

    if (currentAdvisor?.id) {
      try {
        const slotList = await listAvailableSlots(currentAdvisor.id, undefined, signal);
        const normalizedSlots = Array.isArray(slotList) ? slotList : [];
        setSlots(normalizedSlots);
        if (normalizedSlots.length > 0) {
          setSelectedSlotKey(`${normalizedSlots[0].officeHourId}__${normalizedSlots[0].startAt}`);
        } else {
          setSelectedSlotKey("");
        }
      } catch (err) {
        if (err?.name === "AbortError") return;
        setSlots([]);
      }
    } else {
      setSlots([]);
    }

    try {
      const query = filterValue ? { status: filterValue } : undefined;
      const apptList = await listAppointments(query, signal);
      setAppointments(Array.isArray(apptList) ? apptList : []);
    } catch (err) {
      if (err?.name === "AbortError") return;
      setAppointments([]);
      setFeedback({
        type: "error",
        text: err?.message || "Randevular yüklenemedi.",
      });
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();

    async function init() {
      await loadAll(statusFilter, controller.signal);
      if (cancelled) return;
    }

    init();

    return () => {
      cancelled = true;
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter]);

  const selectedSlot = slots.find((s) => `${s.officeHourId}__${s.startAt}` === selectedSlotKey) || null;

  async function handleCreateRequest(e) {
    e.preventDefault();
    if (!selectedSlot) {
      setFeedback({ type: "error", text: "Lütfen uygun bir randevu saati seç." });
      return;
    }

    setSubmitting(true);
    setFeedback(null);
    try {
      const payload = {
        officeHourId: selectedSlot.officeHourId,
        startAt: selectedSlot.startAt,
        meetingType,
      };
      if (note.trim()) payload.note = note.trim();

      await requestAppointment(payload);
      setNote("");
      setFeedback({ type: "success", text: "Randevu talebin gönderildi." });
      await loadAll(statusFilter);
    } catch (err) {
      setFeedback({
        type: "error",
        text: err?.message || "Randevu talebi gönderilemedi.",
      });
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCancelSubmit(e, appointmentId) {
    e.preventDefault();
    if (cancelReason.trim().length < 5) {
      setFeedback({ type: "error", text: "İptal gerekçesi en az 5 karakter olmalıdır." });
      return;
    }

    setCancelling(true);
    setFeedback(null);
    try {
      await cancelAppointment(appointmentId, { reason: cancelReason.trim() });
      setCancelTargetId(null);
      setCancelReason("");
      setFeedback({ type: "success", text: "Randevu iptal edildi." });
      await loadAll(statusFilter);
    } catch (err) {
      setFeedback({
        type: "error",
        text: err?.message || "Randevu iptal edilemedi.",
      });
    } finally {
      setCancelling(false);
    }
  }

  async function handleDownloadIcs(appointmentId) {
    setFeedback(null);
    try {
      const blob = await downloadAppointmentCalendar(appointmentId);
      if (!blob) {
        setFeedback({ type: "error", text: "Takvim dosyası boş döndü." });
        return;
      }
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `appointment-${appointmentId}.ics`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setFeedback({
        type: "error",
        text: err?.message || ".ics takvim dosyası indirilemedi.",
      });
    }
  }

  return (
    <section className="card">
      <div className="profile-header">
        <div>
          <span className="eyebrow">Student · #95</span>
          <h1>Appointments</h1>
          <p className="muted">
            {advisor
              ? `Danışmanın: ${advisor.fullName} · Aynı anda en fazla 1 aktif (REQUESTED / CONFIRMED) randevu alınabilir.`
              : "Danışman ataması yapıldığında uygun slotlar listelenir."}
          </p>
        </div>
        <button type="button" className="button" onClick={() => loadAll(statusFilter)}>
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
        <p className="muted">Randevu bilgileri yükleniyor...</p>
      ) : (
        <div className="profile-layout">
          <div className="cv-box">
            <h2>Yeni Randevu Talebi</h2>
            {!advisor ? (
              <p className="muted" style={{ margin: 0 }}>
                Henüz atanmış bir danışmanın yok. Eşleşme tamamlandığında buradan saat seçebilirsin.
              </p>
            ) : slots.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                Şu anda uygun 30 dakikalık slot bulunmuyor.
              </p>
            ) : (
              <form className="form" onSubmit={handleCreateRequest}>
                <div className="field">
                  <label htmlFor="slot-select" className="field__label">
                    Uygun Saat Dilimi
                  </label>
                  <select
                    id="slot-select"
                    className="field__input"
                    value={selectedSlotKey}
                    onChange={(e) => setSelectedSlotKey(e.target.value)}
                  >
                    {slots.map((slot) => {
                      const key = `${slot.officeHourId}__${slot.startAt}`;
                      return (
                        <option key={key} value={key}>
                          {formatDateTime(slot.startAt)} - {formatDateTime(slot.endAt)}
                          {slot.location ? ` (${slot.location})` : ""}
                        </option>
                      );
                    })}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="meeting-type" className="field__label">
                    Görüşme Türü
                  </label>
                  <select
                    id="meeting-type"
                    className="field__input"
                    value={meetingType}
                    onChange={(e) => setMeetingType(e.target.value)}
                  >
                    <option value="in_person">Yüz Yüze (in_person)</option>
                    {advisor.offersOnline && <option value="online">Online (online)</option>}
                  </select>
                  {!advisor.offersOnline && (
                    <span className="field__hint">
                      Danışmanın yalnızca yüz yüze görüşme sunuyor.
                    </span>
                  )}
                </div>

                <div className="field">
                  <label htmlFor="appointment-note" className="field__label">
                    Not (İsteğe bağlı, en fazla 500 karakter)
                  </label>
                  <textarea
                    id="appointment-note"
                    rows={3}
                    maxLength={500}
                    className="field__input"
                    placeholder="Görüşmek istediğin konuyu kısaca yaz..."
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                  />
                </div>

                <button
                  type="submit"
                  className="button button--primary"
                  disabled={submitting || !selectedSlot}
                >
                  {submitting ? "Gönderiliyor..." : "Randevu Talebi Gönder"}
                </button>
              </form>
            )}
          </div>

          <div className="cv-box">
            <div className="profile-header">
              <h2>Randevularım</h2>
              <select
                aria-label="Duruma göre filtrele"
                className="field__input"
                style={{ width: "auto" }}
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="">Tümü</option>
                {Object.keys(STATUS_LABELS).map((st) => (
                  <option key={st} value={st}>
                    {STATUS_LABELS[st]}
                  </option>
                ))}
              </select>
            </div>

            {appointments.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>Gösterilecek randevu bulunamadı.</p>
            ) : (
              <div className="form">
                {appointments.map((appt) => {
                  const badgeClass = STATUS_BADGE[appt.status] || "badge--waiting";
                  const cancellable = canStudentCancel(appt);
                  const isCancellingThis = cancelTargetId === appt.id;

                  return (
                    <div key={appt.id} className="cv-box">
                      <div className="profile-header">
                        <div className="cv-box__meta">
                          <strong>{formatDateTime(appt.startAt)}</strong>
                          <span className="muted">
                            Tür: {appt.meetingType === "online" ? "Online" : "Yüz Yüze"}
                            {appt.location ? ` · Konum: ${appt.location}` : ""}
                          </span>
                        </div>
                        <span className={`badge ${badgeClass}`}>
                          {STATUS_LABELS[appt.status] || appt.status}
                        </span>
                      </div>

                      {appt.meetingLink && (
                        <p className="muted" style={{ margin: 0 }}>
                          Toplantı Linki:{" "}
                          <a href={appt.meetingLink} target="_blank" rel="noreferrer">
                            {appt.meetingLink}
                          </a>
                        </p>
                      )}

                      {appt.note && (
                        <p className="muted" style={{ margin: 0 }}>
                          Notun: {appt.note}
                        </p>
                      )}

                      {appt.rejectionReason && (
                        <p className="field__error" style={{ margin: 0 }}>
                          Red gerekçesi: {appt.rejectionReason}
                        </p>
                      )}

                      {appt.cancellationReason && (
                        <p className="field__error" style={{ margin: 0 }}>
                          İptal gerekçesi ({appt.cancelledBy || "taraf"}): {appt.cancellationReason}
                        </p>
                      )}

                      <div className="button-row">
                        {appt.status === "CONFIRMED" && (
                          <button
                            type="button"
                            className="button button--small"
                            onClick={() => handleDownloadIcs(appt.id)}
                          >
                            Takvime Ekle (.ics)
                          </button>
                        )}

                        {cancellable && !isCancellingThis && (
                          <button
                            type="button"
                            className="button button--danger button--small"
                            onClick={() => {
                              setCancelTargetId(appt.id);
                              setCancelReason("");
                            }}
                          >
                            Randevuyu İptal Et
                          </button>
                        )}
                      </div>

                      {isCancellingThis && (
                        <form
                          className="form"
                          onSubmit={(e) => handleCancelSubmit(e, appt.id)}
                        >
                          <div className="field">
                            <label
                              htmlFor={`cancel-reason-${appt.id}`}
                              className="field__label"
                            >
                              İptal Gerekçesi (en az 5 karakter)
                            </label>
                            <input
                              id={`cancel-reason-${appt.id}`}
                              type="text"
                              minLength={5}
                              maxLength={500}
                              required
                              className="field__input"
                              placeholder="Neden iptal ediyorsun?"
                              value={cancelReason}
                              onChange={(e) => setCancelReason(e.target.value)}
                            />
                          </div>
                          <div className="button-row">
                            <button
                              type="submit"
                              className="button button--danger button--small"
                              disabled={cancelling}
                            >
                              {cancelling ? "İptal Ediliyor..." : "İptali Onayla"}
                            </button>
                            <button
                              type="button"
                              className="button button--small"
                              onClick={() => {
                                setCancelTargetId(null);
                                setCancelReason("");
                              }}
                            >
                              Vazgeç
                            </button>
                          </div>
                        </form>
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