import { useEffect, useState } from "react";

import {
  createOfficeHour,
  deleteOfficeHour,
  getMyAdvisorProfile,
  listInterests,
  listMyOfficeHours,
  saveMyAdvisorProfile,
} from "../api/endpoints.js";
import { WEEKDAYS, errorMessage, validateOfficeHour } from "../utils/appointments.js";
import { MAX_INTERESTS } from "../validation/studentValidation.js";

const YEARS = [
  { value: 1, label: "1st Year" },
  { value: 2, label: "2nd Year" },
  { value: 3, label: "3rd Year" },
  { value: 4, label: "4th Year" },
];
const MAX_BIO = 1000;
const DAY_LABEL = Object.fromEntries(WEEKDAYS.map((day) => [day.value, day.label]));

// Screen A1 in docs/ux/advisor-admin-screens.md (FR-12, FR-13, FR-23, US-07, US-14).
// Google Calendar (US-21, US-22) is outside the Sprint 3 MVP (D-30).
export default function AdvisorProfilePage() {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [profile, setProfile] = useState(null);
  const [allInterests, setAllInterests] = useState([]);

  const [bio, setBio] = useState("");
  const [servedYears, setServedYears] = useState([]);
  const [offersOnline, setOffersOnline] = useState(false);
  const [interestIds, setInterestIds] = useState([]);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [profileErrors, setProfileErrors] = useState({});
  const [profileMessage, setProfileMessage] = useState({ type: "", text: "" });
  const [saving, setSaving] = useState(false);

  const [officeHours, setOfficeHours] = useState([]);
  const [hourForm, setHourForm] = useState({ dayOfWeek: "1", startTime: "14:00", endTime: "15:00", location: "" });
  const [hourError, setHourError] = useState("");
  const [hourBusy, setHourBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setLoadError("");
      try {
        const [me, interests, hours] = await Promise.all([
          getMyAdvisorProfile(controller.signal),
          listInterests(undefined, controller.signal),
          listMyOfficeHours(controller.signal),
        ]);
        if (controller.signal.aborted) return;
        setProfile(me);
        setBio(me?.bio || "");
        setServedYears(Array.isArray(me?.servedYears) ? me.servedYears : []);
        setOffersOnline(Boolean(me?.offersOnline));
        setInterestIds(Array.isArray(me?.interests) ? me.interests.map((item) => item.id) : []);
        setAllInterests(Array.isArray(interests) ? interests : []);
        setOfficeHours(Array.isArray(hours) ? hours : []);
      } catch (err) {
        if (controller.signal.aborted) return;
        setLoadError(errorMessage(err, "Could not load your profile."));
      }
      if (!controller.signal.aborted) setLoading(false);
    }

    void load();
    return () => controller.abort();
  }, []);

  // Interests already on the profile stay visible even if the administrator deactivated them (D-25).
  const interestById = new Map(allInterests.map((item) => [item.id, item]));
  (profile?.interests || []).forEach((item) => {
    if (!interestById.has(item.id)) interestById.set(item.id, item);
  });
  const selected = interestIds.map((id) => interestById.get(id)).filter(Boolean);
  const available = [...interestById.values()].filter((item) => !interestIds.includes(item.id) && item.active !== false);

  function toggleYear(year) {
    setProfileErrors((prev) => ({ ...prev, servedYears: undefined }));
    setServedYears((prev) => (prev.includes(year) ? prev.filter((y) => y !== year) : [...prev, year].sort((a, b) => a - b)));
  }

  function addInterest(id) {
    setProfileErrors((prev) => ({ ...prev, interestIds: undefined }));
    setInterestIds((prev) => {
      if (prev.includes(id) || prev.length >= MAX_INTERESTS) return prev;
      const next = [...prev, id];
      if (next.length >= MAX_INTERESTS) setPickerOpen(false);
      return next;
    });
  }

  function removeInterest(id) {
    setInterestIds((prev) => prev.filter((item) => item !== id));
  }

  async function handleSaveProfile(event) {
    event.preventDefault();
    const errors = {};
    if (servedYears.length === 0) errors.servedYears = "Select at least 1 year.";
    if (interestIds.length < 1) errors.interestIds = "Select at least 1 interest.";
    if (interestIds.length > MAX_INTERESTS) errors.interestIds = `Select at most ${MAX_INTERESTS} interests.`;
    if (bio.length > MAX_BIO) errors.bio = `Use at most ${MAX_BIO} characters.`;
    setProfileErrors(errors);
    setProfileMessage({ type: "", text: "" });
    if (Object.keys(errors).length) return;

    setSaving(true);
    try {
      const saved = await saveMyAdvisorProfile({ bio: bio.trim(), servedYears, offersOnline, interestIds });
      if (saved) setProfile(saved);
      setProfileMessage({ type: "success", text: "Profile saved." });
    } catch (err) {
      setProfileMessage({ type: "error", text: errorMessage(err, "The profile could not be saved.") });
    } finally {
      setSaving(false);
    }
  }

  async function handleAddHour(event) {
    event.preventDefault();
    const problem = validateOfficeHour(hourForm);
    setHourError(problem);
    if (problem) return;
    setHourBusy(true);
    try {
      const body = { dayOfWeek: Number(hourForm.dayOfWeek), startTime: hourForm.startTime, endTime: hourForm.endTime };
      if (hourForm.location.trim()) body.location = hourForm.location.trim();
      const created = await createOfficeHour(body);
      setOfficeHours((prev) =>
        [...prev, created].sort((a, b) => a.dayOfWeek - b.dayOfWeek || a.startTime.localeCompare(b.startTime)),
      );
    } catch (err) {
      setHourError(errorMessage(err, "The office hour could not be added.")); // 409 when it overlaps
    } finally {
      setHourBusy(false);
    }
  }

  async function handleDeleteHour(id) {
    setHourError("");
    setHourBusy(true);
    try {
      await deleteOfficeHour(id);
      setOfficeHours((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setHourError(errorMessage(err, "The office hour could not be deleted."));
    } finally {
      setHourBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="profile-center">
        <section className="card profile-card">
          <p className="muted">Loading your profile...</p>
        </section>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="profile-center">
        <section className="card profile-card">
          <div className="alert alert--error" role="alert">
            <p>{loadError}</p>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="profile-center">
      <section className="card profile-card">
        <h1 className="profile-card__title">Advisor Profile &amp; Office Hours</h1>

        <form className="form" onSubmit={handleSaveProfile} noValidate>
          <div className="field">
            <label htmlFor="bio" className="field__label">
              Bio &amp; Specification
            </label>
            <textarea
              id="bio"
              rows={3}
              maxLength={MAX_BIO}
              className={profileErrors.bio ? "field__input field__input--error" : "field__input"}
              placeholder="A short introduction shown to your students"
              value={bio}
              onChange={(event) => setBio(event.target.value)}
            />
            {profileErrors.bio && <span className="field__error">{profileErrors.bio}</span>}
          </div>

          <div className="field">
            <span className="field__label">Eligible Student Years</span>
            <div className="checkbox-row" role="group" aria-label="Eligible student years">
              {YEARS.map((year) => (
                <button
                  key={year.value}
                  type="button"
                  className={servedYears.includes(year.value) ? "button button--small toggle--active" : "button button--small"}
                  aria-pressed={servedYears.includes(year.value)}
                  onClick={() => toggleYear(year.value)}
                >
                  {year.label}
                </button>
              ))}
            </div>
            {profileErrors.servedYears && <span className="field__error">{profileErrors.servedYears}</span>}
          </div>

          <div className="field">
            <label htmlFor="mode" className="field__label">
              Meeting Mode
            </label>
            <select
              id="mode"
              className="field__input"
              value={offersOnline ? "both" : "in_person"}
              onChange={(event) => setOffersOnline(event.target.value === "both")}
            >
              <option value="both">Online / In-person</option>
              <option value="in_person">In-person only</option>
            </select>
          </div>

          <div className="field">
            <span className="field__label">Interest Areas</span>
            <div className="interest-row">
              {selected.map((interest) => (
                <button
                  key={interest.id}
                  type="button"
                  className="interest-pill"
                  onClick={() => removeInterest(interest.id)}
                  aria-label={`Remove ${interest.name}`}
                >
                  <span>{interest.name}</span>
                  <span aria-hidden="true">×</span>
                </button>
              ))}
              {interestIds.length < MAX_INTERESTS && (
                <button
                  type="button"
                  className="interest-add-btn"
                  onClick={() => setPickerOpen((open) => !open)}
                  aria-expanded={pickerOpen}
                >
                  + Add Interest
                </button>
              )}
            </div>
            {pickerOpen && (
              <div className="interest-picker" role="listbox" aria-label="Available interests">
                {available.length === 0 ? (
                  <span className="field__hint">No more interest areas available.</span>
                ) : (
                  available.map((interest) => (
                    <button
                      key={interest.id}
                      type="button"
                      className="interest-picker__item"
                      onClick={() => addInterest(interest.id)}
                    >
                      {interest.name}
                    </button>
                  ))
                )}
              </div>
            )}
            <span className="field__hint">
              Select at least 1 interest (maximum {MAX_INTERESTS}).
            </span>
            {profileErrors.interestIds && <span className="field__error">{profileErrors.interestIds}</span>}
          </div>

          {profileMessage.text && (
            <div className={`alert alert--${profileMessage.type}`} role="status">
              <p>{profileMessage.text}</p>
            </div>
          )}

          <button type="submit" className="button button--primary button--full" disabled={saving}>
            {saving ? "Saving..." : "Save Profile"}
          </button>
        </form>

        <h2 className="section-title section-title--spaced">30-Min Office Hours Slots</h2>
        <div className="list">
          {officeHours.length === 0 && <p className="muted">No office hours yet. Students cannot book until you add one.</p>}
          {officeHours.map((hour) => (
            <div key={hour.id} className="row-card">
              <div className="row-card__head">
                <span>
                  <strong>{DAY_LABEL[hour.dayOfWeek] || hour.dayOfWeek}</strong> {hour.startTime} - {hour.endTime}
                  {hour.location ? ` • ${hour.location}` : ""}
                </span>
                <button
                  type="button"
                  className="button button--small button--danger"
                  onClick={() => handleDeleteHour(hour.id)}
                  disabled={hourBusy}
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>

        <form className="form" onSubmit={handleAddHour} noValidate style={{ marginTop: 18 }}>
          <div className="inline-form">
            <div className="field">
              <label htmlFor="day" className="field__label">
                Day
              </label>
              <select
                id="day"
                className="field__input"
                value={hourForm.dayOfWeek}
                onChange={(event) => setHourForm({ ...hourForm, dayOfWeek: event.target.value })}
              >
                {WEEKDAYS.map((day) => (
                  <option key={day.value} value={day.value}>
                    {day.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="start" className="field__label">
                Start
              </label>
              <input
                id="start"
                type="time"
                step={1800}
                className="field__input"
                value={hourForm.startTime}
                onChange={(event) => setHourForm({ ...hourForm, startTime: event.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="end" className="field__label">
                End
              </label>
              <input
                id="end"
                type="time"
                step={1800}
                className="field__input"
                value={hourForm.endTime}
                onChange={(event) => setHourForm({ ...hourForm, endTime: event.target.value })}
              />
            </div>
          </div>
          <div className="field">
            <label htmlFor="location" className="field__label">
              Location (for in-person meetings)
            </label>
            <input
              id="location"
              className="field__input"
              placeholder="Block B, Room 214"
              maxLength={200}
              value={hourForm.location}
              onChange={(event) => setHourForm({ ...hourForm, location: event.target.value })}
            />
          </div>
          {hourError && <span className="field__error">{hourError}</span>}
          <button type="submit" className="button" disabled={hourBusy}>
            + Add Office Hour
          </button>
        </form>
      </section>
    </div>
  );
}
