import { expect, Page, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'

test.describe.configure({ mode: 'serial' })
let page: Page
const problems: string[] = []
const SHOT = '../var/shots'
const NAV = ['Overview', 'Manufacturing Processes', 'Time & Cost Estimator', 'Process Comparison', 'Model Intelligence', 'Energy Intelligence', 'Optimization', 'Dataset Explorer', 'AI Assistant', 'Production Management', 'Materials & Machines', 'Reports', 'Settings']
/** Playwright's visibility ignores opacity, so check it: the page must really be readable. */
const opaque = () => expect.poll(() => page.evaluate(() => { let e: Element | null = document.querySelector('main h1'), o = 1; while (e) { o *= Number(getComputedStyle(e).opacity); e = e.parentElement } return document.querySelector('main h1') ? o : 0 })).toBe(1)
const nav = async (n: string) => { await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: n, exact: true }).click(); await opaque() }

test.beforeAll(async ({ browser }) => {
  mkdirSync(SHOT, { recursive: true })
  page = await browser.newPage({ viewport: { width: 1440, height: 900 }, acceptDownloads: true })
  page.on('pageerror', e => problems.push('page: ' + e.message))
  page.on('console', m => m.type() === 'error' && !/WebGL|GPU|GL Driver/.test(m.text()) && problems.push('console: ' + m.text()))
})
test.afterAll(() => page.close())

test('landing', async () => {
  await page.goto('/'); await expect(page.getByRole('heading', { level: 1 })).toContainText('Know the time')
  await page.waitForTimeout(3500); await page.screenshot({ path: `${SHOT}/00-landing.png` })
  await page.getByRole('link', { name: 'See the processes' }).click(); await page.waitForTimeout(1500); await page.screenshot({ path: `${SHOT}/00-landing-processes.png` })
  await expect(page.getByRole('img', { name: /Animated schematic/ })).toHaveCount(12)
})
test('app is closed without an account', async () => { await page.goto('/app/reports'); await expect(page).toHaveURL(/login/) })
test('first account becomes administrator', async () => {
  await page.getByLabel('Name').fill('Test Engineer'); await page.getByLabel('Email').fill('e2e@example.com'); await page.getByLabel('Password').fill('short'); await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('alert')).toContainText('10 characters')
  await page.getByLabel('Password').fill('generated-e2e-pass'); await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page).toHaveURL(/app\/reports/)
})
test('every page opens, empty states included', async () => {
  for (const [i, n] of NAV.entries()) { await nav(n); await expect(page.getByRole('heading', { level: 1 })).toBeVisible(); await page.waitForTimeout(700); await expect(page.locator('main [role=alert]')).toHaveCount(0); await page.screenshot({ path: `${SHOT}/empty-${String(i + 1).padStart(2, '0')}.png` }) }
})
test('all twelve processes calculate', async () => {
  await nav('Time & Cost Estimator')
  const sel = page.getByLabel('Process', { exact: true }); await expect(sel).toBeVisible(); const ids = await sel.locator('option').evaluateAll(o => o.map(x => (x as HTMLOptionElement).value)); expect(ids).toHaveLength(12)
  for (const id of ids) { await sel.selectOption(id); await expect(page.getByText('Cost per component', { exact: true })).toBeVisible({ timeout: 10000 }); await expect(page.locator('main [role=alert]')).toHaveCount(0) }
})
test('invalid input is explained and blocks the calculation', async () => {
  await page.getByLabel('Process', { exact: true }).selectOption('conventional_turning'); const f = page.getByLabel('Feed rate')
  await f.fill('0'); await expect(page.getByText(/Must be greater than 0/)).toBeVisible(); await expect(page.getByRole('button', { name: 'Save estimate' })).toBeDisabled()
  await f.fill('0.2'); await page.getByLabel('Spindle speed').fill('9000'); await expect(page.getByText('Not feasible as entered.')).toBeVisible(); await page.getByLabel('Spindle speed').fill('800')
})
test('changing an input changes the result', async () => {
  const v = page.locator('dd').first(); await expect(page.getByText('Not feasible')).toHaveCount(0); await page.waitForTimeout(800); const a = await v.textContent()
  await page.getByLabel('Feed rate').fill('0.1'); await expect(v).not.toHaveText(a!); await page.getByLabel('Feed rate').fill('0.2'); await expect(v).toHaveText(a!)
})
test('time reacts visibly, and an input without effect says so', async () => {
  const t = page.locator('dl div', { hasText: 'Time per component' }).locator('dd').first(); await page.waitForTimeout(900)
  for (const [l, v, back] of [['Workpiece diameter', '90', '60'], ['Finished diameter', '48', '54'], ['Depth of cut', '0.75', '1.5'], ['Spindle speed', '850', '800']]) {
    const a = await t.textContent(); await page.getByLabel(l).fill(v); await expect(t, l).not.toHaveText(a!); await expect(page.locator('p[role=status]')).toContainText(l); if (l === 'Workpiece diameter') { await page.waitForTimeout(900); await page.screenshot({ path: `${SHOT}/time-change.png` }) }
    await page.getByLabel(l).fill(back); await expect(t).toHaveText(a!)
  }
  await page.getByLabel('Tool nose radius').fill('1.2'); await expect(page.locator('p[role=status]')).toContainText('changed none of the figures'); await page.getByLabel('Tool nose radius').fill('0.8'); await page.waitForTimeout(900)
})
test('wrong material is flagged for the model', async () => {
  await page.getByRole('tab', { name: 'Model cross-check' }).click(); await expect(page.getByText('Outside training data').first()).toBeVisible(); await page.screenshot({ path: `${SHOT}/estimator-model.png` })
  for (const t of ['Time', 'Electricity', 'What if', 'Method', 'Cost']) { await page.getByRole('tab', { name: t, exact: true }).click(); await page.waitForTimeout(500) ; if (t === 'What if') await page.screenshot({ path: `${SHOT}/estimator-whatif.png` }) }
})
test('save two estimates', async () => {
  for (const id of ['conventional_turning', 'welding']) {
    await page.getByLabel('Process', { exact: true }).selectOption(id); await expect(page.getByText('Cost per component', { exact: true })).toBeVisible(); await page.getByRole('button', { name: 'Save estimate' }).click()
    await page.getByRole('dialog').getByLabel('Name').fill(`E2E ${id}`); await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click(); await expect(page.getByText('Estimate saved').first()).toBeVisible(); await page.waitForTimeout(300)
  }
  await page.screenshot({ path: `${SHOT}/estimator.png`, fullPage: true })
})
test('CAD upload measures a tetrahedron', async () => {
  await page.getByRole('button', { name: 'Measure a CAD part' }).click()
  const P = [[0, 0, 0], [30, 0, 0], [0, 30, 0], [0, 0, 30]], F = [[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]]
  const stl = 'solid t\n' + F.map(f => `facet normal 0 0 0\nouter loop\n${f.map(i => 'vertex ' + P[i].join(' ')).join('\n')}\nendloop\nendfacet`).join('\n') + '\nendsolid t\n'
  await page.locator('input[type=file]').setInputFiles({ name: 'tet.stl', mimeType: 'model/stl', buffer: Buffer.from(stl) })
  await expect(page.getByText('4.5 cm³')).toBeVisible({ timeout: 15000 }); await page.waitForTimeout(1200); await page.screenshot({ path: `${SHOT}/cad.png` }); await page.keyboard.press('Escape')
})
test('comparison', async () => { await nav('Process Comparison'); await expect(page.getByText('Different processes are selected')).toBeVisible(); const d = page.waitForEvent('download'); await page.getByRole('button', { name: 'Comparison report' }).click(); expect((await d).suggestedFilename()).toContain('comparison'); await page.screenshot({ path: `${SHOT}/comparison.png` }) })
test('model centre: every tab, and a prediction', async () => {
  await nav('Model Intelligence'); await page.getByRole('button', { name: /Resultant cutting force/ }).click()
  for (const t of ['Metrics', 'Evaluation plots', 'SHAP', 'Configuration', 'Candidates', 'Dataset', 'Reliability', 'Overview']) { await page.getByRole('tab', { name: t, exact: true }).click(); await page.waitForTimeout(700); await page.screenshot({ path: `${SHOT}/model-${t.split(' ')[0]}.png`, fullPage: true }) }
  await page.getByRole('tab', { name: 'Predict' }).click(); await page.getByRole('button', { name: 'Predict' }).click(); await expect(page.getByText('Why this value')).toBeVisible(); await page.screenshot({ path: `${SHOT}/model-predict.png` })
})
test('optimiser', async () => {
  await nav('Optimization'); await page.getByLabel('Estimate').selectOption({ label: 'E2E conventional_turning (Conventional Turning)' }); await page.getByRole('button', { name: 'Find a better setting' }).click()
  await expect(page.getByText('Model-based recommendation.')).toBeVisible({ timeout: 45000 }); await expect(page.getByText('Broken')).toHaveCount(0); await page.waitForTimeout(600); await page.screenshot({ path: `${SHOT}/optimization.png`, fullPage: true })
})
test('order: create, record actuals, analytics, delete', async () => {
  await nav('Production Management'); await page.getByRole('button', { name: 'New order' }).click(); const d = page.getByRole('dialog')
  await d.getByRole('button', { name: 'Create order' }).click(); await expect(d.getByText('Give the order a title.')).toBeVisible()
  await d.getByLabel('Title').fill('Shaft run'); await d.getByLabel('Process').selectOption('conventional_turning'); await d.getByLabel('Estimate').selectOption({ label: 'E2E conventional_turning' }); await d.getByRole('button', { name: 'Create order' }).click(); await expect(page.getByText('Shaft run')).toBeVisible()
  await page.getByRole('button', { name: 'Edit Shaft run' }).click(); await d.getByLabel('Status').selectOption('completed'); await d.getByLabel('Machine time').fill('5'); await d.getByLabel('Cost', { exact: true }).fill('48000'); await d.getByLabel('Electricity').fill('9'); await d.getByRole('button', { name: 'Save order' }).click()
  await expect(page.locator('tbody').getByText('Completed')).toBeVisible(); await page.screenshot({ path: `${SHOT}/production.png` })
  await nav('Overview'); await expect(page.getByText('INR 48,000.00').first()).toBeVisible(); await page.waitForTimeout(900); await page.screenshot({ path: `${SHOT}/overview.png`, fullPage: true })
  await nav('Energy Intelligence'); await page.waitForTimeout(900); await page.screenshot({ path: `${SHOT}/energy.png`, fullPage: true })
  await nav('Production Management'); await page.getByRole('button', { name: 'Delete Shaft run' }).click(); await page.getByRole('button', { name: 'Keep it' }).click(); await expect(page.getByText('Shaft run')).toBeVisible()
  await page.getByRole('button', { name: 'Delete Shaft run' }).click(); await page.getByRole('button', { name: 'Delete order' }).click(); await expect(page.getByText('No orders yet')).toBeVisible()
})
test('assistant', async () => { await nav('AI Assistant'); await page.getByRole('button', { name: 'Why is this estimate expensive?' }).click(); await expect(page.getByText(/per component, INR/)).toBeVisible(); await page.getByLabel('Question').fill('Explain the SHAP result'); await page.getByRole('button', { name: 'Ask' }).click(); await expect(page.getByText(/SHAP contributions|Average influence/).first()).toBeVisible(); await page.waitForTimeout(600); await page.screenshot({ path: `${SHOT}/assistant.png`, fullPage: true }) })
test('reports download', async () => { await nav('Reports'); for (const b of ['PDF', 'Excel']) { const d = page.waitForEvent('download'); await page.locator('tbody').getByRole('button', { name: b }).first().click(); expect((await d).suggestedFilename()).toMatch(/estimate|costing/) } })
test('materials CRUD', async () => {
  await nav('Materials & Machines'); await page.getByRole('button', { name: 'Add material' }).click(); await page.getByRole('dialog').getByLabel('Name').fill('E2E alloy'); await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click(); await expect(page.getByText('E2E alloy')).toBeVisible()
  await page.getByRole('button', { name: 'Delete E2E alloy' }).click(); await page.getByRole('button', { name: 'Delete', exact: true }).click(); await expect(page.getByText('E2E alloy', { exact: true })).toHaveCount(0)
  await page.getByRole('tab', { name: 'Machines' }).click(); await expect(page.getByText('Template').first()).toBeVisible()
})
test('settings, theme and datasets', async () => {
  await nav('Settings'); await page.getByLabel('Tariff').fill('9'); await page.getByRole('button', { name: 'Save settings' }).click(); await expect(page.getByText('Settings saved')).toBeVisible()
  await page.getByRole('button', { name: 'Use light theme' }).click(); await nav('Dataset Explorer'); await page.waitForTimeout(1200); await page.screenshot({ path: `${SHOT}/datasets-light.png`, fullPage: true }); await page.getByRole('tab', { name: /No data found/ }).click(); await expect(page.getByText('No synthetic data was substituted')).toBeVisible()
  await nav('Time & Cost Estimator'); await expect(page.getByText('Cost per component', { exact: true })).toBeVisible(); await page.screenshot({ path: `${SHOT}/estimator-light.png` })
})
test('phone width has no sideways scroll', async () => {
  await page.setViewportSize({ width: 390, height: 844 })
  for (const p of ['overview', 'processes', 'estimator', 'models', 'optimization', 'production', 'datasets', 'settings']) { await page.goto('/app/' + p); await page.waitForTimeout(900); expect(await page.evaluate(() => document.documentElement.scrollWidth), p).toBeLessThanOrEqual(391) }
  await page.screenshot({ path: `${SHOT}/mobile.png` }); await page.goto('/app/estimator'); await page.waitForTimeout(900); await page.screenshot({ path: `${SHOT}/mobile-estimator.png` })
})
test('unknown address and no console errors', async () => { await page.goto('/app/nope'); await expect(page.getByText('Page not found')).toBeVisible(); expect(problems).toEqual([]) })
