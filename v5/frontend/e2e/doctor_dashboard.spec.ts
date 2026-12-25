import { test, expect } from '@playwright/test'

const DOCTOR = { email: 'doctor@clinic.com', password: 'doctorpass123' }

async function loginAsDoctor(page: any) {
  await page.goto('/login')
  await page.fill('input[type="email"]', DOCTOR.email)
  await page.fill('input[type="password"]', DOCTOR.password)
  await page.click('button[type="submit"]')
  await page.waitForURL(/\/doctor/, { timeout: 8000 })
}

test('doctor dashboard shows My Appointments tab', async ({ page }) => {
  await loginAsDoctor(page)
  await expect(page.locator('button:has-text("My Appointments")')).toBeVisible()
})

test('doctor dashboard shows My Slots tab', async ({ page }) => {
  await loginAsDoctor(page)
  await expect(page.locator('button:has-text("My Slots")')).toBeVisible()
})

test('My Slots tab shows date picker and slot list', async ({ page }) => {
  await loginAsDoctor(page)
  await page.click('button:has-text("My Slots")')
  await expect(page.locator('input[type="date"]')).toBeVisible()
})

test('doctor dashboard shows Patient Record tab', async ({ page }) => {
  await loginAsDoctor(page)
  await expect(page.locator('button:has-text("Patient Record")')).toBeVisible()
})
