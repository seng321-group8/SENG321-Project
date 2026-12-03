import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ApiError } from "../api/client.js";
import { getMyAdvisor, getMyStudentProfile } from "../api/endpoints.js";
import { errorMessage, formatLongDateTime } from "../utils/appointments.js";

const YEAR_NAMES = { 1: "1st-year", 2: "2nd-year", 3: "3rd-year", 4: "4th-year" };

function isNotMatched(err) {
  return err instanceof ApiError && (err.status === 404 || err.code === "NOT_MATCHED_YET");
}

// Screen 3 / 3b in docs/ux/student-screens.md (FR-20, FR-21, US-12).
export default function StudentAdvisorPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [assignment, setAssignment] = useState(null);
  const [profile, setProfile] = useState(null);
  const [hasProfile, setHasProfile] = useState(true);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError("");
      const [advisorRes, profileRes] = await Promise.allSettled([
        getMyAdvisor(controller.signal),
        getMyStudentProfile(controller.signal),
      ]);
      if (controller.signal.aborted) return;

      if (profileRes.status === "fulfilled") {
        setProfile(profileRes.value);
      } else if (profileRes.reason instanceof ApiError && profileRes.reason.status === 404) {
        setHasProfile(false);
      }

      if (advisorRes.status === "fulfilled") {
        setAssignment(advisorRes.value);
      } else if (!isNotMatched(advisorRes.reason)) {
        setError(errorMessage(advisorRes.reason, "Could not load your advisor."));
      }
      setLoading(false);
    }

    load();
    return () => controller.abort();
  }, []);

  if (loading) {
    return (
      <div className="profile-center">
        <section className="card profile-card">
          <p className="muted">Loading your advisor...</p>
        </section>
      </div>
    );
  }

  if (error) {
    return (
      <div className="profile-center">
        <section className="card profile-card">
          <h1 className="profile-card__title">My Assigned Advisor</h1>
          <div className="alert alert--error" role="alert">
            <p>{error}</p>
          </div>
        </section>
      </div>
    );
  }

  if (!assignment) {
    return (
      <div className="profile-center">
        <section className="card profile-card">
          <h1 className="profile-card__title">Waiting for Advisor Match</h1>
          {hasProfile ? (
            <div className="callout">
              <p>
                You are waiting for a match. Next matching run:{" "}
                {profile?.nextAssignmentAt ? `${formatLongDateTime(profile.nextAssignmentAt)}.` : "Sunday, 22:00."}
              </p>
            </div>
          ) : (
            <div className="alert alert--info">
              <p>
                Complete your <Link to="/student/profile">profile</Link> first. Students are matched every
                Sunday at 22:00.
              </p>
            </div>
          )}
        </section>
      </div>
    );
  }

  const { advisor, matchReasons } = assignment;
  const interests = (advisor.interests || []).map((item) => item.name).join(", ");
  const common = (matchReasons?.commonInterests || []).map((item) => item.name).join(", ");

  return (
    <div className="profile-center">
      <section className="card profile-card">
        <h1 className="profile-card__title">My Assigned Advisor</h1>

        <div className="form">
          <div className="row-card">
            <p className="row-card__title">{advisor.fullName}</p>
            <p className="row-card__meta">
              Department: {advisor.department?.name || "-"} • Preference:{" "}
              {advisor.offersOnline ? "Online & In-person" : "In-person"}
            </p>
            {advisor.email && <p className="row-card__meta">{advisor.email}</p>}
            {advisor.bio && (
              <p className="row-card__meta">
                <strong>Bio:</strong> {advisor.bio}
              </p>
            )}
            {interests && (
              <p className="row-card__meta">
                <strong>Interests:</strong> {interests}
              </p>
            )}
          </div>

          {matchReasons && (
            <div className="callout">
              <p>Why you were matched</p>
              <ul>
                {common && <li>Shared interests: {common}</li>}
                {matchReasons.sameDepartment && <li>Same department: {advisor.department?.name}</li>}
                {matchReasons.servesStudentYear && (
                  <li>Serves {YEAR_NAMES[profile?.year] || "your year's"} students</li>
                )}
                {!common && !matchReasons.sameDepartment && !matchReasons.servesStudentYear && (
                  <li>Assigned to the advisor with the most free places (round {matchReasons.round})</li>
                )}
              </ul>
            </div>
          )}

          {assignment.assignedAt && (
            <p className="row-card__meta">Assigned on {formatLongDateTime(assignment.assignedAt)}.</p>
          )}

          <div className="toggle-group">
            <Link to="/student/appointments" className="button button--primary">
              Request Appointment
            </Link>
            <Link to="/student/advisor-change" className="button">
              Request Advisor Change
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
