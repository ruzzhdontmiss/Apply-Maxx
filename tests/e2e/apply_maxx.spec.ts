import { expect, test } from '@playwright/test'

test.describe('Apply-Maxx full-stack E2E', () => {
  test('auth, reload persistence, facts, discovery, matching, resume PDF, companies, workflow approval, and isolation', async ({
    page,
  }) => {
    const email1 = `e2e-${Date.now()}@example.com`
    const email2 = `e2e-iso-${Date.now()}@example.com`
    const password = 'correct-horse-battery-staple'

    // 1. Register user 1 (also verify new landing headline, offer-letter hero, & Phase 12 How It Works copy)
    await page.goto('/')
    await expect(page.getByRole('heading', { name: /Your next offer letter starts here/i })).toBeVisible()
    await expect(page.getByText('Offer of Employment')).toBeVisible()
    await expect(page.getByText('A little closer to the career you imagined.')).toBeVisible()
    await expect(page.getByText('Find your possibility.')).toBeVisible()
    await expect(page.getByText('Make your move.')).toBeVisible()
    await expect(page.getByText('Get closer to yes.')).toBeVisible()
    await page.getByRole('button', { name: /Get started/i }).first().click()
    await page.getByLabel('Email').fill(email1)
    await page.getByLabel(/Password/i).fill(password)
    await page.getByRole('button', { name: 'Create account' }).click()

    await expect(page.getByText('Authenticated workspace')).toBeVisible()

    // 2. Reload preserves session via HTTP-only cookie
    await page.reload()
    await expect(page.getByText('Authenticated workspace')).toBeVisible()
    await expect(page.getByText(email1)).toBeVisible()

    // 3. Profile & candidate fact approval + rejection
    await page.getByRole('button', { name: 'Profile', exact: true }).click()
    await page.getByLabel('Full name').fill('Ada Lovelace')
    await page.getByRole('button', { name: 'Save profile' }).click()
    await expect(page.getByText(/Profile saved/)).toBeVisible()

    await page.getByLabel('Add a fact for review').fill('TypeScript React Python Engineer')
    await page.getByRole('button', { name: 'Add draft' }).click()
    await expect(page.getByText('TypeScript React Python Engineer')).toBeVisible()
    await page.getByRole('button', { name: 'Approve', exact: true }).click()
    await expect(page.getByText('1 approved')).toBeVisible()

    // Add a second fact and reject it
    await page.getByLabel('Add a fact for review').fill('Temporary draft to reject')
    await page.getByRole('button', { name: 'Add draft' }).click()
    await expect(page.getByText('Temporary draft to reject')).toBeVisible()
    await page.getByRole('button', { name: 'Reject' }).last().click()
    await expect(page.getByText('Temporary draft to reject')).toHaveCount(0)

    // 4. Real ATS discovery (Ashby: linear) + freshness/sort filters + inspect + deterministic match
    await page.getByRole('button', { name: 'Discover', exact: true }).click()
    await page.getByLabel('ATS provider').selectOption('ashby')
    await page.getByPlaceholder(/Board slug/i).fill('linear')
    await page.getByRole('button', { name: 'Run discovery' }).click()
    await expect(page.getByText(/Discovery complete:/)).toBeVisible({ timeout: 25_000 })

    // Default 7d freshness is active; switch to All available so older Linear roles appear, then sort
    await expect(page.getByLabel('Freshness filter')).toHaveValue('7d')
    await page.getByLabel('Freshness filter').selectOption('all')
    await page.getByLabel('Sort jobs').selectOption('newest')
    await expect(page.getByRole('link', { name: /Apply \/ Original posting/i }).first()).toBeVisible()

    await page.getByRole('button', { name: 'Inspect' }).first().click()
    await page.getByRole('button', { name: 'Run deterministic match' }).click()
    await expect(page.getByText(/Match estimate:/)).toBeVisible()
    await page.getByLabel('Sort jobs').selectOption('best_match')

    // 4a. Phase 12: Cover letter generation & Application status tracking
    await page.getByRole('button', { name: 'Generate cover letter' }).click()
    await expect(page.getByText(/Cover letter drafted/)).toBeVisible()
    await page.getByRole('button', { name: 'Prepare application' }).first().click()
    await expect(page.getByText(/Preparation record created/)).toBeVisible()
    await page.locator('select[aria-label^="Status for "]').first().selectOption('Applied')
    await expect(page.getByText(/Application status updated to Applied/)).toBeVisible()

    // 4b. Sources & LLM integration status page
    await page.getByRole('button', { name: 'Sources & LLM', exact: true }).click()
    await expect(page.getByText('LLM provider status')).toBeVisible()
    await expect(page.getByText(/awaiting_authorization/).first()).toBeVisible()

    // 5. Target companies: add, star, research
    await page.getByRole('button', { name: 'Companies', exact: true }).click()
    await page.getByLabel('Company name').fill('Linear')
    await page.getByLabel('Website').fill('https://linear.app')
    await page.getByRole('button', { name: 'Add target company' }).click()
    await expect(page.getByText(/Linear · Priority 2/)).toBeVisible()
    await page.getByRole('button', { name: 'Star', exact: true }).click()
    await page.getByRole('button', { name: 'Research', exact: true }).click()
    await expect(page.getByText(/Tracked target company Linear/)).toBeVisible()

    // 6. Resume Studio: generate immutable v1 & verify PDF download endpoint
    await page.getByRole('button', { name: 'Resume Studio', exact: true }).click()
    const jobSelect = page.getByLabel('Target job')
    const firstOptionVal = await jobSelect.locator('option').nth(1).getAttribute('value')
    expect(firstOptionVal).toBeTruthy()
    await jobSelect.selectOption(firstOptionVal!)
    await page.getByRole('button', { name: 'Generate immutable resume version' }).click()
    await expect(page.getByText(/Tailored Resume v1/).first()).toBeVisible()

    const pdfHref = await page.getByRole('link', { name: 'Export PDF' }).first().getAttribute('href')
    expect(pdfHref).toBeTruthy()
    const pdfRes = await page.request.get(pdfHref!)
    expect(pdfRes.status()).toBe(200)
    expect(pdfRes.headers()['content-type']).toContain('application/pdf')
    const pdfBuf = await pdfRes.body()
    expect(pdfBuf.subarray(0, 5).toString()).toBe('%PDF-')

    // 7. Orchestrated pipeline -> human approval wait -> approve
    await page.getByRole('button', { name: 'Discover', exact: true }).click()
    await page.getByRole('button', { name: 'Dismiss' }).last().click()
    await expect(page.getByText(/Job dismissed from your discovery feed/)).toBeVisible()
    await page.getByRole('button', { name: 'Inspect' }).first().click()
    await page.getByRole('button', { name: 'Run orchestrated pipeline' }).click()
    await expect(page.getByText(/Human approval queue/)).toBeVisible()
    await expect(page.getByText('waiting_for_approval', { exact: true })).toBeVisible()

    await page.getByRole('button', { name: 'Approve', exact: true }).first().click()
    await expect(page.getByText(/Approval request approved/)).toBeVisible()

    // 8. Ask Apply-Maxx copilot
    await page.getByRole('button', { name: 'Ask Apply-Maxx', exact: true }).first().click()
    await page.getByRole('button', { name: 'Which jobs best match my profile?' }).click()
    await expect(page.getByText(/Grounded workspace summary|Python/i).first()).toBeVisible({ timeout: 15_000 })

    // 9. Sign out & verify second user isolation
    await page.getByRole('button', { name: 'Sign out' }).click()
    await page.getByRole('button', { name: /Get started/i }).first().click()
    await page.getByLabel('Email').fill(email2)
    await page.getByLabel(/Password/i).fill(password)
    await page.getByRole('button', { name: 'Create account' }).click()
    await expect(page.getByText(email2)).toBeVisible()
    await page.getByRole('button', { name: 'Profile', exact: true }).click()
    await expect(page.getByText('0 approved')).toBeVisible()
    await expect(page.getByText('TypeScript React Python Engineer')).toHaveCount(0)
  })
})
