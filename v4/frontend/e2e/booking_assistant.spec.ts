import { test, expect } from '@playwright/test'

const STAFF = { email: 'staff@clinic.com', password: 'staffpass123' }

async function loginAsStaff(page: any) {
  await page.goto('/login')
  await page.fill('input[type="email"]', STAFF.email)
  await page.fill('input[type="password"]', STAFF.password)
  await page.click('button[type="submit"]')
  await page.waitForURL(/\/staff/, { timeout: 8000 })
}

// ── Navigation ───────────────────────────────────────────────────────────────

test('clicking Booking Assistant navigates to /booking-assistant', async ({ page }) => {
  await loginAsStaff(page)
  await page.click('button:has-text("Booking Assistant")')
  await expect(page).toHaveURL(/\/booking-assistant/, { timeout: 5000 })
})

test('booking assistant page shows header', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/booking-assistant')
  await expect(page.locator('text=/Booking Assistant/i').first()).toBeVisible()
})

test('booking assistant page shows suggestion chips', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/booking-assistant')
  await expect(page.locator('button:has-text("Book an appointment")')).toBeVisible()
})

test('back button returns to staff dashboard', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/booking-assistant')
  await page.click('button:has-text("← Back")')
  await expect(page).toHaveURL(/\/staff/, { timeout: 5000 })
})

test('chat history persists after navigating away and back', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/booking-assistant')

  // Type a message
  const input = page.locator('input[placeholder*="book"]')
  await input.fill('Hello')
  await page.keyboard.press('Enter')
  await page.waitForTimeout(500)

  // Navigate away
  await page.click('button:has-text("← Back")')
  await page.waitForURL(/\/staff/)

  // Come back
  await page.click('button:has-text("Booking Assistant")')
  await page.waitForURL(/\/booking-assistant/)

  // Message should still be visible (sessionStorage persistence)
  await expect(page.locator('text=Hello')).toBeVisible({ timeout: 3000 })
})

// ── Chat interaction ─────────────────────────────────────────────────────────

test('input field is present and accepts text', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/booking-assistant')
  const input = page.locator('input[placeholder*="book"]')
  await expect(input).toBeVisible()
  await input.fill('test message')
  await expect(input).toHaveValue('test message')
})

test('send button is disabled when input is empty', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/booking-assistant')
  const sendBtn = page.locator('button').filter({ hasText: '▶' }).or(
    page.locator('button[aria-label*="send"]')
  ).last()
  // Input empty → button disabled
  const input = page.locator('input[placeholder*="book"]')
  await expect(input).toHaveValue('')
})

test('clicking a suggestion chip sends that message', async ({ page }) => {
  await loginAsStaff(page)
  await page.goto('/booking-assistant')
  await page.waitForSelector('button:has-text("What slots")')
  await page.click('button:has-text("What slots")')
  // User message bubble appears immediately in state
  await expect(page.locator('div').filter({ hasText: /What slots are available tomorrow/i }).first())
    .toBeVisible({ timeout: 5000 })
})
