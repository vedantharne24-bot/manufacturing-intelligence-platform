// Records the walkthrough of the real application against a throw-away database. Usage: node e2e/record.mjs
import { chromium } from '@playwright/test'
import { spawn, execFileSync } from 'node:child_process'
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'

const ROOT = 'D:/Apoorv', V = ROOT + '/var/video', BASE = 'http://127.0.0.1:8124'
const DUR = JSON.parse(readFileSync(V + '/dur.json', 'utf8'))
rmSync(V + '/db', { recursive: true, force: true }); mkdirSync(V + '/db', { recursive: true }); rmSync(V + '/frames', { recursive: true, force: true }); mkdirSync(V + '/frames')
const srv = spawn(ROOT + '/.venv/Scripts/python.exe', ['-X', 'utf8', '-m', 'uvicorn', 'backend.app.main:app', '--port', '8124'], { cwd: ROOT, stdio: 'ignore', env: { ...process.env, MIP_DATABASE_URL: `sqlite:///${V}/db/v.db`, MIP_STORAGE_DIR: V + '/db' } })
for (let i = 0; i < 60; i++) { try { if ((await fetch(BASE + '/api/health')).ok) break } catch { } await new Promise(r => setTimeout(r, 1000)) }
const br = await chromium.launch({ channel: 'chromium', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--force-device-scale-factor=1.25'] })
const ctx = await br.newContext({ viewport: { width: 1536, height: 800 }, deviceScaleFactor: 1.25, acceptDownloads: true })
await ctx.addInitScript(() => {
  if (window.top !== window) return
  const go = () => {
    const c = document.createElement('div'); c.style.cssText = 'position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;width:26px;height:26px;transform:translate(700px,400px)'
    c.innerHTML = '<svg width="26" height="26" viewBox="0 0 26 26"><path d="M3 2L3 20L8 15.5L11.5 23L14.5 21.6L11 14.4L18 14Z" fill="#fff" stroke="#111" stroke-width="1.6"/></svg>'
    document.documentElement.appendChild(c)
    addEventListener('mousemove', e => { c.style.transform = `translate(${e.clientX - 3}px,${e.clientY - 2}px)` }, true)
    addEventListener('mousedown', e => { const r = document.createElement('div'); r.style.cssText = `position:fixed;left:${e.clientX - 20}px;top:${e.clientY - 20}px;width:40px;height:40px;border:3px solid #f0a428;border-radius:50%;z-index:2147483646;pointer-events:none`; document.documentElement.appendChild(r); r.animate([{ transform: 'scale(.3)', opacity: 1 }, { transform: 'scale(1.3)', opacity: 0 }], 480).onfinish = () => r.remove() }, true)
  }
  document.readyState === 'loading' ? addEventListener('DOMContentLoaded', go) : go()
})
const p = await ctx.newPage(); p.setDefaultTimeout(15000)
const errors = []; p.on('pageerror', e => errors.push(e.message))
await p.goto(BASE); await p.waitForTimeout(2500)

const cdp = await ctx.newCDPSession(p); const frames = []; let t0 = 0
cdp.on('Page.screencastFrame', f => { const n = frames.length; writeFileSync(`${V}/frames/${n}.jpg`, Buffer.from(f.data, 'base64')); frames.push(f.metadata.timestamp); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => { }) })
await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 93, maxWidth: 1920, maxHeight: 1000, everyNthFrame: 1 })
const scenes = []
const W = ms => p.waitForTimeout(ms)
async function scene(id, act) {
  const s = Date.now() / 1000; scenes.push({ id, start: s })
  try { await act() } catch (e) { errors.push(`${id}: ${e.message.split('\n').slice(0, 3).join(' | ')}`); await p.screenshot({ path: `${V}/fail-${id}.png` }) }
  const left = s + DUR[id] + .7 - Date.now() / 1000
  if (left > 0) await W(left * 1000)
  process.stdout.write(id + ' ')
}
const L = x => typeof x === 'string' ? p.locator(x).first() : x.first()
async function into(x) { const l = L(x); await l.waitFor(); const b = await l.boundingBox(); if (!b || b.y < 70 || b.y + Math.min(b.height, 300) > 740) { await l.evaluate(e => e.scrollIntoView({ block: 'center', behavior: 'smooth' })); await W(650) } return l }
async function hover(x) { const l = await into(x), b = await l.boundingBox(); await p.mouse.move(b.x + Math.min(b.width / 2, 260), b.y + Math.min(b.height / 2, 200), { steps: 22 }); return l }
async function click(x, w = 650) { const l = await hover(x); await W(150); await l.click(); await W(w) }
async function type(x, v, w = 600) { const l = await hover(x); await l.click(); await l.fill(''); await l.pressSequentially(String(v), { delay: 70 }); await W(w) }
async function pick(x, v, w = 700) { const l = await hover(x); await l.selectOption(v); await W(w) }
const btn = (n, o) => p.getByRole('button', { name: n, ...o }), tab = n => p.getByRole('tab', { name: n, exact: true }), lab = (n, o) => p.getByLabel(n, o)
const nav = n => click(p.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: n, exact: true }), 900)
async function scroll(y, ms = 1600) { await p.evaluate(async ([y, ms]) => { const a = scrollY, t = performance.now(); await new Promise(r => { const f = n => { const u = Math.min(1, (n - t) / ms), e = u * u * (3 - 2 * u); scrollTo(0, a + (y - a) * e); u < 1 ? requestAnimationFrame(f) : r() }; requestAnimationFrame(f) }) }, [y, ms]) }
const bottom = ms => p.evaluate(() => document.documentElement.scrollHeight - innerHeight).then(y => scroll(y, ms))
const proc = lab('Process', { exact: true })

await scene('landing', async () => { await p.mouse.move(1100, 500, { steps: 40 }); await W(2500); await p.mouse.move(900, 250, { steps: 40 }); await W(2000) })
await scene('landing2', async () => { const y = await p.evaluate(() => document.querySelector('#processes').offsetTop); await scroll(y + 60, 2200); await W(3500); await scroll(y + 520, 2500) })
await scene('landing3', async () => { await bottom(5500) })
await scene('login', async () => { await scroll(0, 1200); await click(p.getByRole('link', { name: 'Sign in' }), 900); await type(lab('Name'), 'Demo Engineer', 200); await type(lab('Email'), 'demo@example.com', 200); await type(lab('Password'), 'short', 200); await click(btn('Create account'), 1800); await type(lab('Password'), 'demonstration-only', 300); await click(btn('Create account'), 1200) })
await scene('empty', async () => { await W(3500); await bottom(2500) })
await scene('processes', async () => { await nav('Manufacturing Processes'); for (const n of ['Grinding', 'Welding', 'Injection Moulding']) await click(btn(n, { exact: true }), 1100); await scroll(500, 1200); await W(900); await scroll(0, 700); await click(btn('Drilling', { exact: true }), 2500) })
await scene('twelve', async () => { await nav('Time & Cost Estimator'); await proc.waitFor(); for (const v of await proc.locator('option').evaluateAll(o => o.map(x => x.value))) await pick(proc, v, 1250) })
await scene('live', async () => { await pick(proc, 'conventional_turning', 1200); await type(lab('Feed rate'), '0.1', 2000); await type(lab('Feed rate'), '0.2', 1500) })
await scene('invalid', async () => { await type(lab('Feed rate'), '0', 3300); await type(lab('Feed rate'), '0.2', 800); await type(lab('Spindle speed'), '9000', 3300); await type(lab('Spindle speed'), '800', 1200) })
await scene('cost', async () => { await scroll(0, 600); await hover(p.getByRole('list', { name: 'Cost breakdown' })); await W(3500); await hover(p.getByText('Other machines')); await W(2500) })
await scene('time', async () => { await click(tab('Time'), 3500) })
await scene('energytab', async () => { await click(tab('Electricity'), 2800); await pick(lab('Basis'), 'load_factor', 2600); await pick(lab('Basis'), 'physics', 800); await scroll(0, 600) })
await scene('whatif', async () => { await click(tab('What if'), 2500); await p.mouse.move(1250, 480, { steps: 25 }); await W(1500); await scroll(420, 1500); await W(2000); await scroll(0, 700) })
await scene('method', async () => { await click(tab('Method'), 3500); await scroll(350, 1500); await W(1500); await scroll(0, 600) })
await scene('cross', async () => { await click(tab('Model cross-check'), 4000); await hover(p.getByText('Outside training data')) })
const save = async n => { await scroll(0, 500); await click(btn('Save estimate'), 500); const d = p.getByRole('dialog'); await type(d.getByLabel('Name'), n, 300); await click(d.getByRole('button', { name: 'Save', exact: true }), 1200) }
await scene('save', async () => { await save('Shaft, turned') })
await scene('cad', async () => { await click(btn('Measure a CAD part'), 900); await p.locator('input[type=file]').setInputFiles(V + '/stepped-shaft.stl'); await p.getByText('Bounding box', { exact: true }).waitFor(); await W(1500); const b = await p.locator('[role=dialog] canvas').boundingBox(); const x = b.x + b.width / 2, y = b.y + b.height / 2; await p.mouse.move(x - 90, y, { steps: 15 }); await p.mouse.down(); await p.mouse.move(x + 110, y + 50, { steps: 60 }); await p.mouse.move(x - 40, y - 40, { steps: 45 }); await p.mouse.up(); await W(800); await click(btn('Use these dimensions'), 1500) })
await scene('weld', async () => { await scroll(0, 500); await pick(proc, 'welding', 1600); await click(tab('Model cross-check'), 5500); await save('Bracket, welded') })
await scene('compare', async () => { await nav('Process Comparison'); await W(1800); await bottom(1500); await W(1800); await scroll(0, 700); const d = p.waitForEvent('download'); await click(btn('Comparison report'), 800); await d })
await scene('models', async () => { await nav('Model Intelligence'); await W(1200); await scroll(500, 2600); await W(800); await scroll(0, 1200); await click(btn(/Average part weight/), 1500) })
await scene('metrics', async () => { await scroll(0, 500); await click(tab('Metrics'), 3500); await bottom(1500); await W(1200); await scroll(0, 600) })
await scene('plots', async () => { await click(tab('Evaluation plots'), 3500); await scroll(430, 1600); await W(2500); await scroll(0, 600) })
await scene('shap', async () => { await click(tab('SHAP'), 2500); await pick(lab('Feature'), { index: 1 }, 1800); await scroll(460, 1500); await W(800); const c = p.locator('figure circle'); for (const k of [10, 60, 140]) { const b = await c.nth(k).boundingBox(); if (b) await p.mouse.move(b.x + 3, b.y + 3, { steps: 20 }); await W(700) } await scroll(0, 600) })
await scene('candidates', async () => { await click(tab('Candidates'), 3000); await click(tab('Configuration'), 2800); await click(tab('Dataset'), 2500); await click(tab('Reliability'), 2500) })
await scene('predict', async () => { await click(tab('Predict'), 400); await click(btn('Predict', { exact: true }), 300); await scroll(0, 500); await W(1800); await type(lab('Melt temperature (C)'), '400', 200); await p.keyboard.press('Enter'); await scroll(0, 400); await W(3800) })
await scene('weak', async () => { await click(btn(/Spindle drive power/), 800); await scroll(0, 500); await click(tab('Reliability'), 4000); await scroll(250, 1200) })
await scene('energy', async () => { await nav('Energy Intelligence'); await W(2000); await type(lab('Try another tariff'), '11', 1500); await bottom(2500) })
await scene('opt', async () => { await nav('Optimization'); await pick(lab('Estimate'), { label: 'Shaft, turned (Conventional Turning)' }, 800); await type(lab('Maximum ideal roughness'), '1.6', 300); await click(btn('Find a better setting'), 300); await p.getByText('Outcome per component').waitFor({ timeout: 40000 }); await scroll(0, 600); await W(2500); await scroll(620, 2000); await W(2500) })
await scene('data', async () => { await nav('Dataset Explorer'); await W(1500); await click(btn(/Robotic GMAW/), 1500); await scroll(620, 1800); await W(1300); await scroll(0, 700); await click(tab('Rejected (12)'), 3200); await click(tab('No data found (3)'), 2000) })
await scene('assistant', async () => { await nav('AI Assistant'); await pick(lab('About estimate'), { label: 'Shaft, turned (Conventional Turning)' }, 500); await click(btn('Why is this estimate expensive?'), 2800); await type(lab('Question'), 'Which machine is more economical?', 200); await click(btn('Ask'), 2500); await type(lab('Question'), 'Explain the SHAP result', 200); await click(btn('Ask'), 2500) })
await scene('order', async () => { await nav('Production Management'); await click(btn('New order'), 500); const d = p.getByRole('dialog'); await type(d.getByLabel('Title'), 'Shaft batch, demonstration', 200); await pick(d.getByLabel('Process'), 'conventional_turning', 400); await pick(d.getByLabel('Estimate'), { label: 'Shaft, turned' }, 400); await click(d.getByRole('button', { name: 'Create order' }), 1400); await click(btn(/^Edit Shaft/), 600); await pick(d.getByLabel('Status'), 'completed', 300); await type(d.getByLabel('Machine time'), '6.1', 200); await type(d.getByLabel('Cost', { exact: true }), '38200', 200); await type(d.getByLabel('Electricity'), '13.4', 300); await click(d.getByRole('button', { name: 'Save order' }), 1500) })
await scene('analytics', async () => { await nav('Overview'); await W(2000); await scroll(500, 2500); await W(1800) })
await scene('resources', async () => { await nav('Materials & Machines'); await click(btn('Add material'), 500); const d = p.getByRole('dialog'); await type(d.getByLabel('Name'), 'Demo alloy', 200); await click(d.getByRole('button', { name: 'Save' }), 1200); await click(btn('Delete Demo alloy'), 1300); await click(btn('Delete', { exact: true }), 1000); await scroll(0, 400); await click(tab('Machines'), 1800) })
let pdf
await scene('reports', async () => { await nav('Reports'); let d = p.waitForEvent('download'); await click(p.locator('tr', { hasText: 'Shaft, turned' }).getByRole('button', { name: 'PDF' }), 900); pdf = await d; d = p.waitForEvent('download'); await click(p.locator('tr', { hasText: 'Shaft, turned' }).getByRole('button', { name: 'Excel' }), 900); await d; d = p.waitForEvent('download'); await click(btn('CSV'), 900); await d })
await pdf.saveAs(V + '/report.pdf')
execFileSync(ROOT + '/var/vt/Scripts/python.exe', ['-c', `import fitz;d=fitz.open('${V}/report.pdf')\nfor i in range(min(2,len(d))): d[i].get_pixmap(dpi=170).save('${V}/pdf%d.png'%i)`])
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;')
const b64 = f => 'data:image/png;base64,' + readFileSync(f).toString('base64')
writeFileSync(V + '/pdf.html', `<body style="margin:0;background:#2a2d31;display:flex;gap:28px;justify-content:center;padding:30px"><img src="${b64(V + '/pdf0.png')}" style="width:680px"><img src="${b64(V + '/pdf1.png')}" style="width:680px"></body>`)
const py = readFileSync(V + '/pytest.txt', 'utf8').split(/\r?\n/).filter(l => /PASSED|FAILED|passed|failed/.test(l)), vt = readFileSync(V + '/vitest.txt', 'utf8').split(/\r?\n/).filter(l => /✓|Tests|Test Files/.test(l))
writeFileSync(V + '/tests.html', `<body style="margin:0;background:#111214;color:#d8d4ca;font:15px Consolas"><pre style="padding:24px;margin:0">&gt; python -m pytest -v\n\n${py.map(l => esc(l).replace('PASSED', '<b style="color:#7abe70">PASSED</b>')).join('\n')}\n\n&gt; npx vitest run\n\n${esc(vt.join('\n'))}</pre></body>`)
await scene('pdf', async () => { await p.goto('file:///' + V + '/pdf.html'); await W(3500); await bottom(4000) })
await p.goto(BASE + '/app/settings'); await p.getByText('Rates and defaults').waitFor()
await scene('settings', async () => { await W(1500); await click(tab('Users'), 1600); await click(btn('Use light theme'), 1500); await nav('Time & Cost Estimator'); await W(1500); await click(btn('Use dark theme'), 900) })
await scene('api', async () => { await p.goto(BASE + '/api/docs'); await W(1500); await scroll(700, 3500) })
await scene('tests', async () => { await p.goto('file:///' + V + '/tests.html'); await W(1200); await bottom(11000) })
await scene('end', async () => { await p.goto(BASE + '/'); await W(2500); await p.mouse.move(1000, 420, { steps: 60 }) })
const endT = Date.now() / 1000
await cdp.send('Page.stopScreencast'); await br.close(); srv.kill()
writeFileSync(V + '/timeline.json', JSON.stringify({ frames, scenes, end: endT, errors }))
console.log('\nframes', frames.length, 'seconds', Math.round(endT - scenes[0].start), 'errors', errors)
process.exit(0)
