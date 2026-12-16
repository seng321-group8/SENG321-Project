// Role-based access: every role lands on its own pages; a student cannot open an administrator page (403).
const { test, expect } = require("@playwright/test");
const { ACCOUNTS, login, advisorOf, advisorEmail } = require("../helpers");

test("student cannot open an administrator page", async ({ page }) => {
  await login(page, ACCOUNTS.student);
  await page.goto("/admin/matching");
  await expect(page.getByRole("heading", { name: "Access denied (403)" })).toBeVisible();
});

test("each role reaches its own start page", async ({ page }) => {
  await login(page, ACCOUNTS.admin);
  await expect(page).toHaveURL(/\/admin\//);

  await page.context().clearCookies();
  await page.evaluate(() => window.localStorage.clear());
  const advisor = await advisorOf(ACCOUNTS.student);
  await login(page, advisorEmail(advisor.id));
  await expect(page).toHaveURL(/\/advisor\//);
});
