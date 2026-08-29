import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../api/http', () => ({ http: { get: vi.fn(), patch: vi.fn() } }))

import { http } from '../../api/http'
import { correctClassification, listTickets, type Classification } from './api'

describe('ticket API', () => {
  beforeEach(() => vi.clearAllMocks())

  it('requests the required server pagination query', async () => {
    vi.mocked(http.get).mockResolvedValueOnce({ data: { items: [], total: 0, page: 2, page_size: 8 } })

    await listTickets(2, 8)

    expect(http.get).toHaveBeenCalledWith('/tickets', { params: { page: 2, page_size: 8 } })
  })

  it('preserves the complete non-null correction contract', async () => {
    const payload: Classification = { category: 'refund', department: 'after_sales', priority: 'high', confidence: 0.9, reason: 'confirmed', needs_review: false }
    vi.mocked(http.patch).mockResolvedValueOnce({ data: {} })

    await correctClassification(12, payload)

    expect(http.patch).toHaveBeenCalledWith('/tickets/12/classification', payload)
  })

  it('surfaces list request failures to the view', async () => {
    vi.mocked(http.get).mockRejectedValueOnce(new Error('offline'))

    await expect(listTickets(1, 8)).rejects.toThrow('offline')
  })
})
