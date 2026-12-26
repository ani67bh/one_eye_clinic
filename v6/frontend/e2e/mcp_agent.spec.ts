import { test, expect } from '@playwright/test'

const STAFF = { email: 'staff@clinic.com', password: 'staffpass123' }

async function loginAsStaff(page: any) {
  await page.goto('/login')
  await page.fill('input[type="email"]', STAFF.email)
  await page.fill('input[type="password"]', STAFF.password)
  await page.click('button[type="submit"]')
  await page.waitForURL(/\/staff/, { timeout: 8000 })
}

test('staff dashboard shows MCP Agent card', async ({ page }) => {
  await loginAsStaff(page)
  await expect(page.locator('h3:has-text("MCP Agent")')).toBeVisible()
})

test('staff dashboard shows Lab Results card', async ({ page }) => {
  await loginAsStaff(page)
  await expect(page.locator('text=Lab Results')).toBeVisible()
})

test('clicking Open Agent navigates to /mcp-agent', async ({ page }) => {
  await loginAsStaff(page)
  await page.click('button:has-text("Open Agent")')
  await expect(page).toHaveURL(/\/mcp-agent/, { timeout: 5000 })
})

test('MCP Agent page shows chat panel and tool trace panel', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/mcp-agent')
  await expect(page.locator('text=MCP Tool Calls')).toBeVisible()
  await expect(page.locator('input[placeholder*="Book"]')).toBeVisible()
})

test('MCP Agent page shows server status dots', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/mcp-agent')
  await expect(page.locator('text=/One Eye/i').first()).toBeVisible()
  await expect(page.locator('text=/City Care Lab/i').first()).toBeVisible()
})

test('MCP Agent back button returns to staff dashboard', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/mcp-agent')
  await page.click('button:has-text("← Back")')
  await expect(page).toHaveURL(/\/staff/, { timeout: 5000 })
})

test('suggestion chips are visible on MCP Agent page', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/mcp-agent')
  await expect(page.locator('button:has-text("Book Priya Sharma")')).toBeVisible()
})

test('Lab Results page loads correctly', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/lab-results')
  await expect(page.locator('text=City Care Lab Results')).toBeVisible()
  await expect(page.locator('select').first()).toBeVisible()
})
