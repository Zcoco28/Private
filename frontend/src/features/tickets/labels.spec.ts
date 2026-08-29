import { describe, expect, it } from 'vitest'
import { categoryLabels, departmentLabels, labelFor, priorityLabels } from './labels'

describe('工单中文标签', () => {
  it('映射后端枚举并安全处理空值', () => {
    expect(labelFor(categoryLabels, 'refund', '待分类')).toBe('退款问题')
    expect(labelFor(departmentLabels, 'technical_support', '待分配')).toBe('技术支持')
    expect(labelFor(priorityLabels, 'urgent', '未设置')).toBe('紧急')
    expect(labelFor(categoryLabels, null, '待分类')).toBe('待分类')
    expect(labelFor(categoryLabels, 'unexpected_backend_value', '未知分类')).toBe('未知分类')
  })
})
