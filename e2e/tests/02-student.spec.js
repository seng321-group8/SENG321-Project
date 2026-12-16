// Student journey: profile, matched advisor, appointment request, one active appointment, cancellation with a reason.
const { test, expect } = require("@playwright/test");
const { ACCOUNTS, login } = require("../helpers");

test.describe.configure({ mode: "serial" });

test.beforeEach(async ({ page }) => {
  await login(page, ACCOUNTS.student);
});

test("student saves the profile", async ({ page }) => {
  await page.goto("/student/profile");
  await page.getByRole("button", { name: "Save Profile" }).click();
  await expect(page.getByText(/Profile saved\./)).toBeVisible();
});

test("student sees the matched advisor and the reasons", async ({ page }) => {
  await page.goto("/student/advisor");
  await expect(page.getByRole("heading", { name: "My Assigned Advisor" })).toBeVisible();
  await expect(page.getByText("Why you were matched")).toBeVisible();
});

test("student requests an appointment and cannot request a second one", async ({ page }) => {
  await page.goto("/student/appointments");
  await page.getByRole("button", { name: "In-person" }).click();
  await page.getByRole("button", { name: "Submit Request" }).click();
  await expect(page.locator(".row-card").first()).toContainText("REQUESTED");
  await expect(page.getByRole("button", { name: "Submit Request" })).toBeDisabled();
  await expect(page.getByText("You already have an active appointment.")).toBeVisible();
});

test("student cancels with a reason", async ({ page }) => {
  await page.goto("/student/appointments");
  const row = page.locator(".row-card", { hasText: "REQUESTED" }).first();
  await row.getByRole("button", { name: "Cancel", exact: true }).click();
  await row.getByRole("button", { name: "Confirm cancellation" }).click();
  await expect(row.locator(".field__error")).toBeVisible();
  await row.locator("input.field__input").fill("I have an exam at that time.");
  await row.getByRole("button", { name: "Confirm cancellation" }).click();
  await expect(page.getByText("Cancelled by student: I have an exam at that time.")).toBeVisible();
});
