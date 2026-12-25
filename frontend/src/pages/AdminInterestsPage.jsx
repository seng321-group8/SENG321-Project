import { useEffect, useState } from "react";

import { createInterest, listInterests, updateInterest } from "../api/endpoints.js";
import { errorMessage } from "../utils/appointments.js";
import { MAX_INTERESTS } from "../validation/studentValidation.js";

const GRID = { display: "grid", gridTemplateColumns: "minmax(0, 2fr) minmax(0, 1fr) minmax(0, 2fr)", alignItems: "center", gap: 12 };

const MIN_NAME = 2;
const MAX_NAME = 50;

function checkName(value) {
  const name = value.trim();
  if (name.length < MIN_NAME || name.length > MAX_NAME) return `Use ${MIN_NAME}-${MAX_NAME} characters.`;
  return "";
}

// Screen B3 in docs/ux/advisor-admin-screens.md (FR-09, FR-10, US-04, D-25).
// A deactivated interest is not offered for new selections but stays on existing profiles.
export default function AdminInterestsPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [interests, setInterests] = useState([]);

  const [newName, setNewName] = useState("");
  const [addError, setAddError] = useState("");
  const [renameId, setRenameId] = useState(null);
  const [renameValue, setRenameValue] = useState("");
  const [rowError, setRowError] = useState("");
  const [busyId, setBusyId] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      try {
        const list = await listInterests({ includeInactive: true }, controller.signal);
        if (controller.signal.aborted) return;
        setInterests(Array.isArray(list) ? list : []);
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(errorMessage(err, "Could not load the interest list."));
      }
      if (!controller.signal.aborted) setLoading(false);
    }

    void load();
    return () => controller.abort();
  }, []);

  const sorted = [...interests].sort((a, b) => Number(b.active) - Number(a.active) || a.name.localeCompare(b.name));

  function replace(updated) {
    setInterests((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
  }

  async function handleAdd(event) {
    event.preventDefault();
    const problem = checkName(newName);
    setAddError(problem);
    if (problem) return;
    setBusyId("new");
    try {
      const created = await createInterest(newName.trim());
      setInterests((prev) => [...prev, created]);
      setNewName("");
    } catch (err) {
      setAddError(errorMessage(err, "The interest could not be added.")); // 409 duplicate name
    } finally {
      setBusyId(null);
    }
  }

  async function handleRename(event, interest) {
    event.preventDefault();
    const problem = checkName(renameValue);
    setRowError(problem);
    if (problem) return;
    setBusyId(interest.id);
    try {
      replace(await updateInterest(interest.id, { name: renameValue.trim() }));
      setRenameId(null);
    } catch (err) {
      setRowError(errorMessage(err, "The interest could not be renamed."));
    } finally {
      setBusyId(null);
    }
  }

  async function toggleActive(interest) {
    setBusyId(interest.id);
    setRowError("");
    try {
      replace(await updateInterest(interest.id, { active: !interest.active }));
    } catch (err) {
      setError(errorMessage(err, "The status could not be changed."));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section className="card card--wide">
      <h1 className="section-title">Interest Area Management</h1>

      <div className="form">
        <div className="alert alert--info">
          <p>Max {MAX_INTERESTS} interest areas per person</p>
        </div>

        <form className="inline-form" onSubmit={handleAdd} noValidate>
          <div className="field">
            <label htmlFor="new-interest" className="sr-only">
              New interest area name
            </label>
            <input
              id="new-interest"
              className={addError ? "field__input field__input--error" : "field__input"}
              placeholder="New Interest Area Name"
              maxLength={MAX_NAME}
              value={newName}
              onChange={(event) => setNewName(event.target.value)}
            />
          </div>
          <button type="submit" className="button button--primary" disabled={busyId === "new"}>
            + Add Interest Area
          </button>
        </form>
        {addError && <span className="field__error">{addError}</span>}
        {error && (
          <div className="alert alert--error" role="alert">
            <p>{error}</p>
          </div>
        )}
      </div>

      {loading ? (
        <p className="muted">Loading...</p>
      ) : (
        <div className="list" style={{ marginTop: 22 }}>
          <div className="muted" style={{ ...GRID, padding: "0 18px", fontWeight: 600 }}>
            <span>Name</span>
            <span>Status</span>
            <span>Action</span>
          </div>
          {sorted.map((interest) => (
            <div key={interest.id} className="row-card">
              {renameId === interest.id ? (
                <form className="inline-form" onSubmit={(event) => handleRename(event, interest)} noValidate>
                  <div className="field">
                    <label htmlFor={`rename-${interest.id}`} className="sr-only">
                      New name
                    </label>
                    <input
                      id={`rename-${interest.id}`}
                      className={rowError ? "field__input field__input--error" : "field__input"}
                      maxLength={MAX_NAME}
                      value={renameValue}
                      onChange={(event) => setRenameValue(event.target.value)}
                    />
                  </div>
                  <div className="button-row">
                    <button type="submit" className="button button--small button--primary" disabled={busyId === interest.id}>
                      Save
                    </button>
                    <button type="button" className="button button--small" onClick={() => setRenameId(null)}>
                      Cancel
                    </button>
                  </div>
                  {rowError && <span className="field__error">{rowError}</span>}
                </form>
              ) : (
                <div style={GRID}>
                  <span>{interest.name}</span>
                  <span>
                    <span className={interest.active ? "badge badge--success" : "badge badge--neutral"}>
                      {interest.active ? "Active" : "Inactive"}
                    </span>
                  </span>
                  <div className="button-row">
                    <button
                      type="button"
                      className="button button--small"
                      onClick={() => {
                        setRenameId(interest.id);
                        setRenameValue(interest.name);
                        setRowError("");
                      }}
                    >
                      Rename
                    </button>
                    <button
                      type="button"
                      className={
                        interest.active ? "button button--small button--solid-danger" : "button button--small button--primary"
                      }
                      onClick={() => toggleActive(interest)}
                      disabled={busyId === interest.id}
                    >
                      {interest.active ? "Deactivate" : "Activate"}
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
