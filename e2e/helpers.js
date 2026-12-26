// Shared helpers: demo accounts, login, API calls and Django shell access for test data.
const { execFileSync } = require("node:child_process");
const path = require("node:path");

const PASSWORD = "DemoPass123";
const API = process.env.E2E_API_URL || "http://localhost:8000/api/v1";

const ACCOUNTS = {
  admin: "admin.demo@ankarabilim.edu.tr",
  student: "s230000001@ankarabilim.edu.tr",
  changeStudent: "s230000002@ankarabilim.edu.tr",
  raceA: "s230000097@ankarabilim.edu.tr",
  raceB: "s230000098@ankarabilim.edu.tr",
  lockStudent: "s230000096@ankarabilim.edu.tr",
};

// Runs Python in the Django shell. In Docker: `docker compose exec -T api python manage.py`.
// Override with E2E_MANAGE, e.g. "python backend/manage.py" when the API runs without Docker (run from the repository root).
function djangoShell(code) {
  const command = (process.env.E2E_MANAGE || "docker compose exec -T api python manage.py").split(" ");
  return execFileSync(command[0], [...command.slice(1), "shell", "--verbosity", "0", "-c", code], {
    cwd: path.resolve(__dirname, ".."),
    encoding: "utf8",
  }).trim();
}

async function api(method, url, { token, body } = {}) {
  const response = await fetch(`${API}${url}`, {
    method,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await response.text();
  return { status: response.status, data: text ? JSON.parse(text) : null };
}

async function token(email) {
  const { status, data } = await api("POST", "/auth/login", { body: { email, password: PASSWORD } });
  if (status !== 200) throw new Error(`Login failed for ${email}: ${status}`);
  return data.token;
}

async function login(page, email) {
  await page.goto("/login");
  await page.fill("#login-email", email);
  await page.fill("#login-password", PASSWORD);
  await page.click("button[type=submit]");
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
}

// The advisor of a student, read from the API: { id, fullName, email }.
async function advisorOf(email) {
  const { data } = await api("GET", "/students/me/advisor", { token: await token(email) });
  return data.advisor || data;
}

function advisorEmail(advisorId) {
  return djangoShell(`from career_advising.models import AdvisorProfile; print(AdvisorProfile.objects.get(pk='${advisorId}').user.email)`);
}

module.exports = { ACCOUNTS, PASSWORD, api, token, login, advisorOf, advisorEmail, djangoShell };
