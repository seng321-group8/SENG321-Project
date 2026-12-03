import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getMyAdvisor } from "../api/endpoints.js";

function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("tr-TR", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export default function StudentAdvisorPage() {
  const [assignment, setAssignment] = useState(null);
  const [loading, setLoading] = useState(true);
  const [notMatched, setNotMatched] = useState(false);
  const [error, setError] = useState("");

  async function loadAdvisor(signal) {
    setLoading(true);
    setError("");
    setNotMatched(false);
    try {
      const data = await getMyAdvisor(signal);
      setAssignment(data);
    } catch (err) {
      if (err?.name === "AbortError") return;
      if (err?.status === 404 || err?.code === "NOT_MATCHED_YET") {
        setAssignment(null);
        setNotMatched(true);
      } else {
        setError(err?.message || "Danışman bilgisi alınamadı.");
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();

    async function init() {
      await loadAdvisor(controller.signal);
      if (cancelled) return;
    }

    init();

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, []);

  if (loading) {
    return (
      <section className="card">
        <span className="eyebrow">Student · #95</span>
        <h1>My Advisor</h1>
        <p className="muted">Danışman eşleşme bilgisi yükleniyor...</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="card">
        <span className="eyebrow">Student · #95</span>
        <h1>My Advisor</h1>
        <div className="alert alert--error" role="alert">
          <p>{error}</p>
        </div>
        <button type="button" className="button button--primary" onClick={() => loadAdvisor()}>
          Tekrar Dene
        </button>
      </section>
    );
  }

  if (notMatched || !assignment?.advisor) {
    return (
      <section className="card">
        <div className="profile-header">
          <div>
            <span className="eyebrow">Student · #95</span>
            <h1>My Advisor</h1>
          </div>
          <span className="badge badge--waiting">Waiting</span>
        </div>
        <div className="alert alert--info">
          <p>Henüz bir akademik danışmanla eşleşmedin. Haftalık eşleştirme Pazar 22:00&apos;de çalışır.</p>
        </div>
        <div className="button-row">
          <Link to="/student/profile" className="button button--primary">
            Profilimi Güncelle
          </Link>
          <button type="button" className="button" onClick={() => loadAdvisor()}>
            Yenile
          </button>
        </div>
      </section>
    );
  }

  const { advisor, assignedAt, matchReasons } = assignment;
  const commonInterests = matchReasons?.commonInterests || [];
  const servedYears = advisor?.servedYears || [];

  return (
    <section className="card">
      <div className="profile-header">
        <div>
          <span className="eyebrow">Student · #95</span>
          <h1>My Advisor</h1>
          <p className="muted">Atanma zamanı: {formatDateTime(assignedAt)}</p>
        </div>
        <span className="badge badge--matched">Matched</span>
      </div>

      <div className="profile-layout">
        <div className="form">
          <div className="cv-box">
            <div className="cv-box__meta">
              <h2>{advisor.fullName}</h2>
              {advisor.email && <span className="muted">{advisor.email}</span>}
              {advisor.department?.name && (
                <span className="muted">Bölüm: {advisor.department.name}</span>
              )}
              <span className="muted">
                Görüşme türü: {advisor.offersOnline ? "Online ve Yüz Yüze" : "Yalnızca Yüz Yüze"}
              </span>
              {servedYears.length > 0 && (
                <span className="muted">Hizmet verdiği sınıflar: {servedYears.join(", ")}</span>
              )}
            </div>
            {advisor.bio && <p className="muted" style={{ margin: 0 }}>{advisor.bio}</p>}
          </div>

          <div className="cv-box">
            <h2>Danışmanın İlgi Alanları</h2>
            <div className="chip-grid">
              {(advisor.interests || []).length > 0 ? (
                advisor.interests.map((item) => (
                  <span key={item.id || item.name} className="chip">
                    {item.name}
                  </span>
                ))
              ) : (
                <span className="muted">İlgi alanı belirtilmemiş.</span>
              )}
            </div>
          </div>
        </div>

        <aside className="profile-side">
          <div className="cv-box">
            <h2>Neden Eşleştik? (Match Reasons)</h2>
            {matchReasons ? (
              <>
                <div className="cv-box__meta">
                  <span>
                    <strong>Eşleşme Skoru:</strong> {matchReasons.score ?? "-"}
                  </span>
                  <span>
                    <strong>Eşleştirme Turu (Round):</strong> {matchReasons.round ?? "-"}
                  </span>
                  <span>
                    <strong>Aynı Bölüm:</strong> {matchReasons.sameDepartment ? "Evet" : "Hayır"}
                  </span>
                  <span>
                    <strong>Sınıfına Hizmet Veriyor:</strong>{" "}
                    {matchReasons.servesStudentYear ? "Evet" : "Hayır"}
                  </span>
                </div>

                <div>
                  <span className="field__label">Ortak İlgi Alanları</span>
                  <div className="chip-grid" style={{ marginTop: "8px" }}>
                    {commonInterests.length > 0 ? (
                      commonInterests.map((item) => (
                        <span key={item.id || item.name} className="chip chip--selected">
                          {item.name}
                        </span>
                      ))
                    ) : (
                      <span className="muted">Ortak ilgi alanı bulunmuyor.</span>
                    )}
                  </div>
                </div>
              </>
            ) : (
              <p className="muted" style={{ margin: 0 }}>Eşleşme gerekçesi bilgisi bulunamadı.</p>
            )}
          </div>

          <div className="button-row">
            <Link to="/student/appointments" className="button button--primary button--full">
              Randevu Al
            </Link>
            <Link to="/student/advisor-change" className="button button--full">
              Danışman Değişiklik Talebi
            </Link>
          </div>
        </aside>
      </div>
    </section>
  );
}