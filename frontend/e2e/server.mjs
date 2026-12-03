import { spawn } from 'node:child_process'
import { existsSync, mkdirSync, rmSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..'), dir = resolve(root, 'var/e2e')
rmSync(dir, { recursive: true, force: true }); mkdirSync(dir, { recursive: true })
const win = resolve(root, '.venv/Scripts/python.exe'), py = existsSync(win) ? win : existsSync(resolve(root, '.venv/bin/python')) ? resolve(root, '.venv/bin/python') : 'python'
const p = spawn(py, ['-X', 'utf8', '-m', 'uvicorn', 'backend.app.main:app', '--port', '8123'], { cwd: root, stdio: 'inherit', env: { ...process.env, MIP_DATABASE_URL: `sqlite:///${dir.replaceAll('\\', '/')}/e2e.db`, MIP_STORAGE_DIR: dir } })
for (const s of ['SIGTERM', 'SIGINT', 'exit']) process.on(s, () => p.kill())
