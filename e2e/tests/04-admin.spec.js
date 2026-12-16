// Administrator journey: run matching now, edit a quota, approve an advisor change request.
const { test, expect } = require("@playwright/test");
const { ACCOUNTS, api, token, login, advisorOf } = require("../helpers");

test.describe.configure({ mode: "serial" });

test.beforeEach(async ({ page }) => {
  await login(page, ACCOUNTS.admin);
});

test("administrator runs matching now", async ({ page }) => {
  await page.goto("/admin/matching");
  await page.getByRole("button", { name: "Run Matching Now" }).click();
  await expect(page.getByText("Matching started.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Recent Runs" })).toBeVisible();
});

test("administrator raises an advisor quota", async ({ page }) => {
  await page.goto("/admin/matching");
  await page.getByRole("button", { name: "Edit Quota" }).first().click();
  const input = page.locator("#quota");
  const next = Number(await input.inputValue()) + 1;
  await input.fill(String(next));
  await page.getByRole("button", { name: "Save Quota" }).click();
  await expect(page.locator("#quota")).toHaveCount(0);
  await expect(page.locator(".row-card").first()).toContainText(`/ ${next}`);
});

test("administrator approves an advisor change request", async ({ page }) => {
  const before = await advisorOf(ACCOUNTS.changeStudent);
  const created = await api("POST", "/advisor-change-requests", {
    token: await token(ACCOUNTS.changeStudent),
    body: { reason: "field_mismatch", explanation: "My interests moved to a different field this term." },
  });
  expect(created.status).toBe(201);

  await page.goto("/admin/change-requests");
  const row = page.locator(".row-card", { hasText: "My interests moved to a different field this term." });
  await row.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText(/^Approved/)).toBeVisible();

  const after = await advisorOf(ACCOUNTS.changeStudent);
  expect(after.id).not.toBe(before.id);
});
