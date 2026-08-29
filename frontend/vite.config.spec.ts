import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import config from './vite.config.mjs'

describe('development API connectivity', () => {
  it('监听局域网并把 API 代理到本机后端', () => {
    expect(config.server?.host).toBe('0.0.0.0')
    expect(config.server?.port).toBe(5173)
    expect(config.server?.strictPort).toBe(true)
    expect(config.server?.proxy?.['/api']).toMatchObject({
      target: 'http://127.0.0.1:8000',
      changeOrigin: true,
    })
    const readme = readFileSync(resolve(process.cwd(), '..', 'README.md'), 'utf8')
    expect(readme).toContain('http://localhost:8000')
    expect(readme).toContain('Vite proxies browser requests under `/api`')
  })
})
