// Prepares the demo data once before the tests: seed, a matching run and three extra students
// that share the advisor of s230000001 (double booking and cancellation lock tests).
const { ACCOUNTS, api, token, djangoShell } = require("./helpers");

async function waitForApi() {
  for (let i = 0; i < 60; i += 1) {
    try {
      const response = await fetch((process.env.E2E_API_URL || "http://localhost:8000/api/v1").replace("/api/v1", "/api/health/"));
      if (response.ok) return;
    } catch {
      // not up yet
    }
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  throw new Error("The API did not start.");
}

module.exports = async () => {
  await waitForApi();
  djangoShell("from django.core.management import call_command; call_command('seed_demo')");
  // A second local run starts clean: remove what earlier runs created for the test accounts.
  djangoShell(`
from career_advising.models import AdvisorChangeRequest, Appointment
emails = ['${Object.values(ACCOUNTS).join("', '")}']
Appointment.objects.filter(student__user__email__in=emails).delete()
AdvisorChangeRequest.objects.filter(student__user__email__in=emails).delete()
`);

  const admin = await token(ACCOUNTS.admin);
  const run = await api("POST", "/admin/matching-runs", { token: admin });
  if (![202, 409].includes(run.status)) throw new Error(`Matching run failed: ${run.status}`);
  for (let i = 0; i < 30; i += 1) {
    const { data } = await api("GET", "/admin/matching-runs?limit=1", { token: admin });
    if (data.length && data[0].status !== "RUNNING") break;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }

  djangoShell(`
from django.contrib.auth import get_user_model
from career_advising.models import StudentProfile
User = get_user_model()
main = StudentProfile.objects.get(user__email='${ACCOUNTS.student}')
for number, name in (('97', 'E2E Race A'), ('98', 'E2E Race B'), ('96', 'E2E Lock')):
    email = f's2300000{number}@ankarabilim.edu.tr'
    user = User.objects.filter(email=email).first() or User.objects.create_user(
        username=email, email=email, password='DemoPass123', role='STUDENT', email_verified=True, full_name=name)
    profile, _ = StudentProfile.objects.get_or_create(user=user, defaults={'department': main.department, 'year': main.year, 'gpa': '3.00'})
    profile.advisor = main.advisor
    profile.save()
    profile.interests.set(main.interests.all())
`);
};
