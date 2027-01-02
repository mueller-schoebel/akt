import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

const frontendDir = resolve(__dirname, '../../../..')
const repoRoot = resolve(frontendDir, '../..')
const read = (path: string) => readFileSync(resolve(repoRoot, path), 'utf8').replace(/^\s*#[^\n]*$/gm, '')
const script = resolve(frontendDir, 'nginx/40-runtime-config.sh')

describe('environment-neutral images (#72)', () => {
  it('bakes no environment value into the frontend image, only the version', () => {
    const args = [...read('App/Frontend/Dockerfile').matchAll(/^(?:ARG|ENV)\s+(\w+)/gm)].map((m) => m[1])
    expect([...new Set(args)]).toEqual(['VITE_APP_VERSION'])
  })

  it('keeps local env files out of both build contexts', () => {
    for (const file of ['.dockerignore', 'App/Backend/.dockerignore']) {
      expect(read(file).split('\n'), file).toEqual(expect.arrayContaining(['**/.env', '**/.env.*']))
    }
  })

  it('runs the script at container start', () => {
    expect(read('App/Frontend/Dockerfile')).toContain(
      'COPY App/Frontend/nginx/40-runtime-config.sh /docker-entrypoint.d/40-runtime-config.sh'
    )
    // The nginx entrypoint silently skips scripts without the exec bit.
    expect(statSync(script).mode & 0o111).toBe(0o111)
  })

  it('serves the file uncached and never falls back to index.html', () => {
    const block = /location = \/runtime-config\.js \{([^}]*)\}/.exec(read('App/Frontend/nginx.conf'))?.[1]
    expect(block).toContain('add_header Cache-Control "no-cache";')
    expect(block).toContain('try_files $uri =404;')
  })

  it('loads the file before the app bundle', () => {
    const html = read('App/Frontend/index.html')
    const config = html.indexOf('<script src="/runtime-config.js"></script>')
    expect(config).toBeGreaterThan(-1)
    expect(config).toBeLessThan(html.indexOf('/src/main.tsx'))
  })
})

describe('40-runtime-config.sh', () => {
  let dir: string
  let out: string

  beforeEach(() => {
    dir = mkdtempSync(join(tmpdir(), 'runtime-config-'))
    out = join(dir, 'out')
    writeFileSync(join(dir, 'sw.js'), 'NORMAL')
    writeFileSync(join(dir, 'sw-kill.js'), 'KILL')
  })
  afterEach(() => rmSync(dir, { recursive: true, force: true }))

  /**
   * Runs the script and evaluates the file it wrote.
   * @param env - Container environment.
   * @returns The configuration object the browser would see.
   */
  const run = (env: Record<string, string>): unknown => {
    execFileSync('sh', [script, dir, out], { env: { PATH: process.env.PATH, ...env } as NodeJS.ProcessEnv, stdio: 'pipe' })
    const fakeWindow: { __RUNTIME_CONFIG__?: unknown } = {}
    new Function('window', readFileSync(join(out, 'runtime-config.js'), 'utf8'))(fakeWindow)
    return fakeWindow.__RUNTIME_CONFIG__
  }

  it('writes only known, non-empty keys', () => {
    expect(
      run({ VITE_API_BASE_URL: 'https://a.example.test', VITE_API_TIMEOUT: '', VITE_OTHER: 'x', SECRET_KEY: 's' })
    ).toEqual({ VITE_API_BASE_URL: 'https://a.example.test' })
    expect(run({})).toEqual({})
  })

  it('escapes values so they cannot break out of the string', () => {
    const value = String.raw`a"b\c</script>$HOME'` + '`id`ä'
    expect(run({ VITE_APP_NAME: value })).toEqual({ VITE_APP_NAME: value })
  })

  it('refuses control characters instead of writing a broken file', () => {
    expect(() => run({ VITE_APP_NAME: 'a\nb' })).toThrow()
  })

  it('serves the kill switch worker only when the switch is on', () => {
    run({ VITE_SW_KILL_SWITCH: 'false' })
    expect(readFileSync(join(out, 'sw.js'), 'utf8')).toBe('NORMAL')
    expect(run({ VITE_SW_KILL_SWITCH: 'true' })).toEqual({ VITE_SW_KILL_SWITCH: 'true' })
    expect(readFileSync(join(out, 'sw.js'), 'utf8')).toBe('KILL')
  })

  it('leaves the image files alone (read-only root file system)', () => {
    run({ VITE_SW_KILL_SWITCH: 'true' })
    expect(readFileSync(join(dir, 'sw.js'), 'utf8')).toBe('NORMAL')
    expect(existsSync(join(dir, 'runtime-config.js'))).toBe(false)
  })

  it('writes to the directory nginx serves both files from', () => {
    const outDir = /OUT_DIR="\$\{2:-([^}]+)\}"/.exec(readFileSync(script, 'utf8'))?.[1]
    const conf = read('App/Frontend/nginx.conf')
    for (const file of ['runtime-config', 'sw']) {
      expect(new RegExp(`location = /${file}\\.js \\{\\s*root ([^;]+);`).exec(conf)?.[1], file).toBe(outDir)
    }
  })
})
