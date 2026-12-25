import { useEffect, useState } from "react";

import { downloadStudentCv, listMyStudents } from "../api/endpoints.js";
import { downloadBlob, errorMessage } from "../utils/appointments.js";

const YEAR_LABEL = { 1: "1st Year", 2: "2nd Year", 3: "3rd Year", 4: "4th Year" };

// Screen A3 in docs/ux/advisor-admin-screens.md (FR-31, FR-40, US-18).
// Year and GPA are visible only to the assigned advisor. The CV can be downloaded (US-24, #168); an in-page
// preview is outside the Sprint 3 MVP (D-30).
export default function AdvisorAdviseesPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [students, setStudents] = useState([]);
  const [cvBusyId, setCvBusyId] = useState(null);
  const [cvError, setCvError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError("");
      try {
        const list = await listMyStudents(controller.signal);
        if (controller.signal.aborted) return;
        const sorted = (Array.isArray(list) ? list : []).sort((a, b) => a.fullName.localeCompare(b.fullName));
        setStudents(sorted);
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(errorMessage(err, "Could not load your advisees."));
      }
      if (!controller.signal.aborted) setLoading(false);
    }

    void load();
    return () => controller.abort();
  }, []);

  async function handleCvDownload(student) {
    setCvError("");
    setCvBusyId(student.studentId);
    try {
      const blob = await downloadStudentCv(student.studentId);
      if (!blob) {
        setCvError(`${student.fullName}'s CV could not be downloaded.`);
        return;
      }
      downloadBlob(blob, `cv-${student.studentNo}.pdf`);
    } catch (err) {
      setCvError(errorMessage(err, "The CV could not be downloaded."));
    } finally {
      setCvBusyId(null);
    }
  }

  return (
    <section className="card card--wide">
      <h1 className="profile-card__title">Assigned Advisees</h1>

      {loading && <p className="muted">Loading your advisees...</p>}
      {error && (
        <div className="alert alert--error" role="alert">
          <p>{error}</p>
        </div>
      )}
      {cvError && (
        <div className="alert alert--error" role="alert">
          <p>{cvError}</p>
        </div>
      )}
      {!loading && !error && students.length === 0 && (
        <p className="muted">No students are assigned to you yet. Matching runs every Sunday at 22:00.</p>
      )}

      {!loading && students.length > 0 && (
        <>
          <p className="muted">
            {students.length} {students.length === 1 ? "student" : "students"}
          </p>
          <div className="list">
            {students.map((student) => (
              <div key={student.studentId} className="row-card">
                <div className="row-card__head">
                  <span className="row-card__title">{student.fullName}</span>
                  <span className="muted">s{student.studentNo}@ankarabilim.edu.tr</span>
                </div>
                <p className="row-card__meta">
                  {student.department?.name || "-"} • {YEAR_LABEL[student.year] || `Year ${student.year}`}
                  {typeof student.gpa === "number" ? ` • GPA: ${student.gpa.toFixed(2)}` : ""}
                </p>
                <div className="row-card__actions">
                  {student.hasCv ? (
                    <button
                      type="button"
                      className="button button--small"
                      disabled={cvBusyId === student.studentId}
                      onClick={() => handleCvDownload(student)}
                    >
                      {cvBusyId === student.studentId ? "Downloading..." : "Download CV"}
                    </button>
                  ) : (
                    <span className="muted">No CV uploaded</span>
                  )}
                </div>
                {student.interests?.length > 0 && (
                  <div className="interest-row">
                    {student.interests.map((interest) => (
                      <span key={interest.id} className="interest-pill">
                        {interest.name}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
