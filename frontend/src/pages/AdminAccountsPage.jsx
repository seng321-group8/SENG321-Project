import { useEffect, useState } from "react";

import { createAdvisorAccount, listAdvisors, listDepartments } from "../api/endpoints.js";
import { errorMessage } from "../utils/appointments.js";

// openapi.yaml AdvisorAccountInput: name.surname or n.surname on ankarabilim.edu.tr (D-14).
const ADVISOR_EMAIL = /^[a-z]+(\.[a-z]+)+@ankarabilim\.edu\.tr$/;
const GRID = { display: "grid", gridTemplateColumns: "minmax(0, 2fr) minmax(0, 1.4fr) minmax(0, 1fr)", alignItems: "center", gap: 12 };
const EMPTY_FORM = { fullName: "", email: "", departmentId: "", quota: "20" };

function validateAdvisorForm(form) {
  const errors = {};
  const name = form.fullName.trim();
  if (name.length < 2 || name.length > 100) errors.fullName = "Enter the full name (2-100 characters).";
  if (!ADVISOR_EMAIL.test(form.email.trim().toLowerCase())) {
    errors.email = "Use the school address: first.last@ankarabilim.edu.tr";
  }
  if (!form.departmentId) errors.departmentId = "Select a department.";
  const quota = Number(form.quota);
  if (!Number.isInteger(quota) || quota < 1 || quota > 500) errors.quota = "Enter 1-500.";
  return errors;
}

// Screen B4 in docs/ux/advisor-admin-screens.md (FR-07, FR-08, US-05).
// Students are not created here; they register themselves.
export default function AdminAccountsPage() {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [advisors, setAdvisors] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [search, setSearch] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [success, setSuccess] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      try {
        const [advisorList, departmentList] = await Promise.all([
          listAdvisors(controller.signal),
          listDepartments(controller.signal),
        ]);
        if (controller.signal.aborted) return;
        setAdvisors(Array.isArray(advisorList) ? advisorList : []);
        setDepartments(Array.isArray(departmentList) ? departmentList : []);
      } catch (err) {
        if (controller.signal.aborted) return;
        setLoadError(errorMessage(err, "Could not load the advisor accounts."));
      }
      if (!controller.signal.aborted) setLoading(false);
    }

    void load();
    return () => controller.abort();
  }, []);

  const term = search.trim().toLowerCase();
  const shown = advisors
    .filter((a) => !term || `${a.fullName} ${a.email || ""} ${a.department?.name || ""}`.toLowerCase().includes(term))
    .sort((a, b) => a.fullName.localeCompare(b.fullName));

  function update(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
    setErrors((prev) => ({ ...prev, [field]: undefined }));
  }

  async function handleCreate(event) {
    event.preventDefault();
    const next = validateAdvisorForm(form);
    setErrors(next);
    setSubmitError("");
    setSuccess("");
    if (Object.keys(next).length) return;
    setSaving(true);
    try {
      const created = await createAdvisorAccount({
        fullName: form.fullName.trim(),
        email: form.email.trim().toLowerCase(),
        departmentId: form.departmentId,
        quota: Number(form.quota),
      });
      if (created) setAdvisors((prev) => [...prev, created]);
      setSuccess(`Account created. A verification e-mail was sent to ${form.email.trim().toLowerCase()}.`);
      setForm(EMPTY_FORM);
      setFormOpen(false);
    } catch (err) {
      setSubmitError(errorMessage(err, "The account could not be created.")); // 409 e-mail already registered
    } finally {
      setSaving(false);
    }
  }

  const fieldClass = (name) => (errors[name] ? "field__input field__input--error" : "field__input");

  return (
    <section className="card card--wide">
      <h1 className="section-title">Advisor Accounts</h1>

      <div className="form">
        <div className="alert alert--info">
          <p>Create advisor accounts. Students register themselves with their school e-mail.</p>
        </div>

        <div className="inline-form">
          <div className="field">
            <label htmlFor="search" className="sr-only">
              Search advisors
            </label>
            <input
              id="search"
              className="field__input"
              placeholder="Search advisors..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
          <button type="button" className="button button--primary" onClick={() => setFormOpen((open) => !open)}>
            {formOpen ? "Close" : "+ Add Advisor"}
          </button>
        </div>

        {success && (
          <div className="alert alert--success" role="status">
            <p>{success}</p>
          </div>
        )}

        {formOpen && (
          <form className="form row-card" onSubmit={handleCreate} noValidate>
            <div className="inline-form" style={{ alignItems: "flex-start" }}>
              <div className="field">
                <label htmlFor="adv-name" className="field__label">
                  Full Name
                </label>
                <input
                  id="adv-name"
                  className={fieldClass("fullName")}
                  value={form.fullName}
                  onChange={(event) => update("fullName", event.target.value)}
                />
                {errors.fullName && <span className="field__error">{errors.fullName}</span>}
              </div>
              <div className="field">
                <label htmlFor="adv-email" className="field__label">
                  School e-mail
                </label>
                <input
                  id="adv-email"
                  type="email"
                  className={fieldClass("email")}
                  value={form.email}
                  onChange={(event) => update("email", event.target.value)}
                />
                <span className="field__hint field__hint--right">first.last@ankarabilim.edu.tr</span>
                {errors.email && <span className="field__error">{errors.email}</span>}
              </div>
            </div>
            <div className="inline-form">
              <div className="field">
                <label htmlFor="adv-dept" className="field__label">
                  Department
                </label>
                <select
                  id="adv-dept"
                  className={fieldClass("departmentId")}
                  value={form.departmentId}
                  onChange={(event) => update("departmentId", event.target.value)}
                >
                  <option value="">Select a department</option>
                  {departments.map((dept) => (
                    <option key={dept.id} value={dept.id}>
                      {dept.name}
                    </option>
                  ))}
                </select>
                {errors.departmentId && <span className="field__error">{errors.departmentId}</span>}
              </div>
              <div className="field" style={{ flex: "0 1 110px" }}>
                <label htmlFor="adv-quota" className="field__label">
                  Quota
                </label>
                <input
                  id="adv-quota"
                  type="number"
                  min={1}
                  max={500}
                  className={fieldClass("quota")}
                  value={form.quota}
                  onChange={(event) => update("quota", event.target.value)}
                />
                {errors.quota && <span className="field__error">{errors.quota}</span>}
              </div>
            </div>
            {submitError && (
              <div className="alert alert--error" role="alert">
                <p>{submitError}</p>
              </div>
            )}
            <button type="submit" className="button button--primary" disabled={saving}>
              {saving ? "Creating..." : "Create and Send Verification E-mail"}
            </button>
          </form>
        )}

        {loadError && (
          <div className="alert alert--error" role="alert">
            <p>{loadError}</p>
          </div>
        )}
      </div>

      {loading ? (
        <p className="muted">Loading...</p>
      ) : (
        <div className="list" style={{ marginTop: 22 }}>
          {shown.length === 0 && <p className="muted">No advisors found.</p>}
          {shown.length > 0 && (
            <div className="muted" style={{ ...GRID, padding: "0 18px", fontWeight: 600 }}>
              <span>Advisor</span>
              <span>Department</span>
              <span>Students / Quota</span>
            </div>
          )}
          {shown.map((advisor) => (
            <div key={advisor.id} className="row-card">
              <div style={GRID}>
                <span>
                  {advisor.fullName}
                  {advisor.email && (
                    <>
                      <br />
                      <span className="muted">({advisor.email})</span>
                    </>
                  )}
                  <br />
                  <span className={`badge ${advisor.status === "ACTIVE" ? "badge--success" : "badge--warning"}`}>
                    {advisor.status === "ACTIVE" ? "Active" : "Pending verification"}
                  </span>
                </span>
                <span>{advisor.department?.name || "-"}</span>
                <span>
                  {advisor.studentCount} / {advisor.quota}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
