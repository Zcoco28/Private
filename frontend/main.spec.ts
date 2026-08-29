import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

describe('Element Plus language configuration', () => {
  it('uses the Simplified Chinese locale globally', () => {
    const source = readFileSync(resolve(process.cwd(), 'src', 'main.ts'), 'utf8')

    expect(source).toContain("import zhCn from 'element-plus/es/locale/lang/zh-cn'")
    expect(source).toContain('.use(ElementPlus, { locale: zhCn })')
  })
})
