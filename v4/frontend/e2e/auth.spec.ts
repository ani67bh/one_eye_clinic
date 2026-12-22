import { test, expect } from '@playwright/test'

const STAFF  = { email: 'staff@clinic.com',   password: 'staffpass123' }
const DOCTOR = { email: 'doctor@clinic.com',  password: 'doctorpass123' }
const PATIENT = { email: 'patient1@clinic.com', password: 'patient123' }

async function login(page: any, email: string, password: string) {
  await page.goto('/login')
  await page.fill('input[type="email"]', email)
  await page.fill('input[type="password"]', password)
  await page.click('button[type="submit"]')
}

// ── Login page ──────────────────────────────────────────────────────────────

test('login page renders email and password fields', async ({ page }) => {
  await page.goto('/login')
  await expect(page.locator('input[type="email"]')).toBeVisible()
  await expect(page.locator('input[type="password"]')).toBeVisible()
  await expect(page.locator('button[type="submit"]')).toBeVisible()
})

test('invalid credentials shows error message', async ({ page }) => {
  await page.goto('/login')
  await page.fill('input[type="email"]', 'wrong@test.com')
  await page.fill('input[type="password"]', 'wrongpass')
  await page.click('button[type="submit"]')
  // Backend returns "Invalid credentials." on 401
  await expect(page.getByText(/invalid credentials/i)).toBeVisible({ timeout: 8000 })
})

test('login page has link to register', async ({ page }) => {
  await page.goto('/login')
  await expect(page.locator('a[href*="register"]')).toBeVisible()
})

// ── Staff login & dashboard ──────────────────────────────────────────────────

test('staff can log in and see staff dashboard', async ({ page }) => {
  await login(page, STAFF.email, STAFF.password)
  await expect(page).toHaveURL(/\/staff/, { timeout: 8000 })
  await expect(page.locator('text=/Staff/i')).toBeVisible()
})

test('staff dashboard has Booking Assistant button', async ({ page }) => {
  await login(page, STAFF.email, STAFF.password)
  await page.waitForURL(/\/staff/)
  await expect(page.locator('button:has-text("Booking Assistant")')).toBeVisible()
})

test('staff dashboard has Patient Assistant button', async ({ page }) => {
  await login(page, STAFF.email, STAFF.password)
  await page.waitForURL(/\/staff/)
  await expect(page.locator('button:has-text("Patient Assistant")')).toBeVisible()
})

test('staff dashboard shows appointments tab by default', async ({ page }) => {
  await login(page, STAFF.email, STAFF.password)
  await page.waitForURL(/\/staff/)
  await expect(page.locator('button:has-text("Appointments")')).toBeVisible({ timeout: 5000 })
})

// ── Doctor login & dashboard ─────────────────────────────────────────────────

test('doctor can log in and see doctor dashboard', async ({ page }) => {
  await login(page, DOCTOR.email, DOCTOR.password)
  await expect(page).toHaveURL(/\/doctor/, { timeout: 8000 })
  // Doctor dashboard shows the doctor's full name in an h2
  await expect(page.locator('h2')).toBeVisible({ timeout: 5000 })
})

// ── Patient login & dashboard ────────────────────────────────────────────────

test('patient can log in and see patient dashboard', async ({ page }) => {
  await login(page, PATIENT.email, PATIENT.password)
  await expect(page).toHaveURL(/\/patient/, { timeout: 8000 })
  await expect(page.locator('text=/Welcome/i')).toBeVisible()
})

test('patient dashboard shows My Appointments section', async ({ page }) => {
  await login(page, PATIENT.email, PATIENT.password)
  await page.waitForURL(/\/patient/)
  await expect(page.locator('text=/My Appointments/i')).toBeVisible()
})

test('patient dashboard has Book an Appointment section', async ({ page }) => {
  await login(page, PATIENT.email, PATIENT.password)
  await page.waitForURL(/\/patient/)
  await expect(page.locator('text=/Book an Appointment/i')).toBeVisible()
})

// ── Logout ───────────────────────────────────────────────────────────────────

test('logout redirects to login page', async ({ page }) => {
  await login(page, STAFF.email, STAFF.password)
  await page.waitForURL(/\/staff/)
  await page.click('button:has-text("Logout")')
  await expect(page).toHaveURL(/\/login/, { timeout: 5000 })
})

// ── Protected routes ─────────────────────────────────────────────────────────

test('unauthenticated user is redirected from /staff to /login', async ({ page }) => {
  await page.goto('/staff')
  await expect(page).toHaveURL(/\/login/, { timeout: 5000 })
})

test('unauthenticated user is redirected from /patient to /login', async ({ page }) => {
  await page.goto('/patient')
  await expect(page).toHaveURL(/\/login/, { timeout: 5000 })
})
