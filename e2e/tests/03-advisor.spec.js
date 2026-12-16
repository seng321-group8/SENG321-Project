// Advisor journey: approve a request (.ics for the student), reject with a reason, mark a past meeting Completed.
const { test, expect } = require("@playwright/test");
const { ACCOUNTS, api, token, login, advisorOf, advisorEmail, djangoShell } = require("../helpers");

test.describe.configure({ mode: "serial" });

let advisor;
let advisorLogin;

async function book(email, index = 0) {
  const studentToken = await token(email);
  const { data: slots } = await api("GET", `/advisors/${advisor.id}/available-slots`, { token: studentToken });
  const slot = slots[index];
  const response = await api("POST", "/appointments", {
    token: studentToken,
    body: { officeHourId: slot.officeHourId, startAt: slot.startAt, meetingType: "in_person" },
  });
  expect(response.status).toBe(201);
  return response.data;
}

test.beforeAll(async () => {
  advisor = await advisorOf(ACCOUNTS.student);
  advisorLogin = advisorEmail(advisor.id);
});

test("advisor approves a request and the student can add it to the calendar", async ({ page, browser }) => {
  await book(ACCOUNTS.student);
  await login(page, advisorLogin);
  await page.goto("/advisor/requests");
  const row = page.locator(".row-card", { hasText: "Demo Student One" }).filter({ has: page.getByRole("button", { name: "Approve" }) });
  await row.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("Appointment approved.")).toBeVisible();

  const student = await (await browser.newContext()).newPage();
  await login(student, ACCOUNTS.student);
  await student.goto("/student/appointments");
  await expect(student.locator(".row-card").first()).toContainText("CONFIRMED");
  const download = student.waitForEvent("download");
  await student.getByRole("button", { name: "Add to calendar (.ics)" }).click();
  expect((await download).suggestedFilename()).toMatch(/\.ics$/);
});

test("advisor rejects a request only with a reason", async ({ page }) => {
  await book(ACCOUNTS.raceB);
  await login(page, advisorLogin);
  await page.goto("/advisor/requests");
  const row = page.locator(".row-card", { hasText: "E2E Race B" }).filter({ has: page.getByRole("button", { name: "Reject" }) });
  await row.getByRole("button", { name: "Reject" }).click();
  await page.getByRole("button", { name: "Reject request" }).click();
  await expect(page.locator(".field__error").first()).toBeVisible();
  await page.locator("form input.field__input").first().fill("I am at a conference that day.");
  await page.getByRole("button", { name: "Reject request" }).click();
  await expect(page.getByText("Rejected: I am at a conference that day.")).toBeVisible();
});

test("advisor marks a finished meeting as Completed", async ({ page }) => {
  djangoShell(`
from datetime import timedelta
from django.utils import timezone
from career_advising.models import Appointment, StudentProfile
student = StudentProfile.objects.get(user__email='${ACCOUNTS.lockStudent}')
now = timezone.now().replace(second=0, microsecond=0)
Appointment.objects.create(student=student, advisor=student.advisor, office_hour=student.advisor.office_hours.first(),
    start_at=now - timedelta(minutes=60), end_at=now - timedelta(minutes=30), meeting_type='in_person',
    status='CONFIRMED', location='Office')
`);
  await login(page, advisorLogin);
  await page.goto("/advisor/requests");
  const row = page.locator(".row-card", { hasText: "E2E Lock" }).filter({ has: page.getByRole("button", { name: "Completed" }) });
  await expect(row.getByRole("button", { name: "Completed" })).toBeEnabled();
  await row.getByRole("button", { name: "Completed" }).click();
  await expect(page.getByText("Marked as completed.")).toBeVisible();
});

test("Completed and No-Show stay disabled before the meeting", async ({ page }) => {
  await login(page, advisorLogin);
  await page.goto("/advisor/requests");
  const row = page.locator(".row-card", { hasText: "Demo Student One" }).filter({ has: page.getByRole("button", { name: "No-Show" }) });
  await expect(row.getByRole("button", { name: "Completed" })).toBeDisabled();
  await expect(row.getByRole("button", { name: "No-Show" })).toBeDisabled();
});
