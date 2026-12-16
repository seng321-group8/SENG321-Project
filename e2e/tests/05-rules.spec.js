// Business rules: one booking per slot under parallel requests (409), cancellation locked 30 minutes before the start.
const { test, expect } = require("@playwright/test");
const { ACCOUNTS, api, token, login, advisorOf, advisorEmail, djangoShell } = require("../helpers");

test("two students request the same slot at the same time: one 201, one 409", async () => {
  const advisor = await advisorOf(ACCOUNTS.raceA);
  const [a, b] = await Promise.all([token(ACCOUNTS.raceA), token(ACCOUNTS.raceB)]);
  const { data: slots } = await api("GET", `/advisors/${advisor.id}/available-slots`, { token: a });
  const body = { officeHourId: slots[0].officeHourId, startAt: slots[0].startAt, meetingType: "in_person" };
  const results = await Promise.all([api("POST", "/appointments", { token: a, body }), api("POST", "/appointments", { token: b, body })]);
  expect(results.map((r) => r.status).sort()).toEqual([201, 409]);
  expect(results.find((r) => r.status === 409).data.code).toBe("SLOT_ALREADY_BOOKED");
});

test("cancellation is locked less than 30 minutes before the start", async ({ page, browser }) => {
  djangoShell(`
from datetime import timedelta
from django.utils import timezone
from career_advising.models import Appointment, StudentProfile
student = StudentProfile.objects.get(user__email='${ACCOUNTS.lockStudent}')
now = timezone.now().replace(second=0, microsecond=0)
Appointment.objects.create(student=student, advisor=student.advisor, office_hour=student.advisor.office_hours.first(),
    start_at=now + timedelta(minutes=20), end_at=now + timedelta(minutes=50), meeting_type='in_person',
    status='CONFIRMED', location='Office')
`);
  await login(page, ACCOUNTS.lockStudent);
  await page.goto("/student/appointments");
  await expect(page.getByRole("button", { name: "Cancel locked (< 30 mins)" })).toBeDisabled();

  const advisorPage = await (await browser.newContext()).newPage();
  const advisor = await advisorOf(ACCOUNTS.lockStudent);
  await login(advisorPage, advisorEmail(advisor.id));
  await advisorPage.goto("/advisor/requests");
  const row = advisorPage.locator(".row-card", { hasText: "E2E Lock" }).filter({ has: advisorPage.getByRole("button", { name: "Cancel locked (< 30 min)" }) });
  await expect(row.getByRole("button", { name: "Cancel locked (< 30 min)" })).toBeDisabled();

  const studentToken = await token(ACCOUNTS.lockStudent);
  const { data: list } = await api("GET", "/appointments", { token: studentToken });
  const soon = list.find((item) => item.status === "CONFIRMED");
  const response = await api("POST", `/appointments/${soon.id}/cancel`, { token: studentToken, body: { reason: "Too late now." } });
  expect(response.status).toBe(409);
  expect(response.data.code).toBe("CANCELLATION_WINDOW_CLOSED");
});
